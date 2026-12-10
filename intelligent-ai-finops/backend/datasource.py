"""V2 cost datasource - REAL spend/usage from Unity Catalog system tables.

Cost (billed list-price USD) follows the Unity Gateway cost-observability recipe
(https://docs.databricks.com/aws/en/ai-gateway/cost-observability):

  - Databricks-hosted models: system.billing.usage rows with
    billing_origin_product = 'MODEL_SERVING' and usage_metadata.ai_gateway.endpoint_name
    set (the model-service name), joined to system.billing.list_prices on sku/cloud/unit
    and the price window that contains usage_end_time; USD = usage_quantity x
    pricing.effective_list.default. This is list price, not negotiated discounts.
  - External models: system.ai_gateway.external_model_spend (already estimated USD).

Usage (requests, tokens, latency, requester) comes from system.ai_gateway.usage, which
also carries `request_tags` for chargeback. Request tags never reach system.billing, so
hosted-model chargeback by request tag ALLOCATES each model service's daily billed $ by
the tag's share of that service's tokens; external-model chargeback reads
custom_tags.request_tags directly.

DEMO-MODE FALLBACK (labelled): if system.billing can't be read (missing grant), spend
falls back to real tokens x the published DBU rate card x FINOPS_DBU_TO_USD (default
0.07) and every payload says so in `costSource`. The 0.07 default is never the primary
source when billing is readable.

Runs through a SQL warehouse as the Databricks App's service principal. The App SP needs
SELECT on system.ai_gateway and system.billing and CAN USE on the warehouse - see
docs/setup.md. Callers fall back to demo mode on any raise so the app never hard-fails.
"""
from __future__ import annotations

import os
import re
import time

from . import models
from .appconfig import DEMO_DBU_TO_USD

_DBU_TO_USD_DEFAULT = DEMO_DBU_TO_USD  # labelled demo/estimate fallback only
# Total budget for one statement (the API waits at most 50s per call, then we poll).
_SQL_TIMEOUT_S = float(os.environ.get("FINOPS_SQL_TIMEOUT_S", "120"))

COST_SOURCE_BILLING = "system.billing.usage x system.billing.list_prices + system.ai_gateway.external_model_spend"
COST_SOURCE_ESTIMATE = "rate-card estimate (demo fallback: system.billing not readable)"

_TAG_KEY = re.compile(r"^[A-Za-z0-9_.\-]{1,64}$")


def _days(days) -> int:
    d = int(days)
    if d < 1 or d > 400:
        raise ValueError("days must be between 1 and 400")
    return d


def _tag_key(key: str) -> str:
    if not _TAG_KEY.match(key or ""):
        raise ValueError(f"invalid tag key {key!r}")
    return key


# ---- SQL builders (pure, unit-tested offline) ------------------------------------

def hosted_spend_sql(days: int) -> str:
    """Billed list-price USD for Databricks-hosted models served by Unity Gateway."""
    d = _days(days)
    return f"""
        SELECT 'databricks_hosted' AS model_source,
               u.usage_date AS usage_date,
               u.usage_metadata.ai_gateway.endpoint_name AS model_service_name,
               u.usage_metadata.ai_gateway.destination_model AS destination_model,
               u.identity_metadata.run_by AS requester,
               u.custom_tags AS service_tags,
               CAST(NULL AS MAP<STRING, STRING>) AS request_tags,
               u.usage_quantity AS dbus,
               u.usage_quantity * lp.pricing.effective_list.default AS usd
        FROM system.billing.usage u
        JOIN system.billing.list_prices lp
          ON  u.sku_name   = lp.sku_name
          AND u.cloud      = lp.cloud
          AND u.usage_unit = lp.usage_unit
          AND u.usage_end_time >= lp.price_start_time
          AND (lp.price_end_time IS NULL OR u.usage_end_time < lp.price_end_time)
        WHERE u.billing_origin_product = 'MODEL_SERVING'
          AND u.usage_metadata.ai_gateway.endpoint_name IS NOT NULL
          AND u.usage_unit = 'DBU'
          AND lp.currency_code = 'USD'
          AND u.usage_date >= current_date() - INTERVAL {d} DAYS"""


def external_spend_sql(days: int) -> str:
    """Estimated USD for external models routed through Unity Gateway."""
    d = _days(days)
    return f"""
        SELECT 'external' AS model_source,
               usage_date,
               usage_metadata.endpoint_name AS model_service_name,
               usage_metadata.model AS destination_model,
               identity_metadata.run_by AS requester,
               custom_tags.endpoint_tags AS service_tags,
               custom_tags.request_tags AS request_tags,
               CAST(NULL AS DECIMAL(38, 18)) AS dbus,
               usage_quantity AS usd
        FROM system.ai_gateway.external_model_spend
        WHERE usage_date >= current_date() - INTERVAL {d} DAYS"""


def spend_cte_sql(days: int) -> str:
    """`all_spend` CTE: hosted + external, one row shape (per cost-observability docs)."""
    return ("WITH all_spend AS (" + hosted_spend_sql(days)
            + "\n        UNION ALL" + external_spend_sql(days) + "\n        )")


# Rows shown in the Cost tab's by-model list. Display only: totals, tiers, budget spend
# and the counterfactual are computed from unlimited aggregates.
BY_MODEL_DISPLAY_LIMIT = 100


def spend_totals_sql(days: int) -> str:
    """Unlimited billed totals by source - the source of truth for totals.spendUsd and
    budget spend (never truncated by a display LIMIT)."""
    return f"""{spend_cte_sql(days)}
        SELECT model_source, sum(usd) AS usd, sum(dbus) AS dbus,
               count(DISTINCT coalesce(destination_model, model_service_name)) AS spend_groups
        FROM all_spend
        GROUP BY 1"""


def spend_by_model_sql(days: int, limit: int | None = None) -> str:
    """Billed $ per (model, service, source). Unlimited by default so tier rollups are
    complete; pass `limit` only for a display-only query."""
    lim = f"\n        LIMIT {int(limit)}" if limit else ""
    return f"""{spend_cte_sql(days)}
        SELECT destination_model AS model, model_service_name, model_source,
               sum(usd) AS usd, sum(dbus) AS dbus
        FROM all_spend
        GROUP BY 1, 2, 3
        ORDER BY usd DESC{lim}"""


def spend_by_requester_sql(days: int) -> str:
    return f"""{spend_cte_sql(days)}
        SELECT requester AS user, sum(usd) AS usd
        FROM all_spend
        WHERE requester IS NOT NULL
        GROUP BY 1
        ORDER BY usd DESC
"""


def spend_daily_sql(days: int) -> str:
    return f"""{spend_cte_sql(days)}
        SELECT usage_date AS d, model_source, sum(usd) AS usd
        FROM all_spend
        GROUP BY 1, 2
        ORDER BY 1"""


def chargeback_by_request_tag_sql(days: int, tag_key: str = "project") -> str:
    """Chargeback by a REQUEST tag. External spend uses its own request tags; hosted
    spend (billing has no request tags) is allocated per model service per day by the
    tag value's share of that service's tokens in system.ai_gateway.usage."""
    d = _days(days)
    k = _tag_key(tag_key)
    return f"""
        WITH tok AS (
          SELECT date(event_time) AS d, service_name,
                 coalesce(request_tags['{k}'], '(untagged)') AS tag,
                 sum(coalesce(total_tokens, 0)) AS t,
                 count(*) AS requests
          FROM system.ai_gateway.usage
          WHERE event_time >= current_date() - INTERVAL {d} DAYS
            AND service_type = 'MODEL_SERVICE'
            AND status_code < 300
          GROUP BY 1, 2, 3
        ),
        share AS (
          SELECT d, service_name, tag, requests,
                 t / nullif(sum(t) OVER (PARTITION BY d, service_name), 0) AS frac
          FROM tok
        ),
        hosted AS (
          SELECT usage_date AS d, model_service_name AS service_name, sum(usd) AS usd
          FROM ({hosted_spend_sql(days)}) h
          GROUP BY 1, 2
        ),
        hosted_alloc AS (
          SELECT s.tag, sum(coalesce(s.frac, 0) * h.usd) AS usd, sum(s.requests) AS requests
          FROM share s JOIN hosted h ON s.d = h.d AND s.service_name = h.service_name
          GROUP BY 1
        ),
        ext AS (
          SELECT coalesce(request_tags['{k}'], '(untagged)') AS tag, sum(usd) AS usd
          FROM ({external_spend_sql(days)}) e
          GROUP BY 1
        )
        SELECT coalesce(h.tag, e.tag) AS tag,
               coalesce(h.usd, 0) AS hosted_usd_allocated,
               coalesce(e.usd, 0) AS external_usd,
               coalesce(h.usd, 0) + coalesce(e.usd, 0) AS usd,
               coalesce(h.requests, 0) AS requests
        FROM hosted_alloc h FULL OUTER JOIN ext e ON h.tag = e.tag
        ORDER BY usd DESC
"""


def usage_by_model_sql(days: int) -> str:
    d = _days(days)
    return f"""
        SELECT destination_model AS model,
               count(*) AS requests,
               sum(coalesce(input_tokens,0)) AS in_tok,
               sum(coalesce(output_tokens,0)) AS out_tok,
               avg(latency_ms) AS avg_latency_ms,
               percentile(latency_ms, 0.5) AS p50_latency_ms,
               percentile(latency_ms, 0.95) AS p95_latency_ms
        FROM system.ai_gateway.usage
        WHERE {_usage_window(d)} AND destination_model IS NOT NULL
        GROUP BY 1 ORDER BY requests DESC"""


def _usage_window(d: int) -> str:
    return f"event_time >= now() - INTERVAL {d} DAYS AND status_code < 300"


# ---- model-name helpers ----------------------------------------------------------

def _norm_model(name: str) -> str:
    n = (name or "").lower()
    for p in ("system.ai.", "databricks-"):
        n = n.removeprefix(p)
    return n


def _match(model_name: str):
    n = _norm_model(model_name)
    for m in models.registry():
        if _norm_model(m.id) == n or m.short.lower() == n:
            return m
    return None


def _tier_for(model_name: str) -> str:
    """Resolve a gateway/billing model name to a registry tier, by id/short match
    then a name heuristic for anything not in the curated registry."""
    m = _match(model_name)
    if m is not None:
        return m.tier
    name = _norm_model(model_name)
    for r in models.registry():
        if r.short.lower() in name:
            return r.tier
    if any(k in name for k in ("claude", "gpt-5", "gemini", "opus", "sonnet")):
        return "frontier"
    if any(k in name for k in ("120b", "70b", "maverick", "qwen3-next", "glm")):
        return "large-oss"
    return "small-oss"


def _cost_usd(model_name: str, in_tok: int, out_tok: int, dbu_to_usd: float) -> float | None:
    """ESTIMATE: real tokens x published DBU rate card x $/DBU. Used for per-request
    receipts, counterfactual repricing, and the labelled demo fallback - not for billed
    spend when system.billing is readable."""
    m = _match(model_name)
    if m is None:
        return None
    return (in_tok / 1e6) * m.dbu_in_per_1m * dbu_to_usd + (out_tok / 1e6) * m.dbu_out_per_1m * dbu_to_usd


def _run(warehouse_id: str, sql: str) -> list[dict]:
    """Execute one SQL statement on the warehouse as the app's SP; return rows as dicts."""
    from databricks.sdk import WorkspaceClient

    from databricks.sdk.service.sql import StatementState

    w = WorkspaceClient()
    deadline = time.monotonic() + _SQL_TIMEOUT_S
    resp = w.statement_execution.execute_statement(
        warehouse_id=warehouse_id, statement=sql, wait_timeout="50s",
    )
    # A cold/slow warehouse returns PENDING/RUNNING with no result after the 50s wait.
    # Treating that as "no rows" would cache real spend as $0, so poll to a terminal
    # state and raise on timeout/failure (every caller falls back to demo on raise).
    while resp.status and resp.status.state in (StatementState.PENDING, StatementState.RUNNING):
        if time.monotonic() >= deadline:
            try:
                w.statement_execution.cancel_execution(resp.statement_id)
            except Exception:  # noqa: BLE001 - best-effort cancel; the timeout is the error
                pass
            raise TimeoutError(f"SQL statement did not finish within {_SQL_TIMEOUT_S:.0f}s")
        time.sleep(2)
        resp = w.statement_execution.get_statement(resp.statement_id)
    state = resp.status.state if resp.status else None
    if state != StatementState.SUCCEEDED:
        err = resp.status.error.message if resp.status and resp.status.error else ""
        raise RuntimeError(f"SQL statement {state.value if state else 'UNKNOWN'}: {err}"[:300])
    result = resp.result
    if result is None or not result.data_array:
        return []
    cols = [c.name for c in resp.manifest.schema.columns]
    rows = list(result.data_array)
    while getattr(result, "next_chunk_index", None) is not None:
        result = w.statement_execution.get_statement_result_chunk_n(
            resp.statement_id, result.next_chunk_index)
        rows.extend(result.data_array or [])
    return [dict(zip(cols, row)) for row in rows]


def _safe(warehouse_id: str, sql: str):
    """Run a query, returning (rows, None) or (None, error) instead of raising - used
    for the billing/external-spend queries, which need an optional grant."""
    try:
        return _run(warehouse_id, sql), None
    except Exception as e:  # noqa: BLE001
        return None, str(e)[:200]


def system_tables_overview(warehouse_id: str, days: int = 30, dbu_to_usd: float | None = None,
                           chargeback_tag: str | None = None) -> dict:
    """Real cost/usage overview for the Cost tab: totals, byModel, byTier, byUser,
    byGroup, daily, recent, chargeback, counterfactual. Billed cost from system.billing
    (+ external_model_spend); usage from system.ai_gateway.usage. Raises if the usage
    table can't be read so the caller falls back to demo."""
    days = _days(days)
    est_d2u = dbu_to_usd if dbu_to_usd is not None else float(os.environ.get("FINOPS_DBU_TO_USD", _DBU_TO_USD_DEFAULT))
    tag_key = _tag_key(chargeback_tag or os.environ.get("FINOPS_CHARGEBACK_TAG", "project"))
    win = _usage_window(days)

    q_by_user = f"""
        SELECT requester AS user, requester_type AS kind, destination_model AS model,
               count(*) AS requests,
               sum(coalesce(input_tokens,0)) AS in_tok,
               sum(coalesce(output_tokens,0)) AS out_tok
        FROM system.ai_gateway.usage
        WHERE {win} AND requester IS NOT NULL
        GROUP BY 1,2,3 ORDER BY requests DESC
    """
    q_daily = f"""
        SELECT date(event_time) AS d,
               count(*) AS requests,
               count(DISTINCT requester) AS users
        FROM system.ai_gateway.usage
        WHERE {win}
        GROUP BY 1 ORDER BY 1
    """
    q_recent = f"""
        SELECT event_time, requester, destination_model, service_name,
               coalesce(input_tokens,0) AS in_tok, coalesce(output_tokens,0) AS out_tok, latency_ms
        FROM system.ai_gateway.usage
        WHERE {win} AND destination_model IS NOT NULL
        ORDER BY event_time DESC LIMIT 25
    """
    # Independent scans run concurrently on one warehouse (shared cold-start wait).
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as ex:
        f_model = ex.submit(_run, warehouse_id, usage_by_model_sql(days))
        f_user = ex.submit(_run, warehouse_id, q_by_user)
        f_daily = ex.submit(_run, warehouse_id, q_daily)
        f_recent = ex.submit(_run, warehouse_id, q_recent)
        f_sp_model = ex.submit(_safe, warehouse_id, spend_by_model_sql(days))
        f_sp_tot = ex.submit(_safe, warehouse_id, spend_totals_sql(days))
        f_sp_user = ex.submit(_safe, warehouse_id, spend_by_requester_sql(days))
        f_sp_daily = ex.submit(_safe, warehouse_id, spend_daily_sql(days))
        f_cb = ex.submit(_safe, warehouse_id, chargeback_by_request_tag_sql(days, tag_key))
        by_model_rows = f_model.result()
        by_user_rows = f_user.result()
        daily_rows = f_daily.result()
        recent_rows = f_recent.result()
        sp_model, sp_err = f_sp_model.result()
        sp_tot, tot_err = f_sp_tot.result()
        sp_user, _ = f_sp_user.result()
        sp_daily, _ = f_sp_daily.result()
        cb_rows, cb_err = f_cb.result()

    billed = sp_model is not None and sp_tot is not None
    cost_source = COST_SOURCE_BILLING if billed else COST_SOURCE_ESTIMATE
    if not billed:
        sp_err = sp_err or tot_err

    # Totals (and budget spend) come from the unlimited by-source aggregate.
    hosted_usd = external_usd = hosted_dbus = 0.0
    spend_groups = 0
    for r in sp_tot or []:
        usd = float(r.get("usd") or 0)
        spend_groups += int(r.get("spend_groups") or 0)
        if r.get("model_source") == "external":
            external_usd += usd
        else:
            hosted_usd += usd
            hosted_dbus += float(r.get("dbus") or 0)
    # Billed $ by model (hosted + external), keyed on the normalised destination model.
    billed_by_model: dict[str, float] = {}
    for r in sp_model or []:
        key = _norm_model(r.get("model") or r.get("model_service_name") or "")
        billed_by_model[key] = billed_by_model.get(key, 0.0) + float(r.get("usd") or 0)
    # Effective list $/DBU observed in billing - used for the counterfactual repricing so
    # it matches the bill. Falls back to the labelled estimate only if billing is absent.
    d2u = (hosted_usd / hosted_dbus) if hosted_dbus > 0 else est_d2u
    d2u_source = "system.billing.list_prices (effective)" if hosted_dbus > 0 else "FINOPS_DBU_TO_USD estimate"

    fm = models.cheapest_of_tier("frontier")
    lg = min((m for m in models.registry() if m.tier == "large-oss"), key=lambda m: m.dbu_out_per_1m, default=fm)
    sm = min((m for m in models.registry() if m.tier == "small-oss"), key=lambda m: 800 * m.dbu_in_per_1m + 400 * m.dbu_out_per_1m, default=fm)

    by_model = []
    by_tier = {t: {"cost": 0.0, "count": 0, "in_tok": 0, "out_tok": 0} for t in ("small-oss", "large-oss", "frontier")}
    total_req = 0
    seen_billed: set[str] = set()
    for r in by_model_rows:
        it, ot, req = int(r["in_tok"] or 0), int(r["out_tok"] or 0), int(r["requests"] or 0)
        tier = _tier_for(r["model"])
        key = _norm_model(r["model"])
        if billed:
            cost = billed_by_model.get(key, 0.0)
            seen_billed.add(key)
        else:
            cost = _cost_usd(r["model"], it, ot, est_d2u)
        by_model.append({"model": r["model"], "tier": tier, "cost": cost, "unpriced": cost is None, "count": req,
                         "avgLatencyMs": float(r["avg_latency_ms"] or 0),
                         "p50LatencyMs": float(r.get("p50_latency_ms") or 0),
                         "p95LatencyMs": float(r.get("p95_latency_ms") or 0)})
        by_tier[tier]["cost"] += cost or 0
        by_tier[tier]["count"] += req
        by_tier[tier]["in_tok"] += it
        by_tier[tier]["out_tok"] += ot
        total_req += req
    # Billed models with no usage rows in the window (billing lags differently) still count.
    for key, usd in billed_by_model.items():
        if key and key not in seen_billed and usd:
            tier = _tier_for(key)
            by_model.append({"model": key, "tier": tier, "cost": usd, "count": 0,
                             "avgLatencyMs": 0.0, "p50LatencyMs": 0.0, "p95LatencyMs": 0.0})
            by_tier[tier]["cost"] += usd
    total_cost = (hosted_usd + external_usd) if billed else sum(t["cost"] for t in by_tier.values())
    by_model_sorted = sorted(by_model, key=lambda x: -(x["cost"] or 0))
    frontier_in = by_tier["frontier"]["in_tok"]
    frontier_out = by_tier["frontier"]["out_tok"]

    def _group_of(user: str) -> str:
        # First-cut group attribution from the requester's email domain; true group
        # membership would join system.access / SCIM identity data.
        return user.split("@")[-1] if user and "@" in user else "service-principal"

    billed_by_user = {r["user"]: float(r.get("usd") or 0) for r in (sp_user or [])}
    user_map = {}
    for r in by_user_rows:
        row = user_map.setdefault(r["user"], {"user": r["user"], "group": _group_of(r["user"]),
                                             "kind": r["kind"], "cost": 0.0, "count": 0, "unpriced": False, "costSource": "estimated"})
        cost = _cost_usd_from_row(r, est_d2u)
        row["count"] += int(r["requests"] or 0)
        row["unpriced"] |= cost is None
        row["cost"] += cost or 0
    for user, usd in billed_by_user.items():
        row = user_map.setdefault(user, {"user": user, "group": _group_of(user), "kind": "unknown",
                                        "count": 0, "unpriced": False})
        row["cost"] = usd
        row["unpriced"] = False
        row["costSource"] = "billed"
    by_user = list(user_map.values())
    groups: dict[str, dict] = {}
    for u in by_user:
        g = groups.setdefault(u["group"], {"group": u["group"], "cost": 0.0, "count": 0, "unpriced": False})
        g["unpriced"] |= u["unpriced"]
        g["cost"] += u["cost"]; g["count"] += u["count"]
    for row in by_user:
        if row["unpriced"]:
            row["cost"] = None
    by_group = sorted(groups.values(), key=lambda x: -(x["cost"] or 0))
    for group in by_group:
        if group["unpriced"]:
            group["cost"] = None

    frontier_spend = by_tier["frontier"]["cost"]
    if_large = (frontier_in / 1e6) * lg.dbu_in_per_1m * d2u + (frontier_out / 1e6) * lg.dbu_out_per_1m * d2u
    if_small = (frontier_in / 1e6) * sm.dbu_in_per_1m * d2u + (frontier_out / 1e6) * sm.dbu_out_per_1m * d2u

    # Per-request $ on the activity log is always an estimate (billing is hourly, not per request).
    recent = [{"ts": str(r["event_time"]), "user": r["requester"], "model": r["destination_model"],
               "service": r.get("service_name"),
               "tier": _tier_for(r["destination_model"]),
               "costUsd": _cost_usd(r["destination_model"], int(r["in_tok"] or 0), int(r["out_tok"] or 0), d2u),
               "costEstimated": True,
               "unpriced": _match(r["destination_model"]) is None,
               "latencyMs": float(r["latency_ms"] or 0)} for r in recent_rows]

    def _cheapest_in_tier(tier: str, it: int, ot: int):
        cands = [m for m in models.registry() if m.tier == tier]
        if not cands:
            return None, None
        m = min(cands, key=lambda x: (it / 1e6) * x.dbu_in_per_1m + (ot / 1e6) * x.dbu_out_per_1m)
        return (it / 1e6) * m.dbu_in_per_1m * d2u + (ot / 1e6) * m.dbu_out_per_1m * d2u, m.short

    _tier_below = {"frontier": "large-oss", "large-oss": "small-oss", "small-oss": None}
    cf_tiers = []
    for tier in ("frontier", "large-oss", "small-oss"):
        tk = by_tier[tier]
        it, ot = tk["in_tok"], tk["out_tok"]
        cheap_cost, cheap_model = _cheapest_in_tier(tier, it, ot)
        below = _tier_below[tier]
        below_cost, below_model = _cheapest_in_tier(below, it, ot) if below else (None, None)
        cf_tiers.append({
            "tier": tier, "requests": tk["count"], "actualCost": tk["cost"],
            "inTok": it, "outTok": ot,
            "cheapestInTierCost": cheap_cost or 0.0, "cheapestInTierModel": cheap_model,
            "tierBelowCost": below_cost, "tierBelowModel": below_model,
        })

    chargeback = [{"tag": r.get("tag"), "usd": float(r.get("usd") or 0),
                   "hostedUsdAllocated": float(r.get("hosted_usd_allocated") or 0),
                   "externalUsd": float(r.get("external_usd") or 0),
                   "requests": int(r.get("requests") or 0)} for r in (cb_rows or [])]

    daily_spend: dict[str, dict] = {}
    for r in sp_daily or []:
        dd = daily_spend.setdefault(str(r["d"]), {"hosted": 0.0, "external": 0.0})
        dd["external" if r.get("model_source") == "external" else "hosted"] += float(r.get("usd") or 0)

    frontier_req = by_tier["frontier"]["count"]
    smaller_req = total_req - frontier_req
    return {
        "source": "system_tables",
        "costSource": cost_source,
        "costSourceError": None if billed else sp_err,
        "windowDays": days,
        "totals": {"spendUsd": total_cost if billed or not any(m.get("unpriced") for m in by_model) else None, "unpriced": not billed and any(m.get("unpriced") for m in by_model), "requests": total_req,
                   "hostedUsd": hosted_usd if billed else None,
                   "externalUsd": external_usd if billed else None},
        "byModel": by_model_sorted[:BY_MODEL_DISPLAY_LIMIT],
        "byModelTruncated": {
            "shown": min(len(by_model_sorted), BY_MODEL_DISPLAY_LIMIT),
            "total": len(by_model_sorted),
            "hiddenUsd": None if any(x["cost"] is None for x in by_model_sorted[BY_MODEL_DISPLAY_LIMIT:])
            else sum(x["cost"] for x in by_model_sorted[BY_MODEL_DISPLAY_LIMIT:]),
            "billedSpendGroups": spend_groups if billed else None,
        } if len(by_model_sorted) > BY_MODEL_DISPLAY_LIMIT else None,
        "byTier": [{"tier": t, **v} for t, v in by_tier.items()],
        "byUser": by_user,
        "byGroup": by_group,
        "chargeback": {"tagKey": tag_key, "rows": chargeback,
                       "method": "external: request tags; hosted: billed $ allocated by token share per model service per day",
                       "error": cb_err},
        "daily": [{"date": str(r["d"]), "requests": int(r["requests"] or 0), "users": int(r["users"] or 0),
                   "spendUsd": round(sum(daily_spend.get(str(r["d"]), {}).values()), 6) if billed else None}
                  for r in daily_rows],
        "recent": recent,
        "frontierShare": {"frontier": frontier_req, "smaller": smaller_req,
                          "smallerPct": round(smaller_req / total_req * 100) if total_req else 0},
        "frontierDownroute": {
            "requests": frontier_req,
            "frontierSpendUsd": frontier_spend,
            "ifLargeUsd": if_large, "ifSmallUsd": if_small,
            "savedLargePct": round((1 - if_large / frontier_spend) * 100) if frontier_spend else 0,
            "savedSmallPct": round((1 - if_small / frontier_spend) * 100) if frontier_spend else 0,
        },
        "counterfactual": {
            "dbuToUsd": d2u,
            "dbuToUsdSource": d2u_source,
            "windowDays": days,
            "actualTotalUsd": total_cost,
            "tiers": cf_tiers,
            # Default downgrade fractions per tier - the share of that tier's traffic a
            # model one tier down clears at equal quality. User-adjustable in the UI.
            "defaults": {"frontier": 0.7, "large-oss": 0.6, "small-oss": 0.0},
        },
    }


def _cost_usd_from_row(r: dict, d2u: float) -> float:
    return _cost_usd(r.get("model") or "", int(r.get("in_tok") or 0), int(r.get("out_tok") or 0), d2u)
