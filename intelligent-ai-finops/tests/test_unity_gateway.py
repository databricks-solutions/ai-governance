"""Offline tests for the Unity Gateway migration.

Covers: the model-service invocation URL + request-tag header (chat, proxy, embeddings),
the legacy adapter being opt-in, the model-service registry (retired models removed,
lifecycle/price metadata, availability intersection), the cost SQL builders, the
model-service governance payloads, and budget spend-status parsing. No workspace calls:
WorkspaceClient, requests.post and the SQL runner are faked.
"""
import json
import re
from types import SimpleNamespace

import pytest

from backend import (
    appconfig,
    budgets,
    codingagents,
    datasource,
    governance,
    models,
    proxy,
    semcache,
)
from backend import unitygateway as ug

HOST = "https://example.cloud.databricks.com"


# ---- fakes -----------------------------------------------------------------------

class _Resp:
    def __init__(self, data, status=200):
        self._data = data
        self.status_code = status
        self.text = json.dumps(data)

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _chat_ok(answer="hello"):
    return _Resp({"choices": [{"message": {"content": answer}, "finish_reason": "stop"}],
                  "usage": {"prompt_tokens": 11, "completion_tokens": 7}})


@pytest.fixture
def fake_http(monkeypatch):
    """Capture every requests.post and fake WorkspaceClient auth."""
    import databricks.sdk
    import requests

    calls = []
    replies = []

    def post(url, headers=None, json=None, timeout=None):
        calls.append({"url": url, "headers": headers or {}, "json": json})
        return replies.pop(0) if replies else _chat_ok()

    cfg = SimpleNamespace(host=HOST, authenticate=lambda: {"Authorization": "Bearer t"})
    monkeypatch.setattr(databricks.sdk, "WorkspaceClient", lambda *a, **k: SimpleNamespace(config=cfg))
    monkeypatch.setattr(requests, "post", post)
    monkeypatch.delenv("FINOPS_INFERENCE_PATH", raising=False)
    return SimpleNamespace(calls=calls, replies=replies)


def _tags(call):
    return json.loads(call["headers"][ug.REQUEST_TAGS_HEADER])


# ---- invocation URL + request tags -------------------------------------------------

def test_build_request_targets_unity_gateway_with_tags(monkeypatch):
    monkeypatch.delenv("FINOPS_INFERENCE_PATH", raising=False)
    url, headers, body = ug.build_request(HOST + "/", {"Authorization": "Bearer t"}, "system.ai.gpt-oss-20b",
                                          {"messages": []}, ug.request_tags(tier="small-oss", routing="auto"))
    assert url == HOST + "/ai-gateway/mlflow/v1/chat/completions"
    assert body["model"] == "system.ai.gpt-oss-20b"
    tags = json.loads(headers["Databricks-Ai-Gateway-Request-Tags"])
    assert tags == {"app": "intelligent-ai-finops", "project": "finops-router", "tier": "small-oss", "routing": "auto"}
    assert all(isinstance(v, str) for v in tags.values())
    assert "/serving-endpoints/" not in url


def test_embeddings_url():
    url, _, body = ug.build_request(HOST, {}, "system.ai.gte-large-en", {"input": ["x"]}, None, kind="embeddings")
    assert url == HOST + "/ai-gateway/mlflow/v1/embeddings"
    assert body == {"input": ["x"], "model": "system.ai.gte-large-en"}


def test_legacy_adapter_is_opt_in(monkeypatch):
    monkeypatch.setenv("FINOPS_INFERENCE_PATH", "legacy")
    url, headers, body = ug.build_request(HOST, {}, "system.ai.gpt-oss-20b", {"messages": [], "model": "x"}, {})
    assert url == HOST + "/serving-endpoints/databricks-gpt-oss-20b/invocations"
    assert "model" not in body and ug.REQUEST_TAGS_HEADER not in headers
    monkeypatch.delenv("FINOPS_INFERENCE_PATH")
    assert not ug.legacy_mode()


def test_live_query_posts_to_gateway_with_request_tags(fake_http):
    m = models.by_id("system.ai.gpt-oss-20b")
    out = models.live_query(m, "hi", max_tokens=16, tags={"routing": "judge"})
    assert out["answer"] == "hello" and out["input_tokens"] == 11
    call = fake_http.calls[0]
    assert call["url"] == HOST + ug.CHAT_PATH
    assert call["json"]["model"] == "system.ai.gpt-oss-20b"
    tags = _tags(call)
    assert tags["app"] == "intelligent-ai-finops" and tags["project"]
    assert tags["tier"] == "small-oss" and tags["routing"] == "judge"


def test_gateway_429_is_not_retried_and_surfaces(fake_http):
    fake_http.replies.append(_Resp({"error": "rate limited"}, status=429))
    with pytest.raises(models.GatewayRateLimited):
        models.live_query(models.by_id("system.ai.gpt-oss-20b"), "hi", max_tokens=8)
    assert len(fake_http.calls) == 1


def _live_cfg(monkeypatch):
    cfg = {**appconfig.load_config(), "demoMode": False}
    monkeypatch.setattr(proxy, "load_config", lambda: cfg)
    monkeypatch.setattr(models, "load_config", lambda: cfg)
    monkeypatch.setattr(proxy, "_saved_policy", dict)
    monkeypatch.setattr(ug, "available_services", lambda: None)


def test_proxy_auto_call_sends_routing_decision_tags(fake_http, monkeypatch):
    _live_cfg(monkeypatch)
    resp, finops = proxy.serve([{"role": "user", "content": "what is 2+2"}], requested_model="finops-auto",
                               options={"semanticCache": {"enabled": False}, "complexity": 5})
    assert resp["model"].startswith("system.ai.")
    call = fake_http.calls[-1]
    assert call["url"] == HOST + ug.CHAT_PATH
    tags = _tags(call)
    assert tags["routing"] == "auto" and tags["required_tier"] == "small-oss"
    assert tags["tier"] == finops["servedBy"]["tier"] and tags["app"] == "intelligent-ai-finops"
    assert finops["inferencePath"] == "unity-gateway"


def test_proxy_passthrough_tags_and_gateway_rate_limit(fake_http, monkeypatch):
    _live_cfg(monkeypatch)
    msgs = [{"role": "user", "content": "explain unity catalog"}]
    opts = {"semanticCache": {"enabled": False}}
    proxy.serve(msgs, requested_model="system.ai.glm-5-3", options=opts)
    assert _tags(fake_http.calls[-1])["routing"] == "passthrough"
    fake_http.replies.append(_Resp({}, status=429))
    with pytest.raises(proxy.ProxyError) as ei:
        proxy.serve(msgs, requested_model="system.ai.glm-5-3", options=opts)
    assert ei.value.status == 429 and ei.value.finops["rateLimit"]["enforcedBy"] == "unity-gateway"


def test_app_side_rate_limit_and_fallback_off_in_live_mode(fake_http, monkeypatch):
    _live_cfg(monkeypatch)
    monkeypatch.delenv("FINOPS_APP_RATE_LIMIT", raising=False)
    monkeypatch.delenv("FINOPS_APP_FALLBACK", raising=False)
    opts = {"semanticCache": {"enabled": False}, "rateLimit": {"enabled": True, "perMin": 1},
            "fallback": {"enabled": True}, "complexity": 5}
    msgs = [{"role": "user", "content": "hi"}]
    proxy.serve(msgs, options=opts, user="u1")
    _, finops = proxy.serve(msgs, options=opts, user="u1")  # app limiter would refuse this
    assert finops["fallback"]["enforcedBy"] == "unity-gateway" and finops["fallback"]["armed"] == []


def test_semantic_cache_embeds_via_gateway(fake_http):
    fake_http.replies.append(_Resp({"data": [{"embedding": [0.1, 0.2]}]}))
    assert semcache.embed("hello") == [0.1, 0.2]
    call = fake_http.calls[0]
    assert call["url"] == HOST + ug.EMBEDDINGS_PATH
    assert call["json"]["model"] == "system.ai.gte-large-en"
    assert _tags(call)["routing"] == "semantic-cache"


# ---- registry -------------------------------------------------------------------

RETIRED = {"deepseek-v4-pro-0813", "deepseek-v4-flash-0731", "gpt-5"}


def test_registry_is_keyed_on_model_services():
    reg = models.registry()
    assert reg and all(ug.is_model_service(m.id) for m in reg)
    assert all(m.price_source and m.status in ("active", "deprecated") for m in reg)
    names = {m.id.split(".", 2)[2] for m in reg}
    assert not (names & RETIRED)
    for new in ("claude-opus-5-5", "deepseek-v4-1-flash-1017", "claude-haiku-5-5"):
        assert new in names
    assert {m.tier for m in reg} == {"frontier", "large-oss", "small-oss"}


def test_raw_yaml_has_lifecycle_and_price_sources():
    cfg = appconfig.load_config()
    raw_ids = {e["id"] for e in cfg["models"]}
    assert not any(i.endswith(("deepseek-v4-pro-0813", "deepseek-v4-flash-0731", ".gpt-5")) for i in raw_ids)
    for e in cfg["models"]:
        assert "lifecycle" in e and e["price_source"] in cfg["priceSources"]
    assert cfg["embeddingService"] == "system.ai.gte-large-en"


def test_load_models_drops_retired():
    import datetime as dt
    entries = [
        {"id": "system.ai.a", "short": "a", "tier": "small-oss", "dbu_in_per_1m": 1, "dbu_out_per_1m": 1,
         "lifecycle": {"status": "retired"}},
        {"id": "system.ai.b", "short": "b", "tier": "small-oss", "dbu_in_per_1m": 1, "dbu_out_per_1m": 1,
         "lifecycle": {"status": "active", "retires": "2026-12-11"}},
        {"id": "system.ai.c", "short": "c", "tier": "small-oss", "dbu_in_per_1m": 1, "dbu_out_per_1m": 1},
    ]
    assert [m.id for m in models.load_models(entries, today=dt.date(2026, 12, 9))] == ["system.ai.b", "system.ai.c"]
    assert [m.id for m in models.load_models(entries, today=dt.date(2026, 12, 11))] == ["system.ai.c"]


def test_legacy_ids_still_resolve():
    assert models.canonical_id("databricks-gpt-oss-20b") == "system.ai.gpt-oss-20b"
    assert models.by_id("databricks-gpt-oss-20b").id == "system.ai.gpt-oss-20b"


def test_available_registry_intersects_discovered_services(monkeypatch):
    cfg = {**appconfig.load_config(), "demoMode": False}
    monkeypatch.setattr(models, "load_config", lambda: cfg)
    monkeypatch.setattr(ug, "available_services", lambda: {"system.ai.gpt-oss-20b", "system.ai.kimi-k3"})
    assert {m.id for m in models.available_registry()} == {"system.ai.gpt-oss-20b", "system.ai.kimi-k3"}
    monkeypatch.setattr(ug, "available_services", lambda: None)  # discovery outage: kept + labelled
    ms, label = models.availability()
    assert len(ms) == len(models.registry()) and label == models.AVAIL_UNVERIFIED


@pytest.mark.parametrize("discovered", [set(), {"system.ai.not-in-registry", "main.x.other"}],
                         ids=["empty", "disjoint"])
def test_discovery_with_no_matches_is_an_error(monkeypatch, discovered):
    cfg = {**appconfig.load_config(), "demoMode": False}
    monkeypatch.setattr(models, "load_config", lambda: cfg)
    monkeypatch.setattr(ug, "available_services", lambda: discovered)
    with pytest.raises(models.NoAvailableModelService, match="No available model service"):
        models.availability()


@pytest.mark.parametrize("discovered", [set(), {"main.x.other"}], ids=["empty", "disjoint"])
def test_proxy_and_gateway_report_no_available_service(fake_http, monkeypatch, discovered):
    _live_cfg(monkeypatch)
    monkeypatch.setattr(ug, "available_services", lambda: discovered)
    msgs = [{"role": "user", "content": "hi"}]
    with pytest.raises(proxy.ProxyError) as ei:
        proxy.serve(msgs, options={"semanticCache": {"enabled": False}})
    assert ei.value.status == 503 and ei.value.code == "no_available_model_service"
    with pytest.raises(proxy.ProxyError):
        proxy.serve(msgs, requested_model="system.ai.gpt-oss-20b",
                    options={"semanticCache": {"enabled": False}})
    from backend import gateway
    out = gateway.run(["system.ai.gpt-oss-20b"], [], prompt="hi", demo=False)
    assert out["code"] == "no_available_model_service"
    assert fake_http.calls == []  # nothing was sent to an unavailable service


def test_discovery_failure_is_labelled_on_receipt(fake_http, monkeypatch):
    _live_cfg(monkeypatch)  # available_services -> None
    _, finops = proxy.serve([{"role": "user", "content": "hi"}],
                            options={"semanticCache": {"enabled": False}, "complexity": 5})
    assert finops["candidateSource"] == models.AVAIL_UNVERIFIED


def test_list_model_services_paginates():
    pages = [{"model_services": [{"name": "model-services/system.ai.a"}], "next_page_token": "p2"},
             {"model_services": [{"name": "system.ai.b"}]}]
    seen = []

    def do(method, path, query=None, body=None):
        seen.append((method, path, dict(query or {})))
        return pages.pop(0)

    w = SimpleNamespace(api_client=SimpleNamespace(do=do))
    assert ug.list_model_services(["system.ai"], w=w) == ["system.ai.a", "system.ai.b"]
    assert seen[0] == ("GET", "/api/2.1/unity-catalog/model-services", {"parent": "schemas/system.ai"})
    assert seen[1][2]["page_token"] == "p2"


# ---- cost SQL builders ------------------------------------------------------------

def _squash(sql):
    return " ".join(sql.split())


def test_hosted_spend_sql_follows_cost_observability_recipe():
    sql = _squash(datasource.hosted_spend_sql(30))
    assert "FROM system.billing.usage u JOIN system.billing.list_prices lp" in sql
    for frag in ("u.sku_name = lp.sku_name", "u.cloud = lp.cloud", "u.usage_unit = lp.usage_unit",
                 "u.usage_end_time >= lp.price_start_time",
                 "(lp.price_end_time IS NULL OR u.usage_end_time < lp.price_end_time)",
                 "u.billing_origin_product = 'MODEL_SERVING'",
                 "u.usage_metadata.ai_gateway.endpoint_name IS NOT NULL",
                 "lp.currency_code = 'USD'",
                 "u.usage_quantity * lp.pricing.effective_list.default AS usd",
                 "INTERVAL 30 DAYS"):
        assert frag in sql, frag
    assert "0.07" not in sql


def test_external_and_combined_spend_sql():
    ext = _squash(datasource.external_spend_sql(7))
    assert "FROM system.ai_gateway.external_model_spend" in ext
    assert "custom_tags.request_tags AS request_tags" in ext and "usage_quantity AS usd" in ext
    combined = _squash(datasource.spend_by_model_sql(7))
    assert combined.startswith("WITH all_spend AS (") and "UNION ALL" in combined
    assert "GROUP BY 1, 2, 3" in combined


def test_chargeback_sql_uses_request_tags():
    sql = _squash(datasource.chargeback_by_request_tag_sql(30, "team"))
    assert "request_tags['team']" in sql
    assert "FROM system.ai_gateway.usage" in sql and "service_type = 'MODEL_SERVICE'" in sql
    assert "system.billing.list_prices" in sql and "system.ai_gateway.external_model_spend" in sql
    assert "PARTITION BY d, service_name" in sql


@pytest.mark.parametrize("bad", ["x'] OR 1=1 --", "", "a b", "k" * 65])
def test_chargeback_rejects_bad_tag_keys(bad):
    with pytest.raises(ValueError):
        datasource.chargeback_by_request_tag_sql(30, bad)


@pytest.mark.parametrize("bad", [0, -1, 401, "30; DROP"])
def test_days_validated(bad):
    with pytest.raises((ValueError, TypeError)):
        datasource.hosted_spend_sql(bad)


def test_coding_agent_sql_uses_session_metadata():
    usage = _squash(codingagents.coding_usage_sql(30))
    assert "session_metadata.coding_agent" in usage and "user_agent" not in usage
    assert "session_metadata.client_session_id" in usage
    spend = _squash(codingagents.coding_spend_sql(30))
    assert "session_metadata.coding_agent" in spend and "system.billing.usage" in spend
    assert codingagents.agent_label("claude_code") == ("Claude Code", True)
    assert codingagents.agent_label(None)[1] is False
    # External spend is attributed too, and provider-service traffic counts for the share.
    assert "system.ai_gateway.external_model_spend" in spend and "UNION ALL" in spend
    assert "'MODEL_PROVIDER_SERVICE'" in spend


def _coding_runner(spend_rows, totals, billing_ok=True):
    """Fake warehouse for codingagents: external-only usage (an external-backed model service)."""
    usage = [{"coding_agent": "claude_code", "surface": "cli", "model": "claude-ext", "requester": "dev@x.com",
              "requests": 4, "sessions": 2, "in_tok": 800, "out_tok": 200, "avg_latency_ms": 900}]

    def run(_wh, sql):
        s = _squash(sql)
        if "spend_groups" in s or "WITH tok AS" in s:
            if not billing_ok:
                raise RuntimeError("PERMISSION_DENIED: system.billing")
            return totals if "spend_groups" in s else spend_rows
        return usage
    return run


def test_coding_agents_external_only_is_attributed(monkeypatch):
    totals = [{"model_source": "external", "usd": 5.0, "dbus": None, "spend_groups": 1}]
    alloc = [{"model_source": "external", "coding_agent": "claude_code", "requester": "dev@x.com", "usd": 5.0}]
    monkeypatch.setattr(datasource, "_run", _coding_runner(alloc, totals))
    out = codingagents._compute("wh", 30, None)
    assert out["totals"]["codingCostUsd"] == pytest.approx(5.0)
    assert out["byHarness"][0]["harness"] == "Claude Code" and out["byHarness"][0]["costUsd"] == pytest.approx(5.0)
    b = out["billedSpend"]
    assert b["externalUsd"] == pytest.approx(5.0) and b["attributedExternalUsd"] == pytest.approx(5.0)
    assert b["unattributedExternalUsd"] == 0 and b["hostedUsd"] == 0
    assert out["externalCost"] == "attributed"


def test_coding_agents_unmatched_external_spend_is_reported_unattributed(monkeypatch):
    totals = [{"model_source": "external", "usd": 5.0, "dbus": None, "spend_groups": 1}]
    monkeypatch.setattr(datasource, "_run", _coding_runner([], totals))
    out = codingagents._compute("wh", 30, None)
    assert out["totals"]["codingCostUsd"] == 0
    assert out["billedSpend"]["unattributedExternalUsd"] == pytest.approx(5.0)


def test_coding_agents_reconcile_over_5000_developers(monkeypatch):
    """Reviewer repro: 5,001 developers at $1 each. Every attributed dollar must roll up,
    and attributed + unattributed must equal billed. Also covers a zero-token pair (even
    split) and an allocation with no usage row at all (orphan)."""
    n = 5001
    usage = [{"coding_agent": "claude_code", "surface": "cli", "model": "claude-ext", "requester": f"dev{i}@x.com",
              "requests": 1, "sessions": 1, "in_tok": 10, "out_tok": 5, "avg_latency_ms": 100} for i in range(n)]
    usage.append({"coding_agent": "codex", "surface": "cli", "model": "gpt-ext", "requester": "zero@x.com",
                  "requests": 2, "sessions": 1, "in_tok": 0, "out_tok": 0, "avg_latency_ms": 100})
    alloc = [{"model_source": "external", "coding_agent": "claude_code", "requester": f"dev{i}@x.com", "usd": 1.0}
             for i in range(n)]
    alloc.append({"model_source": "external", "coding_agent": "codex", "requester": "zero@x.com", "usd": 2.0})
    alloc.append({"model_source": "hosted", "coding_agent": "cursor", "requester": "orphan@x.com", "usd": 3.0})
    billed_ext, billed_hosted = n + 2.0 + 4.0, 3.0  # $4 external is unmatched -> unattributed
    totals = [{"model_source": "external", "usd": billed_ext, "dbus": None, "spend_groups": 1},
              {"model_source": "databricks_hosted", "usd": billed_hosted, "dbus": 1.0, "spend_groups": 1}]

    def run(_wh, sql):
        s = _squash(sql)
        if "spend_groups" in s:
            return totals
        if "WITH tok AS" in s:
            return alloc
        assert "LIMIT" not in s  # the usage scan feeding rollups is never capped
        return usage
    monkeypatch.setattr(datasource, "_run", run)

    out = codingagents._compute("wh", 30, None)
    b = out["billedSpend"]
    attributed = b["attributedHostedUsd"] + b["attributedExternalUsd"]
    assert attributed == pytest.approx(n + 2.0 + 3.0)
    assert out["totals"]["costUsd"] == pytest.approx(attributed) == pytest.approx(b["rolledUpUsd"])
    assert attributed + b["unattributedHostedUsd"] + b["unattributedExternalUsd"] == pytest.approx(
        billed_ext + billed_hosted)
    assert b["unattributedExternalUsd"] == pytest.approx(4.0) and b["unattributedHostedUsd"] == 0
    assert out["totals"]["codingDevelopers"] == n + 2  # + zero-token dev + orphan dev
    assert out["totals"]["codingCostUsd"] == pytest.approx(attributed)
    assert len(out["byDeveloper"]) == codingagents.DEVELOPER_DISPLAY_LIMIT
    tr = out["byDeveloperTruncated"]
    assert tr["total"] == n + 2
    assert tr["hiddenUsd"] == pytest.approx(attributed - sum(d["costUsd"] for d in out["byDeveloper"]))
    harness = {h["harness"]: h["costUsd"] for h in out["byHarness"]}
    assert harness["Codex"] == pytest.approx(2.0) and harness["Cursor"] == pytest.approx(3.0)


def test_coding_agents_estimate_mode_marks_external_unsupported(monkeypatch):
    monkeypatch.setattr(datasource, "_run", _coding_runner([], [], billing_ok=False))
    out = codingagents._compute("wh", 30, 0.07)
    assert out["costSource"] == datasource.COST_SOURCE_ESTIMATE
    assert out["billedSpend"] is None and out["externalCost"] == "unsupported in estimate mode"


def _spend_rows(n_extra=0):
    rows = [{"model": "gpt-oss-20b", "model_service_name": "system.ai.gpt-oss-20b",
             "model_source": "databricks_hosted", "usd": 2.0, "dbus": 25.0},
            {"model": "gpt-4o", "model_service_name": "main.ai.ext",
             "model_source": "external", "usd": 1.0, "dbus": None}]
    rows += [{"model": f"custom-{i}", "model_service_name": f"main.ai.custom-{i}",
              "model_source": "databricks_hosted", "usd": 1.0, "dbus": 12.5} for i in range(n_extra)]
    return rows


def _fake_runner(billing_ok=True, n_extra=0):
    """Fake warehouse. `n_extra` adds that many extra hosted model groups ($1 each)."""
    spend = _spend_rows(n_extra)

    def run(_wh, sql):
        s = _squash(sql)
        if "all_spend" in s or "system.billing" in s:
            if not billing_ok:
                raise RuntimeError("PERMISSION_DENIED: system.billing")
            if "WITH tok AS" in s:
                return [{"tag": "proj-a", "usd": 3.0, "hosted_usd_allocated": 2.0, "external_usd": 1.0, "requests": 4}]
            if "spend_groups" in s:  # unlimited totals by source
                out = {}
                for r in spend:
                    o = out.setdefault(r["model_source"], {"model_source": r["model_source"], "usd": 0.0,
                                                           "dbus": 0.0, "spend_groups": 0})
                    o["usd"] += r["usd"]; o["dbus"] += r["dbus"] or 0; o["spend_groups"] += 1
                return list(out.values())
            if "GROUP BY 1, 2, 3" in s:
                m = re.search(r"LIMIT (\d+)", s)
                return spend[: int(m.group(1))] if m else list(spend)
            if "requester AS user" in s:
                return [{"user": "a@x.com", "usd": 3.0}]
            return [{"d": "2026-12-01", "model_source": "databricks_hosted", "usd": 2.0}]
        if "percentile" in s:
            rows = [{"model": "gpt-oss-20b", "requests": 10, "in_tok": 1000, "out_tok": 500,
                     "avg_latency_ms": 100, "p50_latency_ms": 90, "p95_latency_ms": 200}]
            rows += [{"model": f"custom-{i}", "requests": 1, "in_tok": 10, "out_tok": 5,
                      "avg_latency_ms": 50, "p50_latency_ms": 50, "p95_latency_ms": 50} for i in range(n_extra)]
            m = re.search(r"LIMIT (\d+)", s)
            return rows[: int(m.group(1))] if m else rows
        if "requester_type" in s:
            return [{"user": "a@x.com", "kind": "USER", "requests": 10, "in_tok": 1000, "out_tok": 500}]
        if "count(DISTINCT requester)" in s:
            return [{"d": "2026-12-01", "requests": 10, "users": 1}]
        return []
    return run


def test_overview_totals_not_truncated_by_display_limit(monkeypatch):
    n = 150  # > BY_MODEL_DISPLAY_LIMIT groups
    monkeypatch.setattr(datasource, "_run", _fake_runner(True, n_extra=n))
    ov = datasource.system_tables_overview("wh", days=30)
    expected = 3.0 + n
    assert ov["totals"]["spendUsd"] == pytest.approx(expected)
    assert ov["totals"]["hostedUsd"] == pytest.approx(2.0 + n)
    assert sum(t["cost"] for t in ov["byTier"]) == pytest.approx(expected)
    assert ov["totals"]["requests"] == 10 + n
    assert len(ov["byModel"]) == datasource.BY_MODEL_DISPLAY_LIMIT
    tr = ov["byModelTruncated"]
    assert tr["total"] == n + 2 and tr["shown"] == datasource.BY_MODEL_DISPLAY_LIMIT
    assert tr["hiddenUsd"] == pytest.approx(expected - sum(x["cost"] for x in ov["byModel"]))
    assert tr["billedSpendGroups"] == n + 2


def test_budget_spend_uses_unlimited_totals(monkeypatch):
    from backend import costcache
    monkeypatch.setattr(datasource, "_run", _fake_runner(True, n_extra=150))
    ov = datasource.system_tables_overview("wh", days=30)
    monkeypatch.setattr(costcache, "overview", lambda days: ov)
    assert costcache.spend_last_30d() == pytest.approx(153.0)


def test_totals_and_usage_sql_have_no_limit():
    for sql in (datasource.spend_totals_sql(30), datasource.spend_by_model_sql(30),
                datasource.usage_by_model_sql(30)):
        assert "LIMIT" not in sql
    assert "LIMIT 5" in datasource.spend_by_model_sql(30, limit=5)


def test_overview_prices_from_billing(monkeypatch):
    monkeypatch.setattr(datasource, "_run", _fake_runner(True))
    ov = datasource.system_tables_overview("wh", days=30)
    assert ov["costSource"].startswith("system.billing.usage x system.billing.list_prices")
    assert ov["totals"]["spendUsd"] == pytest.approx(3.0)
    assert ov["totals"]["hostedUsd"] == pytest.approx(2.0) and ov["totals"]["externalUsd"] == pytest.approx(1.0)
    assert ov["counterfactual"]["dbuToUsd"] == pytest.approx(2.0 / 25.0)  # effective, not 0.07
    assert ov["chargeback"]["rows"][0]["tag"] == "proj-a"
    assert ov["byUser"][0]["cost"] == pytest.approx(3.0)


def test_overview_labels_rate_card_fallback(monkeypatch):
    monkeypatch.setattr(datasource, "_run", _fake_runner(False))
    ov = datasource.system_tables_overview("wh", days=30, dbu_to_usd=0.07)
    assert ov["costSource"] == datasource.COST_SOURCE_ESTIMATE
    assert ov["counterfactual"]["dbuToUsdSource"] == "FINOPS_DBU_TO_USD estimate"
    assert ov["totals"]["spendUsd"] > 0 and ov["totals"]["hostedUsd"] is None


# ---- governance + budgets ---------------------------------------------------------

def test_model_service_update_payload():
    mask, body = ug.build_update({"config.rate_limits": [ug.rate_limit(60)]})
    assert mask == "config.rate_limits"
    assert body == {"config": {"rate_limits": [{"key": "RATE_LIMIT_KEY_USER_DEFAULT",
                                                "renewal_period": "RATE_LIMIT_RENEWAL_PERIOD_MINUTE",
                                                "requests": 60}]}}
    mask, body = ug.build_update({"config.rate_limits": [], "config.routing.fallback.destinations": []})
    assert mask == "config.rate_limits,config.routing.fallback.destinations"
    assert body["config"]["routing"]["fallback"]["destinations"] == []
    for bad in ({"config": {}}, {"config.routing.destinations": []}, {"rate_limits": []}, {}):
        with pytest.raises(ValueError):
            ug.build_update(bad)


def test_update_and_grant_hit_unity_catalog_apis(monkeypatch):
    seen = []
    w = SimpleNamespace(api_client=SimpleNamespace(
        do=lambda method, path, query=None, body=None: seen.append((method, path, query, body)) or {}))
    monkeypatch.setattr(ug, "_client", lambda user_token=None: w)
    ug.update_model_service("main.ai.router", {"config.rate_limits": []}, etag="e1")
    assert seen[-1][:3] == ("PATCH", "/api/2.1/unity-catalog/model-services/main.ai.router",
                            {"update_mask": "config.rate_limits", "etag": "e1"})
    ug.grant_execute("main.ai.router", "data-scientists")
    assert seen[-1][:2] == ("PATCH", "/api/2.1/unity-catalog/permissions/model_service/main.ai.router")
    assert seen[-1][3] == {"changes": [{"principal": "data-scientists", "add": ["EXECUTE"]}]}
    assert not any("ai-gateway" in p and "serving-endpoints" in p for _, p, _, _ in seen)


def test_governance_summary_from_model_service():
    s = governance.summarize({
        "name": "model-services/main.ai.router", "etag": "e",
        "config": {"routing": {"destinations": [{"name": "primary"}],
                               "fallback": {"destinations": [{"name": "fb"}]}},
                   "rate_limits": [{"key": "RATE_LIMIT_KEY_USER", "renewal_period": "RATE_LIMIT_RENEWAL_PERIOD_MINUTE",
                                    "requests": 5}],
                   "inference_table": {"parent": "schemas/main.ai", "table_name_prefix": "r"}}})
    assert s["service"] == "main.ai.router" and s["usageTracking"] is True
    assert s["rateLimits"] == 1 and s["fallback"] is True and s["inferenceTable"] is True
    assert s["enforcedBy"] == "unity-gateway"


def test_spend_status_parsing():
    assert budgets.spend_status_path("acc", "b1") == "/api/2.1/accounts/acc/budget-spend-statuses/b1"
    got = budgets.parse_spend_status({"alert_spend_statuses": [
        {"scope_type": "ALERT_CONFIGURATION_SCOPE_TYPE_SHARED", "time_period": "MONTH", "percent_consumed": 40},
        {"scope_type": "ALERT_CONFIGURATION_SCOPE_TYPE_PER_USER", "time_period": "DAY", "percent_consumed": 72.5,
         "spend": "7.25", "threshold": "10"}]})
    assert got["consumedPct"] == 72.5 and got["period"] == "DAY"
    assert budgets.parse_spend_status({}) is None


def test_spend_status_unconfigured_returns_none(monkeypatch):
    monkeypatch.delenv("FINOPS_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("FINOPS_BUDGET_ID", raising=False)
    assert budgets.spend_status() is None
