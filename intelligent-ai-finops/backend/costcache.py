"""Shared, cached access to the REAL cost/usage overview from system tables.

Extracted so both the Cost tab endpoint (main.py) and the router's live budget
enforcement (proxy.py) read the same cached aggregate instead of each paying the
multi-second system-table scan. Memory cache first (instant), then the Lakebase
durable cache (cross-replica), then a fresh compute that populates both. Any
failure returns a demo marker so callers degrade gracefully - never hard-fail.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from threading import Lock

from .appconfig import load_config

_OV_CACHE: dict[int, tuple[float, dict]] = {}  # keyed by window (days)
_MTD_CACHE: dict[str, tuple[float, dict]] = {}
_MTD_LOCK = Lock()
_OV_TTL = 300.0  # 5 min - the system-tables scan is the slow part


def overview(days: int) -> dict:
    """REAL cost/usage overview for a window, served from cache when warm."""
    cfg = load_config()
    if cfg.get("dataSource") != "system_tables" or not cfg.get("warehouseId"):
        return {"source": "demo"}
    from . import datasource, lakebase
    now = time.time()
    key = f"cost_overview_{days}"
    hit = _OV_CACHE.get(days)                             # 1) in-process cache (instant)
    if hit and now - hit[0] < _OV_TTL:
        return {**hit[1], "cached": "memory"}
    lb = lakebase.get(key, _OV_TTL)                       # 2) durable cache (cross-replica)
    if lb:
        _OV_CACHE[days] = (now, lb)
        return {**lb, "cached": "lakebase"}
    try:                                                  # 3) compute + populate both
        ov = datasource.system_tables_overview(cfg["warehouseId"], days=days, dbu_to_usd=cfg["dbuToUsd"])
        _OV_CACHE[days] = (now, ov)
        lakebase.put(key, ov)
        return {**ov, "cacheBackend": "lakebase" if lakebase.available() else "memory"}
    except Exception as e:  # noqa: BLE001 - never hard-fail; fall back to demo
        return {"source": "demo", "error": str(e)[:200]}


def spend_last_30d() -> float | None:
    """Real month-to-date-ish spend (last 30 days) for live budget enforcement, from
    the cached overview. None when system tables aren't the source (demo/unconfigured)."""
    ov = overview(30)
    if ov.get("source") != "system_tables":
        return None
    return float((ov.get("totals") or {}).get("spendUsd") or 0.0)


def spend_month_to_date() -> float | None:
    """UTC month-to-date billed spend, cached in memory then Lakebase for 5 min."""
    cfg = load_config()
    if cfg.get("demoMode") or cfg.get("dataSource") != "system_tables" or not cfg.get("warehouseId"):
        return None
    from . import datasource, lakebase
    # Month and warehouse are part of the key: never reuse the previous month's
    # balance across the UTC boundary or a changed warehouse configuration.
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    key = f"budget_mtd_utc_{cfg['warehouseId']}_{month}"
    with _MTD_LOCK:
        now = time.time()
        hit = _MTD_CACHE.get(key)
        if hit and now - hit[0] < _OV_TTL:
            return hit[1]["spendUsd"]
        payload = lakebase.get(key, _OV_TTL)
        if payload is not None:
            _MTD_CACHE[key] = (now, payload)
            return payload["spendUsd"]
        sql = datasource.spend_cte_sql(32)
        sql += (" SELECT sum(usd) AS usd FROM all_spend WHERE usage_date >= "
                "date_trunc('MONTH', to_date(convert_timezone('UTC', current_timestamp())))")
        try:
            rows = datasource._run(cfg["warehouseId"], sql)
            spend = float(rows[0]["usd"] or 0) if rows else 0.0
        except Exception:  # noqa: BLE001 - unavailable invokes configured budget behavior
            spend = None
        payload = {"spendUsd": spend}
        _MTD_CACHE.clear()
        _MTD_CACHE[key] = (now, payload)
        lakebase.put(key, payload)
        return spend


def budget_source_warning(policy: dict, cfg: dict) -> str | None:
    """Configuration-only readiness check: no workspace calls or paid probes."""
    import os

    budget = policy.get("budget") or {}
    if not budget.get("enabled") or budget.get("unavailableAction", "fail-closed") == "fail-open":
        return None
    account_source = bool(os.getenv("FINOPS_ACCOUNT_ID") and os.getenv("FINOPS_BUDGET_ID"))
    table_source = cfg.get("dataSource") == "system_tables" and bool(cfg.get("warehouseId"))
    if cfg.get("demoMode") or not (account_source or table_source):
        return ("Budget enabled with fail-closed but no live spend source is configured: "
                "requests without an explicit demo spend simulation will return 503. Configure "
                "FINOPS_ACCOUNT_ID + FINOPS_BUDGET_ID or FINOPS_DATA_SOURCE=system_tables + "
                "FINOPS_WAREHOUSE_ID, or explicitly choose budget.unavailableAction=fail-open.")
    return None
