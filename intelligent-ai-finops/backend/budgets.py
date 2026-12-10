"""Budget spend for the router's 'downgrade before block' tiering.

Two layers, deliberately distinct:

  - UNITY GATEWAY BUDGETS (account-level, the hard cap): an account admin creates a
    budget scoped to Unity Gateway spend, filtered by workspace and by SERVICE tags
    (request tags do not affect which spend a budget counts). A budget can notify and,
    with a blocking threshold, block further usage - approximately, and it is not an
    absolute cap on billed amounts. Unity Gateway budgets do NOT downgrade traffic.
    https://docs.databricks.com/aws/en/ai-gateway/budgets
  - APP TIERING (this app's value-add, app-enforced): as spend approaches the cap the
    router lowers the model-tier ceiling (Complex -> Medium -> Small) before anything
    blocks, so a team keeps working on cheaper models instead of hitting a wall.

Spend source, in order:
  1. Budget Spend Status API (`GET /api/2.1/accounts/{account_id}/budget-spend-statuses/
     {budget_id}`) when FINOPS_ACCOUNT_ID + FINOPS_BUDGET_ID are set and the app identity
     can call it. It returns the calling principal's spend against the budget's
     blocking thresholds.
  2. Otherwise UTC calendar month-to-date billed spend from system tables (costcache).
Every result says which source it came from.
"""
from __future__ import annotations

import os
import time

_CACHE: dict[str, tuple[float, dict | None]] = {}
_TTL_S = 120.0


def spend_status_path(account_id: str, budget_id: str) -> str:
    return f"/api/2.1/accounts/{account_id}/budget-spend-statuses/{budget_id}"


def parse_spend_status(resp: dict) -> dict | None:
    """Reduce a BudgetSpendStatus to the highest percent consumed across its alert
    statuses (shared thresholds return only percent_consumed)."""
    statuses = (resp or {}).get("alert_spend_statuses") or []
    best = None
    for s in statuses:
        pct = s.get("percent_consumed")
        if pct is None:
            continue
        pct = float(pct)
        if best is None or pct > best["consumedPct"]:
            best = {"consumedPct": pct, "spendUsd": s.get("spend"), "thresholdUsd": s.get("threshold"),
                    "scope": s.get("scope_type"), "period": s.get("time_period")}
    return best


def spend_status() -> dict | None:
    """Spend against the Unity Gateway budget via the Spend Status API, or None when not
    configured / not reachable (callers then use system tables)."""
    account_id = os.environ.get("FINOPS_ACCOUNT_ID", "").strip()
    budget_id = os.environ.get("FINOPS_BUDGET_ID", "").strip()
    if not (account_id and budget_id):
        return None
    now = time.time()
    hit = _CACHE.get(budget_id)
    if hit and now - hit[0] < _TTL_S:
        return hit[1]
    out = None
    try:
        from databricks.sdk import AccountClient
        host = os.environ.get("FINOPS_ACCOUNT_HOST", "https://accounts.cloud.databricks.com")
        a = AccountClient(host=host, account_id=account_id)
        parsed = parse_spend_status(a.api_client.do("GET", spend_status_path(account_id, budget_id)))
        if parsed:
            out = {**parsed, "source": "unity-gateway-budget-spend-status", "budgetId": budget_id}
    except Exception:  # noqa: BLE001 - optional source; fall back to system tables
        out = None
    _CACHE[budget_id] = (now, out)
    return out
