"""Coding-agent cost tracker - per-agent + per-developer spend from real gateway usage.

The #1 Unity Gateway adoption motion is governing coding-agent spend (Claude Code,
Codex, Cursor, ...). Unity Gateway records the agent directly in
system.ai_gateway.usage.session_metadata (`coding_agent`, `agent_version`, `surface`,
`client_session_id`, `smart_router_name`), so the agent label comes from the gateway, not
from parsing `user_agent` strings.

Cost: billed list-price $ (system.billing.usage x list_prices, per model service per day)
ALLOCATED to (agent, developer) by token share, since billing rows carry no session
metadata. If system.billing isn't readable the payload falls back to the labelled
rate-card estimate (`costSource`).

In-process cached (5 min); degrades to {"source":"unavailable"} if the warehouse/grants
are missing so the app never hard-fails.
"""
from __future__ import annotations

import os
import time

from . import datasource

_UNLABELED = "No coding-agent metadata"

# Display names for known `session_metadata.coding_agent` values; anything else is
# shown as reported (title-cased).
_PRETTY = {
    "claude_code": "Claude Code", "claude-code": "Claude Code", "claudecode": "Claude Code",
    "codex": "Codex", "cursor": "Cursor", "windsurf": "Windsurf", "gemini_cli": "Gemini CLI",
    "gemini-cli": "Gemini CLI", "copilot": "GitHub Copilot", "cline": "Cline",
}


def agent_label(coding_agent: str | None) -> tuple[str, bool]:
    """Map session_metadata.coding_agent to (display label, is_coding_agent)."""
    a = (coding_agent or "").strip()
    if not a:
        return _UNLABELED, False
    return _PRETTY.get(a.lower(), a.replace("_", " ").replace("-", " ").title()), True


def coding_usage_sql(days: int) -> str:
    """Usage rows grouped by coding agent x surface x model x requester."""
    d = datasource._days(days)
    return f"""
        SELECT session_metadata.coding_agent AS coding_agent,
               session_metadata.surface AS surface,
               destination_model AS model,
               requester,
               count(*) AS requests,
               count(DISTINCT session_metadata.client_session_id) AS sessions,
               sum(coalesce(input_tokens,0)) AS in_tok,
               sum(coalesce(output_tokens,0)) AS out_tok,
               avg(latency_ms) AS avg_latency_ms
        FROM system.ai_gateway.usage
        WHERE event_time >= now() - INTERVAL {d} DAYS AND status_code < 300
          AND destination_model IS NOT NULL
        GROUP BY 1, 2, 3, 4
        ORDER BY requests DESC
        LIMIT 5000"""


def coding_spend_sql(days: int) -> str:
    """Billed hosted $ allocated to (coding_agent, requester) by token share within each
    model service per day."""
    d = datasource._days(days)
    return f"""
        WITH tok AS (
          SELECT date(event_time) AS d, service_name,
                 session_metadata.coding_agent AS coding_agent, requester,
                 sum(coalesce(total_tokens, 0)) AS t
          FROM system.ai_gateway.usage
          WHERE event_time >= current_date() - INTERVAL {d} DAYS
            AND service_type = 'MODEL_SERVICE' AND status_code < 300
          GROUP BY 1, 2, 3, 4
        ),
        share AS (
          SELECT *, t / nullif(sum(t) OVER (PARTITION BY d, service_name), 0) AS frac FROM tok
        ),
        hosted AS (
          SELECT usage_date AS d, model_service_name AS service_name, sum(usd) AS usd
          FROM ({datasource.hosted_spend_sql(days)}) h
          GROUP BY 1, 2
        )
        SELECT s.coding_agent, s.requester, sum(coalesce(s.frac, 0) * h.usd) AS usd
        FROM share s JOIN hosted h ON s.d = h.d AND s.service_name = h.service_name
        GROUP BY 1, 2"""


# 5-minute in-process cache keyed by window days.
_CACHE: dict[int, tuple[float, dict]] = {}
_TTL_S = 300


def overview(days: int = 30, dbu_to_usd: float | None = None) -> dict:
    """Per-harness + per-developer coding-agent spend for the last `days`. Cached."""
    now = time.time()
    hit = _CACHE.get(days)
    if hit and now - hit[0] < _TTL_S:
        return hit[1]
    warehouse_id = os.environ.get("FINOPS_WAREHOUSE_ID")
    if not warehouse_id:
        return {"source": "unavailable", "reason": "no warehouse configured"}
    try:
        data = _compute(warehouse_id, days, dbu_to_usd)
    except Exception as e:  # noqa: BLE001 - never hard-fail the tab
        return {"source": "unavailable", "reason": str(e)[:160]}
    _CACHE[days] = (now, data)
    return data


def _compute(warehouse_id: str, days: int, dbu_to_usd: float | None) -> dict:
    d2u = dbu_to_usd if dbu_to_usd is not None else float(os.environ.get("FINOPS_DBU_TO_USD", datasource._DBU_TO_USD_DEFAULT))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as ex:
        f_rows = ex.submit(datasource._run, warehouse_id, coding_usage_sql(days))
        f_spend = ex.submit(datasource._safe, warehouse_id, coding_spend_sql(days))
        rows = f_rows.result()
        spend_rows, spend_err = f_spend.result()
    billed = spend_rows is not None
    alloc = {((r.get("coding_agent") or ""), (r.get("requester") or "unknown")): float(r.get("usd") or 0)
             for r in (spend_rows or [])}
    # Spread each (agent, requester) allocation over that pair's model/surface rows by tokens.
    pair_tok: dict[tuple[str, str], int] = {}
    for r in rows:
        key = ((r.get("coding_agent") or ""), (r.get("requester") or "unknown"))
        pair_tok[key] = pair_tok.get(key, 0) + int(r.get("in_tok") or 0) + int(r.get("out_tok") or 0)

    harnesses: dict[str, dict] = {}
    devs: dict[str, dict] = {}
    total_cost = total_req = coding_cost = coding_req = 0.0

    for r in rows:
        agent = r.get("coding_agent") or ""
        model = r.get("model") or ""
        user = r.get("requester") or "unknown"
        req = int(r.get("requests") or 0)
        it = int(r.get("in_tok") or 0)
        ot = int(r.get("out_tok") or 0)
        lat = float(r.get("avg_latency_ms") or 0)
        if billed:
            key = (agent, user)
            share = (it + ot) / pair_tok[key] if pair_tok.get(key) else 0.0
            cost = alloc.get(key, 0.0) * share
        else:
            cost = datasource._cost_usd(model, it, ot, d2u)
        label, coding = agent_label(agent)

        h = harnesses.setdefault(label, {"harness": label, "coding": coding, "requests": 0,
                                         "sessions": 0, "costUsd": 0.0, "inTok": 0, "outTok": 0,
                                         "_latWeighted": 0.0, "_devs": set(), "_surfaces": set()})
        h["sessions"] += int(r.get("sessions") or 0)
        if r.get("surface"):
            h["_surfaces"].add(r["surface"])
        h["requests"] += req
        h["costUsd"] += cost
        h["inTok"] += it
        h["outTok"] += ot
        h["_latWeighted"] += lat * req
        h["_devs"].add(user)

        total_cost += cost
        total_req += req
        if coding:
            coding_cost += cost
            coding_req += req
            # Per-developer rollup is scoped to coding-agent traffic (the governance focus).
            d = devs.setdefault(user, {"user": user, "requests": 0, "costUsd": 0.0, "_harness": {}})
            d["requests"] += req
            d["costUsd"] += cost
            d["_harness"][label] = d["_harness"].get(label, 0) + req

    by_harness = []
    for h in harnesses.values():
        reqs = h["requests"] or 1
        by_harness.append({
            "harness": h["harness"], "coding": h["coding"], "requests": h["requests"],
            "costUsd": h["costUsd"], "inTok": h["inTok"], "outTok": h["outTok"],
            "avgLatencyMs": round(h["_latWeighted"] / reqs), "developers": len(h["_devs"]),
            "sessions": h["sessions"], "surfaces": sorted(h["_surfaces"]),
        })
    by_harness.sort(key=lambda x: -x["costUsd"])

    by_developer = []
    for d in devs.values():
        top = max(d["_harness"].items(), key=lambda kv: kv[1])[0] if d["_harness"] else "-"
        by_developer.append({"user": d["user"], "harness": top,
                             "requests": d["requests"], "costUsd": d["costUsd"]})
    by_developer.sort(key=lambda x: -x["costUsd"])

    return {
        "source": "system_tables",
        "attribution": "system.ai_gateway.usage.session_metadata.coding_agent",
        "costSource": datasource.COST_SOURCE_BILLING + " (allocated by token share)" if billed
        else datasource.COST_SOURCE_ESTIMATE,
        "costSourceError": None if billed else spend_err,
        "windowDays": days,
        "totals": {
            "requests": int(total_req), "costUsd": total_cost,
            "codingRequests": int(coding_req), "codingCostUsd": coding_cost,
            "codingDevelopers": len(devs),
            "codingSharePct": round(coding_cost / total_cost * 100, 1) if total_cost else 0.0,
        },
        "byHarness": by_harness,
        "byDeveloper": by_developer[:12],
    }
