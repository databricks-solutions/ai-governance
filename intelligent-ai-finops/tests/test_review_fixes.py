"""Offline regression cases for PR #109 review findings."""
import copy
import json

import pytest
from fastapi.testclient import TestClient

from backend import (
    authz,
    budgets,
    compress,
    controls,
    costcache,
    datasource,
    lakebase,
    main,
    models,
    proxy,
    semcache,
)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(proxy, "load_config", lambda: {"demoMode": False})
    monkeypatch.setattr(proxy, "_saved_policy", dict)
    monkeypatch.setattr(budgets, "spend_status", lambda: None)
    monkeypatch.setattr(lakebase, "get", lambda *args, **kwargs: None)
    monkeypatch.setattr(lakebase, "put", lambda *args, **kwargs: False)
    monkeypatch.setattr(lakebase, "with_conn", lambda *args, **kwargs: None)
    monkeypatch.setattr(models, "availability", lambda candidates: (candidates, models.AVAIL_SKIPPED))
    monkeypatch.setattr(semcache, "embed", lambda text: [1.0, 0.0])
    monkeypatch.setattr(models, "live_chat", lambda *args, **kwargs: {
        "answer": "safe", "input_tokens": 100, "output_tokens": 50, "latency_ms": 1})
    costcache._MTD_CACHE.clear()
    semcache._store.clear()
    semcache._stats.update(hits=0, misses=0, savedUsd=0.0)


def serve(**kwargs):
    return proxy.serve([{"role": "user", "content": "explain governance"}], **kwargs)


def test_budget_spend_status_preferred(monkeypatch):
    status = {"consumedPct": 65, "spendUsd": 650, "source": "unity-gateway-budget-spend-status", "period": "MONTH"}
    monkeypatch.setattr(budgets, "spend_status", lambda: status)
    def forbidden():
        pytest.fail("system tables must not run when budget status is available")
    monkeypatch.setattr(costcache, "spend_month_to_date", forbidden)
    _, receipt = serve(options={"budget": {"enabled": True, "capUsd": 1000}})
    assert receipt["budget"]["spendSource"] == status["source"]
    assert receipt["budget"]["mtdUsd"] == 650
    assert receipt["budget"]["period"] == "MONTH"


def test_budget_status_unavailable_falls_back(monkeypatch):
    monkeypatch.setattr(costcache, "spend_month_to_date", lambda: 10)
    _, receipt = serve(options={"budget": {"enabled": True, "capUsd": 1000}})
    assert receipt["budget"]["spendSource"] == "system-tables-calendar-month"


def test_mtd_cache_memory_durable_expiry_and_zero(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(costcache.time, "time", lambda: clock[0])
    monkeypatch.setattr(costcache, "load_config", lambda: {"demoMode": False, "dataSource": "system_tables", "warehouseId": "w"})
    durable = {}
    queries = []
    monkeypatch.setattr(lakebase, "get", lambda key, ttl: durable.get(key))
    monkeypatch.setattr(lakebase, "put", lambda key, payload: durable.update({key: payload}))
    def query(warehouse, sql):
        queries.append(sql)
        return [{"usd": 0}]
    monkeypatch.setattr(datasource, "_run", query)
    assert costcache.spend_month_to_date() == 0
    assert costcache.spend_month_to_date() == 0
    assert len(queries) == 1
    costcache._MTD_CACHE.clear()
    assert costcache.spend_month_to_date() == 0
    assert len(queries) == 1
    durable.clear()
    clock[0] += costcache._OV_TTL + 1
    assert costcache.spend_month_to_date() == 0
    assert len(queries) == 2
    assert "to_date(convert_timezone('UTC', current_timestamp()))" in queries[0]


def test_live_legacy_gateway_route_cannot_bypass_policy(monkeypatch):
    monkeypatch.setattr(main, "load_config", lambda: {"demoMode": False})
    def forbidden(*args, **kwargs):
        pytest.fail("legacy live route must not invoke a model")
    monkeypatch.setattr(main.gateway, "run", forbidden)
    response = TestClient(main.app).post("/api/gateway/run", json={"models": [models.registry()[0].id]})
    assert response.status_code == 403
    assert "/v1/chat/completions" in response.json()["error"]


def test_cache_scope_does_not_depend_on_salient_tokens(monkeypatch):
    monkeypatch.setattr(semcache, "_salient", lambda prompt: frozenset())
    semcache.put("prompt", {"answer": "private"}, {"servedId": "model"}, embedding=[1.0, 0.0], scope="alice")
    assert semcache.lookup("prompt", embedding=[1.0, 0.0], scope="bob") is None
    assert semcache.lookup("prompt", embedding=[1.0, 0.0], scope="alice")["response"]["answer"] == "private"
    assert semcache.lookup("prompt", embedding=[1.0, 0.0]) is None


def test_durable_cache_filters_and_dedups_scope(monkeypatch):
    captured = []
    class Cursor:
        def execute(self, sql, args):
            captured.append((sql, args))
        def fetchone(self):
            return None
    monkeypatch.setattr(lakebase, "with_conn", lambda fn: fn(Cursor()))
    semcache._durable_lookup("prompt", [1.0], 0.9, ["model"], scope="alice")
    sql, args = captured[0]
    assert "meta->>'scope' IS NOT DISTINCT FROM %s" in sql
    assert "alice" in args
    assert sql.count("%s") == len(args)
    semcache._durable_put("prompt", [1.0], {}, {"servedId": "model"}, scope="alice")
    assert captured[1][1] == ("prompt", "model", "alice")
    assert json.loads(captured[-1][1][-1])["scope"] == "alice"


@pytest.mark.parametrize("field", ["tool_calls", "function_call", "input_text", "output_text", "text"])
def test_tool_arguments_and_text_parts_scan_and_mask(field):
    if field == "tool_calls":
        message = {"role": "assistant", "tool_calls": [{"function": {"arguments": '{"email":"private@example.com"}'}}]}
    elif field == "function_call":
        message = {"role": "assistant", "function_call": {"arguments": "private@example.com"}}
    else:
        message = {"role": "assistant", "content": [{"type": field, "text": "private@example.com"}]}
    original = copy.deepcopy(message)
    blocked, findings = controls.scan_messages([message], {"enabled": True})
    assert findings and blocked == [original]
    masked, findings = controls.scan_messages([message], {"enabled": True, "mode": "mask"})
    assert findings and "private@example.com" not in json.dumps(masked)
    assert message == original


@pytest.mark.parametrize("saved,override", [
    ({"guardrails": {"enabled": False}}, {"guardrails": {"enabled": True}}),
    ({"guardrails": {"enabled": True, "mode": "mask", "keywords": ["old"]}},
     {"guardrails": {"mode": "block", "keywords": ["old", "new"]}}),
    ({"budget": {"enabled": True, "capUsd": 100}}, {"budget": {"capUsd": 50}}),
    ({"rateLimit": {"enabled": True, "perMin": 60}}, {"rateLimit": {"perMin": 10}}),
    ({"models": ["a", "b"]}, {"models": ["a"]}),
    ({"fallback": {"enabled": True, "order": ["a", "b"]}}, {"fallback": {"enabled": False}}),
])
def test_tighter_policy_accepted(saved, override):
    before = copy.deepcopy(saved)
    merged = controls.policy(saved, override)
    assert saved == before
    for key, value in override.items():
        if isinstance(value, dict):
            assert all(merged[key][k] == v for k, v in value.items())
        else:
            assert merged[key] == value


@pytest.mark.parametrize("saved,override", [
    ({"guardrails": {"enabled": True}}, {"guardrails": {"enabled": False}}),
    ({"guardrails": {"enabled": True}}, {"guardrails": {"outputEnabled": False}}),
    ({"guardrails": {"enabled": True, "keywords": ["private"]}}, {"guardrails": {"keywords": []}}),
    ({"budget": {"enabled": True, "capUsd": 100}}, {"budget": {"capUsd": 200}}),
    ({"budget": {"enabled": True}}, {"budget": {"unavailableAction": "fail-open"}}),
    ({"fallback": {"enabled": False}}, {"fallback": {"enabled": True}}),
    ({"models": ["a"]}, {"models": ["a", "b"]}),
])
def test_looser_policy_rejected(saved, override):
    with pytest.raises(ValueError, match="cannot loosen"):
        controls.policy(saved, override)


def test_cache_hit_baseline_and_net_savings(monkeypatch):
    monkeypatch.setattr(proxy.gateway, "classify_complexity", lambda *args, **kwargs: (40, 0.01))
    options = {"routerModel": models.registry()[0].id}
    _, miss = serve(user="alice", options=options)
    _, hit = serve(user="alice", options=options)
    assert hit["cacheHit"]
    assert hit["cachedFrom"] == "explain governance"
    assert hit["baselineUsd"] == miss["costComponents"]["answerUsd"]
    assert hit["savingsUsd"] == hit["baselineUsd"] - hit["costUsd"]
    assert semcache._stats["savedUsd"] == hit["savingsUsd"]


@pytest.mark.parametrize("cfg", [
    {"demoMode": True, "dataSource": "system_tables", "warehouseId": "w"},
    {"demoMode": False, "dataSource": "demo"},
])
def test_budget_source_warning(cfg, monkeypatch):
    monkeypatch.delenv("FINOPS_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("FINOPS_BUDGET_ID", raising=False)
    policy = {"budget": {"enabled": True}}
    assert "503" in costcache.budget_source_warning(policy, cfg)
    assert costcache.budget_source_warning({"budget": {"enabled": True, "unavailableAction": "fail-open"}}, cfg) is None


def test_startup_logs_budget_warning(monkeypatch, caplog):
    monkeypatch.setattr(main, "load_config", lambda: {"demoMode": True})
    monkeypatch.setattr(proxy, "_saved_policy", lambda: {"budget": {"enabled": True}})
    monkeypatch.setattr(costcache, "overview", lambda days: {"source": "demo"})
    main._warm_cost_cache()
    assert "Budget enabled with fail-closed" in caplog.text


@pytest.mark.parametrize("identity,admins", [(None, "admin@example.com"), ("admin@example.com", "")])
def test_missing_identity_or_empty_admins_deny(monkeypatch, identity, admins):
    monkeypatch.setattr(authz, "load_config", lambda: {"demoMode": False})
    monkeypatch.setenv("FINOPS_ADMINS", admins)
    headers = {"x-forwarded-email": identity} if identity else {}
    response = TestClient(main.app).post("/api/gateway/cache/clear", headers=headers)
    assert response.status_code == 403


def test_compression_only_protects_spans_and_not_contractions():
    text = "please don't really change `please really` or \"please really\" or 'please really'"
    result = compress.compress_prompt(text)["compressed"]
    assert result != text
    assert "don't" in result
    assert "`please really`" in result
    assert '"please really"' in result
    assert "'please really'" in result


def test_guardrail_block_returns_categories():
    with pytest.raises(proxy.ProxyError) as exc:
        proxy.serve([{"role": "user", "content": "private@example.com"}], options={"guardrails": {"enabled": True}})
    assert exc.value.finops["guardrail"]["categories"]
    assert exc.value.finops["guardrail"]["count"] == 1


def test_unpriced_coding_totals_are_explicit(monkeypatch):
    from backend import codingagents
    rows = [{"coding_agent": "codex", "model": "unpriced-model", "requester": "user@example.com",
             "requests": 2, "in_tok": 100, "out_tok": 50, "avg_latency_ms": 1}]
    monkeypatch.setattr(datasource, "_run", lambda *args: rows)
    monkeypatch.setattr(datasource, "_safe", lambda *args: (None, "billing unavailable"))
    result = codingagents._compute("w", 30, 0.07)
    assert result["totals"]["costUsd"] is None
    assert result["totals"]["codingCostUsd"] is None
    assert result["totals"]["codingSharePct"] is None
    assert result["byHarness"][0]["costUsd"] is None


def test_requester_cost_rows_label_billed_vs_estimated(monkeypatch):
    model = models.registry()[0]
    users = [{"user": name, "kind": "user", "model": model.id, "requests": 1, "in_tok": 1000, "out_tok": 500}
             for name in ("billed@example.com", "estimated@example.com")]
    monkeypatch.setattr(datasource, "_run", lambda warehouse, sql: users if "requester_type" in sql else [])
    def safe(warehouse, sql):
        if "SELECT requester AS user, sum(usd)" in sql:
            return [{"user": "billed@example.com", "usd": 10}], None
        return None, "unavailable"
    monkeypatch.setattr(datasource, "_safe", safe)
    result = datasource.system_tables_overview("w")
    rows = {row["user"]: row for row in result["byUser"]}
    assert rows["billed@example.com"]["costSource"] == "billed"
    assert rows["billed@example.com"]["cost"] == 10
    assert rows["estimated@example.com"]["costSource"] == "estimated"
    assert rows["estimated@example.com"]["cost"] == pytest.approx(datasource._cost_usd(model.id, 1000, 500, 0.07))


def test_empty_fallback_order_cannot_expand_saved_chain():
    with pytest.raises(ValueError, match="cannot loosen"):
        controls.policy({"fallback": {"enabled": True, "order": ["model-a"]}},
                        {"fallback": {"order": []}})


def test_mtd_cache_changes_at_utc_month_boundary(monkeypatch):
    from datetime import datetime, timezone
    dates = [datetime(2026, 12, 31, 23, 59, tzinfo=timezone.utc)]
    class Clock:
        @staticmethod
        def now(tz):
            assert tz == timezone.utc
            return dates[0]
    monkeypatch.setattr(costcache, "datetime", Clock)
    monkeypatch.setattr(costcache, "load_config", lambda: {"demoMode": False, "dataSource": "system_tables", "warehouseId": "w"})
    calls = []
    def query(*args):
        calls.append(args)
        return [{"usd": 10 if len(calls) == 1 else 0}]
    monkeypatch.setattr(datasource, "_run", query)
    assert costcache.spend_month_to_date() == 10
    dates[0] = datetime(2027, 1, 1, tzinfo=timezone.utc)
    assert costcache.spend_month_to_date() == 0
    assert len(calls) == 2
