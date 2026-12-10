"""Deployment readiness + model-service auto-discovery (customer-deployable checks).

`readiness()` verifies what a customer needs wired up for V2 against their own
workspace - a SQL warehouse, system-table grants, Unity Gateway model services, an
embedding model service, and (optionally) Lakebase - and returns a green/red checklist
with the exact fix for anything missing.

`discover()` lists the Unity Gateway model services the app identity can see
(`system.ai` plus FINOPS_MODEL_SERVICE_SCHEMAS) and cross-references them against the
curated registry: which registry models are available here (routable), which are
missing, and which visible services are NOT in the registry (unpriced - flagged, never
given a fabricated price). Routing candidates are intersected with this set.
"""
from __future__ import annotations

from .appconfig import load_config


def discover() -> dict:
    """Cross-reference the curated registry against the visible model services."""
    from . import models as reg
    from . import unitygateway as ug
    reg_ids = {m.id for m in reg.registry()}
    live: list[str] = []
    error = None
    try:
        live = ug.list_model_services()
    except Exception as e:  # noqa: BLE001 - discovery is best-effort
        error = str(e)[:160]
    live_set = set(live)
    present = sorted(reg_ids & live_set)
    missing = sorted(reg_ids - live_set)
    extra = sorted(live_set - reg_ids)
    return {
        "source": "unity-gateway-model-services",
        "parents": ug.service_parents(),
        "liveCount": len(live),
        "registryCount": len(reg_ids),
        "present": present,
        "missing": missing,
        "extra": extra[:25],
        "extraCount": len(extra),
        "error": error,
    }


def readiness() -> dict:
    """Green/red checklist for a customer standing V2 up in their workspace."""
    from . import costcache, lakebase, proxy, semcache
    from . import models as reg
    cfg = load_config()
    checks: list[dict] = []
    warning = costcache.budget_source_warning(proxy._saved_policy(), cfg)
    checks.append({"id": "budget_source", "label": "Fail-closed budget spend source configured",
                   "ok": warning is None, "optional": not bool(warning),
                   "detail": warning or "Budget source configuration does not block routing",
                   "fix": "Configure a spend source or explicitly choose fail-open."})

    # Warehouse + system tables, derived from the cached overview (no cold scan).
    ov = costcache.overview(30)
    st_ok = ov.get("source") == "system_tables"
    checks.append({
        "id": "warehouse", "label": "SQL warehouse configured",
        "ok": bool(cfg.get("warehouseId")),
        "detail": cfg.get("warehouseId") or "FINOPS_WAREHOUSE_ID is not set",
        "fix": "Set FINOPS_WAREHOUSE_ID to a serverless SQL warehouse the app service principal can use.",
    })
    checks.append({
        "id": "system_tables", "label": "Unity Catalog system tables readable",
        "ok": st_ok,
        "detail": "reading system.ai_gateway.usage" if st_ok else (ov.get("error") or "not reachable (running in demo mode)"),
        "fix": "Grant the app service principal SELECT on system.ai_gateway and USE on the warehouse.",
    })

    # Billed cost (optional grant: without it the Cost tab uses the labelled estimate).
    billed = st_ok and ov.get("costSource", "").startswith("system.billing")
    checks.append({
        "id": "billing", "label": "Billed cost readable (system.billing)", "optional": True,
        "ok": billed,
        "detail": ov.get("costSource") or "n/a",
        "fix": "Grant the app service principal SELECT on system.billing.usage and system.billing.list_prices.",
    })

    # Unity Gateway model-service discovery.
    disc = discover()
    checks.append({
        "id": "endpoints", "label": "Unity Gateway model services discovered",
        "ok": disc["liveCount"] > 0 and len(disc["present"]) > 0,
        "detail": f"{disc['liveCount']} model services visible · {len(disc['present'])}/{disc['registryCount']} registry models routable"
                  + (f" · {disc['extraCount']} unpriced" if disc["extraCount"] else "")
                  + (f" · {disc['error']}" if disc.get("error") else ""),
        "fix": "GRANT USE CATALOG, USE SCHEMA and EXECUTE on the model services (e.g. system.ai.*) to the app service principal.",
    })

    # Embedding model service (semantic cache).
    emb_ok = semcache.embed("readiness probe") is not None
    checks.append({
        "id": "embedding", "label": "Embedding model service (semantic cache)",
        "ok": emb_ok,
        "detail": semcache._EMBED_ENDPOINT + (" reachable" if emb_ok else " unreachable"),
        "fix": "GRANT EXECUTE on the embedding model service (default system.ai.gte-large-en) to the app SP, or set FINOPS_EMBED_SERVICE.",
    })

    # Lakebase durable cache (optional - the app degrades to in-process without it).
    lb = lakebase.available()
    checks.append({
        "id": "lakebase", "label": "Lakebase durable cache", "optional": True,
        "ok": lb,
        "detail": "connected" if lb else "unreachable - using in-process cache (fine for a demo)",
        "fix": "Optional: grant the app SP a login role + rights on finops.cache to persist caches across replicas.",
    })

    ready = all(c["ok"] for c in checks if not c.get("optional"))
    _ = reg  # registry already used via discover()
    return {
        "ready": ready,
        "checks": checks,
        "discovery": disc,
        "warehouseId": cfg.get("warehouseId"),
        "embedEndpoint": semcache._EMBED_ENDPOINT,
        "dataSource": cfg.get("dataSource"),
    }
