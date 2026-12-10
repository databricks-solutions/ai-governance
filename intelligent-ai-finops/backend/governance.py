"""Live Unity Gateway governance on each MODEL SERVICE (read + admin write).

Reads the model service (`GET /api/2.1/unity-catalog/model-services/{name}`) and
summarises the controls Unity Gateway itself enforces: rate limits, fallback
destinations, inference-table logging, destinations, and service tags. Usage tracking
is automatic for model services (every call lands in system.ai_gateway.usage), so it is
reported as always on.

Writes PATCH the model service with a granular `update_mask` (rate limits, fallback
destinations, inference table) and grant `EXECUTE` through the UC permissions API.
These replace the legacy `PUT /api/2.0/serving-endpoints/{id}/ai-gateway` call.

Writes run as the SIGNED-IN USER when the Databricks Apps forwarded token is present,
so the change is made, and audited, under a human admin's identity (they need MANAGE on
the service). For `system.ai.*` services: authorized users can set rate limits and
inference tables; custom fallback routing needs a model service you create in your own
catalog/schema.

Cached in-process with a short TTL so the UI stays responsive.
"""
from __future__ import annotations

import time

from . import unitygateway as ug

_TTL = 120.0
_cache: dict[str, tuple[float, dict]] = {}


def summarize(svc: dict) -> dict:
    """Normalise a model-service resource into UI-friendly flags/counts."""
    cfg = (svc or {}).get("config") or {}
    routing = cfg.get("routing") or {}
    dests = routing.get("destinations") or []
    fb = ((routing.get("fallback") or {}).get("destinations")) or []
    rl = cfg.get("rate_limits") or []
    it = cfg.get("inference_table") or {}
    name = ug._strip(svc.get("name") or svc.get("full_name") or "")
    return {
        "service": name,
        "systemProvided": name.startswith("system.ai."),
        "usageTracking": True,  # automatic for every model service
        "rateLimits": len(rl),
        "rateLimitDetail": [
            {"key": r.get("key"), "principal": r.get("principal"),
             "renewalPeriod": r.get("renewal_period"), "requests": r.get("requests"),
             "tokens": r.get("tokens")} for r in rl
        ],
        "destinations": [d.get("name") for d in dests],
        "fallback": len(fb) > 0,
        "fallbackDestinations": [d.get("name") for d in fb],
        "inferenceTable": bool(it.get("parent") or it.get("table_name_prefix")),
        # Guardrails on Unity Gateway are service policies (Beta), managed outside the
        # model-service config payload, so they are not readable here (None = unknown).
        "guardrails": None,
        "etag": svc.get("etag"),
        "enforcedBy": "unity-gateway",
    }


def endpoint_config(model_id: str) -> dict:
    """Live summary for one model service (name kept for API compatibility)."""
    now = time.time()
    hit = _cache.get(model_id)
    if hit and now - hit[0] < _TTL:
        return hit[1]
    try:
        summ = summarize(ug.get_model_service(model_id))
        summ["ok"] = True
    except Exception as e:  # noqa: BLE001 - degrade to a visible flag, never hang
        summ = {"ok": False, "error": str(e)[:160], "service": model_id}
    _cache[model_id] = (now, summ)
    return summ


def configs(model_ids: list[str]) -> dict:
    return {mid: endpoint_config(mid) for mid in model_ids}


def set_service_config(model_id: str, patch: dict, user_token: str | None = None) -> dict:
    """Admin WRITE: PATCH the model service with `patch` = {update_mask_path: value},
    e.g. {"config.rate_limits": [ug.rate_limit(60)]}. Only the paths in
    unitygateway.WRITABLE_MASKS are accepted. Runs as the signed-in user when a
    forwarded token is supplied. Returns the refreshed summary."""
    cached = _cache.get(model_id)
    etag = cached[1].get("etag") if cached and cached[1].get("ok") else None
    ug.update_model_service(model_id, patch, user_token=user_token, etag=etag)
    _cache.pop(model_id, None)
    return endpoint_config(model_id)


def grant_execute(model_id: str, principal: str, user_token: str | None = None) -> dict:
    """Grant EXECUTE on the model service to `principal` (user email, account group, or
    service-principal application id). Runs as the signed-in user when possible."""
    ug.grant_execute(model_id, principal, user_token=user_token)
    return {"service": model_id, "principal": principal, "granted": ["EXECUTE"]}


# Backwards-compatible name for callers that still import the old writer.
set_endpoint_gateway = set_service_config
