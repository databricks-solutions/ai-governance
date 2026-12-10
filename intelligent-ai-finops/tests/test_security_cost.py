"""Offline security and cost regression coverage."""
import copy
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend import (
    authz,
    compare,
    compress,
    controls,
    costcache,
    datasource,
    models,
    proxy,
    semcache,
)
from backend.main import app


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(semcache.lakebase, "with_conn", lambda fn: None)
    monkeypatch.setattr(proxy, "_saved_policy", dict)
    monkeypatch.setattr(models, "availability", lambda candidates: (candidates, models.AVAIL_SKIPPED))
    monkeypatch.setattr(semcache, "embed", lambda text: [1.0, 0.0])
    monkeypatch.setattr(proxy, "load_config", lambda: {"demoMode": False})
    monkeypatch.setattr(models, "live_chat", lambda *a, **kw: {
        "answer": "safe answer", "input_tokens": 100, "logical_input_tokens": 30,
        "output_tokens": 10, "latency_ms": 1, "finish_reason": "length",
    })
    from backend import budgets, lakebase
    monkeypatch.setattr(budgets, "spend_status", lambda: None)
    monkeypatch.setattr(lakebase, "get", lambda *args, **kwargs: None)
    monkeypatch.setattr(lakebase, "put", lambda *args, **kwargs: False)
    costcache._MTD_CACHE.clear()
    semcache._store.clear()


@pytest.mark.parametrize("path,body", [
    ("/api/gateway/policy", {}), ("/api/gateway/appconfig", {}),
    ("/api/governance/fallback", {}), ("/api/gateway/cache/clear", {}),
    ("/api/governance/update", {"model": "system.ai.test", "patch": {}}),
    ("/api/governance/grant", {"model": "system.ai.test", "principal": "anyone"}),
])
def test_mutations_require_admin(monkeypatch, path, body):
    monkeypatch.setattr(authz, "load_config", lambda: {"demoMode": False})
    monkeypatch.setenv("FINOPS_ADMINS", "admin@example.com")
    assert TestClient(app).post(path, json=body, headers={"x-forwarded-email": "user@example.com"}).status_code == 403


def test_admin_and_demo_authorization(monkeypatch):
    from starlette.requests import Request
    req = Request({"type": "http", "headers": [(b"x-forwarded-email", b"ADMIN@example.com")]})
    monkeypatch.setattr(authz, "load_config", lambda: {"demoMode": False})
    monkeypatch.setenv("FINOPS_ADMINS", "admin@example.com")
    authz.require_admin(req)
    monkeypatch.setattr(authz, "load_config", lambda: {"demoMode": True})
    authz.require_admin(Request({"type": "http", "headers": []}))


@pytest.mark.parametrize("key,value", [("guardrails", {"enabled": False}), ("budget", {"enabled": False}),
                                       ("rateLimit", {"enabled": False}), ("models", ["other"])])
def test_mandatory_policy_cannot_be_replaced(monkeypatch, key, value):
    monkeypatch.setattr(proxy, "_saved_policy", lambda: {key: {"enabled": True} if key != "models" else ["allowed"]})
    with pytest.raises(proxy.ProxyError) as exc:
        proxy.effective_policy({key: value})
    assert exc.value.status == 403


def test_candidate_subset():
    assert controls.policy({"models": ["a", "b"]}, {"models": ["b"]})["models"] == ["b"]


def serve(**kw):
    return proxy.serve([{"role": "user", "content": "explain governance"}], **kw)


def test_cache_isolates_requester_and_policy(monkeypatch):
    _, a = serve(user="alice")
    assert not a["cacheHit"]
    _, b = serve(user="alice")
    assert b["cacheHit"]
    assert b["costUsd"] > 0
    assert b["costComponents"]["embeddingUsd"] == b["costUsd"]
    _, c = serve(user="bob")
    assert not c["cacheHit"]
    monkeypatch.setattr(proxy, "_saved_policy", lambda: {"guardrails": {"enabled": True}})
    _, d = serve(user="alice")
    assert not d["cacheHit"]


@pytest.mark.parametrize("messages,params", [
    ([{"role": "system", "content": "secret"}, {"role": "user", "content": "question"}], {}),
    ([{"role": "user", "content": "old"}, {"role": "assistant", "content": "reply"},
      {"role": "user", "content": "question"}], {}),
    ([{"role": "user", "content": "question"}], {"temperature": 0.8}),
    ([{"role": "user", "content": "question"}], {"max_tokens": 12}),
])
def test_context_and_generation_skip_cache(monkeypatch, messages, params):
    def forbidden(*args, **kwargs):
        pytest.fail("ineligible request must not embed")
    monkeypatch.setattr(semcache, "embed", forbidden)
    proxy.serve(messages, **params)


@pytest.mark.parametrize("role", ["system", "assistant", "user"])
def test_all_roles_and_parts_block(role):
    messages = [{"role": role, "content": [{"type": "text", "text": "safe"},
                                          {"type": "text", "text": "secret@example.com"}]},
                {"role": "user", "content": "question"}]
    with pytest.raises(proxy.ProxyError, match="input guardrail"):
        proxy.serve(messages, options={"guardrails": {"enabled": True}})


def test_mask_preserves_parts_and_masks_output(monkeypatch):
    seen = {}
    def chat(model, messages, **kw):
        seen["messages"] = messages
        return {"answer": "secret@example.com", "input_tokens": 10,
                "output_tokens": 4, "latency_ms": 1}
    monkeypatch.setattr(models, "live_chat", chat)
    image = {"type": "image_url", "image_url": {"url": "https://example.com/image"}}
    original = [{"role": "system", "content": "system@example.com"},
                {"role": "user", "content": [image, {"type": "text", "text": "user@example.com"}]}]
    before = copy.deepcopy(original)
    response, _ = proxy.serve(original, options={"guardrails": {"enabled": True, "mode": "mask"}})
    assert original == before
    assert seen["messages"][1]["content"][0] == image
    assert "@example.com" not in json.dumps(seen["messages"])
    assert "@example.com" not in response["choices"][0]["message"]["content"]


def test_output_block(monkeypatch):
    monkeypatch.setattr(models, "live_chat", lambda *a, **kw: {
        "answer": "secret@example.com", "input_tokens": 1, "output_tokens": 1, "latency_ms": 1})
    with pytest.raises(proxy.ProxyError, match="output guardrail"):
        serve(options={"guardrails": {"enabled": True}})


def test_unknown_price_and_unlimited_queries():
    assert datasource._cost_usd("unknown", 1000, 1000, 0.07) is None
    for sql in [datasource.spend_by_model_sql(30), datasource.spend_by_requester_sql(30),
                datasource.usage_by_model_sql(30)]:
        assert "LIMIT" not in sql


def test_receipt_billed_logical_finish_and_overhead(monkeypatch):
    monkeypatch.setattr(proxy.gateway, "classify_complexity", lambda *a, **kw: (40, 0.01))
    response, receipt = serve(options={"routerModel": models.registry()[0].id})
    assert response["choices"][0]["finish_reason"] == "length"
    assert receipt["billedInputTokens"] == 100
    assert receipt["logicalInputTokens"] == 30
    assert receipt["costComponents"]["classifierUsd"] == 0.01
    assert receipt["costUsd"] == sum(receipt["costComponents"].values())


@pytest.mark.parametrize("action,status", [("fail-closed", 503), ("fail-open", None)])
def test_budget_unavailable(monkeypatch, action, status):
    monkeypatch.setattr(costcache, "spend_month_to_date", lambda: None)
    opts = {"budget": {"enabled": True, "capUsd": 100, "unavailableAction": action}}
    if status:
        with pytest.raises(proxy.ProxyError) as exc:
            serve(options=opts)
        assert exc.value.status == status
    else:
        _, receipt = serve(options=opts)
        assert receipt["budget"]["unavailableAction"] == action


def test_month_to_date_query(monkeypatch):
    seen = {}
    monkeypatch.setattr(costcache, "load_config", lambda: {"demoMode": False, "dataSource": "system_tables", "warehouseId": "w"})
    def run(warehouse, sql):
        seen["sql"] = sql
        return [{"usd": "123"}]
    monkeypatch.setattr(datasource, "_run", run)
    assert costcache.spend_month_to_date() == 123
    assert "convert_timezone('UTC', current_timestamp())" in seen["sql"]


def test_budget_ceiling_excludes_fallback(monkeypatch):
    calls = []
    monkeypatch.setattr(costcache, "spend_month_to_date", lambda: 95)
    monkeypatch.setattr(proxy.gateway, "app_fallback_enabled", lambda demo: True)
    def fail(model, *a, **kw):
        calls.append(model)
        raise RuntimeError("down")
    monkeypatch.setattr(models, "live_chat", fail)
    with pytest.raises(proxy.ProxyError):
        serve(options={"budget": {"enabled": True, "capUsd": 100, "openOnlyAtPct": 90,
                                  "openOnlyAction": "small-oss"},
                       "fallback": {"enabled": True, "order": [m.id for m in models.registry()]}})
    assert calls
    assert all(m.tier == "small-oss" for m in calls)


@pytest.mark.parametrize("text", ["```python\n  please = 'really'\n```", "Keep `please` exactly",
                                 'say "please really"', "    please keep indentation", "say 'please'"])
def test_compression_preserves_structured_text(text):
    assert compress.compress_prompt(text)["compressed"] == text


def test_compression_off_by_default(monkeypatch):
    def forbidden(*args):
        pytest.fail("compression requires opt-in")
    monkeypatch.setattr(compress, "compress_prompt", forbidden)
    _, receipt = serve()
    assert receipt["compression"] is None


def test_judge_failure_finishes_sse(monkeypatch):
    monkeypatch.setattr(compare, "load_config", lambda: {"judgeEnabled": True})
    monkeypatch.setattr(models, "live_query", lambda *a, **kw: {
        "answer": "answer", "cost_usd": 0.01, "latency_ms": 1, "input_tokens": 1, "output_tokens": 1})
    def fail(*args):
        raise RuntimeError("judge down")
    monkeypatch.setattr(compare.judge_module, "score_and_reason", fail)
    events = list(compare.stream_lane(models.registry()[0].id, "question", demo=False))
    done = json.loads(events[-1][6:])
    assert done["type"] == "done"
    assert done["judgeScore"] is None
    assert done["judgeAvailable"] is False


def test_continuations_sum_all_billed_input(monkeypatch):
    import databricks.sdk
    import requests
    config = SimpleNamespace(host="https://example.com", authenticate=dict)
    monkeypatch.setattr(databricks.sdk, "WorkspaceClient", lambda: SimpleNamespace(config=config))
    replies = iter([(10, 2, "length"), (30, 4, "length"), (50, 6, "length")])
    def post(*args, **kwargs):
        it, ot, finish = next(replies)
        data = {"choices": [{"message": {"content": "part"}, "finish_reason": finish}],
                "usage": {"prompt_tokens": it, "completion_tokens": ot}}
        return SimpleNamespace(status_code=200, text="", json=lambda: data, raise_for_status=lambda: None)
    monkeypatch.setattr(requests, "post", post)
    result = models._run_chat(models.registry()[0], [{"role": "user", "content": "question"}], 100, 0.0)
    assert result["input_tokens"] == 90
    assert result["logical_input_tokens"] == 10
    assert result["output_tokens"] == 12
    assert result["finish_reason"] == "length"


def test_requester_model_pricing_and_all_team_members(monkeypatch):
    small, frontier = models.cheapest_of_tier("small-oss"), models.cheapest_of_tier("frontier")
    rows = [{"user": f"user{i}@team.example", "kind": "user", "model": model.id,
             "in_tok": 1000, "out_tok": 500, "requests": 1}
            for i in range(30) for model in (small, frontier)]
    seen = []
    def run(warehouse, sql):
        seen.append(sql)
        if "requester AS user, requester_type" in sql:
            return rows
        return []
    monkeypatch.setattr(datasource, "_run", run)
    monkeypatch.setattr(datasource, "_safe", lambda *args: (None, "billing unavailable"))
    overview = datasource.system_tables_overview("warehouse")
    per_user = datasource._cost_usd(small.id, 1000, 500, 0.07) + datasource._cost_usd(frontier.id, 1000, 500, 0.07)
    assert len(overview["byUser"]) == 30
    assert overview["byGroup"][0]["cost"] == pytest.approx(per_user * 30)
    assert all(row["cost"] == pytest.approx(per_user) for row in overview["byUser"])
    assert "GROUP BY 1,2,3" in next(sql for sql in seen if "requester_type" in sql)


def test_budget_policy_persists(monkeypatch):
    from backend import lakebase
    monkeypatch.setattr(authz, "load_config", lambda: {"demoMode": True})
    saved = {}
    def put(key, payload):
        saved[key] = payload
        return True
    monkeypatch.setattr(lakebase, "put", put)
    budget = {"enabled": True, "capUsd": 100, "unavailableAction": "fail-open"}
    response = TestClient(app).post("/api/gateway/policy", json={"budget": budget})
    assert response.status_code == 200
    assert saved["router_policy"]["budget"] == budget


def test_pinned_model_cannot_bypass_budget(monkeypatch):
    monkeypatch.setattr(costcache, "spend_month_to_date", lambda: 95)
    with pytest.raises(proxy.ProxyError, match="budget ceiling"):
        serve(requested_model=models.cheapest_of_tier("frontier").id,
              options={"budget": {"enabled": True, "capUsd": 100,
                                  "openOnlyAtPct": 90, "openOnlyAction": "small-oss"}})
