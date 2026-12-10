"""Unity Gateway client: inference through UC model services, plus model-service admin.

Every model call this app makes goes through a Unity Gateway **model service**, a
Unity Catalog securable addressed by its three-part name (`system.ai.<model>` for the
Databricks-hosted models, `<catalog>.<schema>.<service>` for services you create). The
unified, OpenAI-compatible paths are:

    POST /ai-gateway/mlflow/v1/chat/completions   (chat - what the router serves)
    POST /ai-gateway/mlflow/v1/embeddings         (semantic-cache embeddings)
    POST /ai-gateway/mlflow/v1/responses          (Open Responses; exposed for callers)

Each call carries the `Databricks-Ai-Gateway-Request-Tags` header (a JSON object of
string values) so `system.ai_gateway.usage.request_tags` and
`system.ai_gateway.external_model_spend.custom_tags.request_tags` can attribute spend to
the app, project, tier, and the routing decision that picked the model. The header and
path match the sibling workshop_app (workshop_app/server/routing.py).

Request tags are caller-supplied and are an attribution signal only. Service tags (set
on the model service) are the trustworthy key for budgets and billing.

Governance (rate limits, fallback destinations, inference tables) lives on the model
service and is enforced by Unity Gateway itself; this module reads and patches it via
the Unity Catalog model-service REST API (`/api/2.1/unity-catalog/model-services`) and
grants `EXECUTE` through the UC permissions API. Docs:
https://docs.databricks.com/aws/en/ai-gateway/model-services

LEGACY ADAPTER (opt-in, off by default): set `FINOPS_INFERENCE_PATH=legacy` to post to
`/serving-endpoints/<legacy_endpoint>/invocations` instead. It exists only for workspaces
where `system.ai` services are not yet available (e.g. some sovereign clouds). It sends no
request tags and gets none of the model-service governance, and workspaces with
**Enforce Unity Gateway** turned on reject it. See
https://docs.databricks.com/aws/en/ai-gateway/migrate-to-unity-gateway
"""
from __future__ import annotations

import json
import os
import time
from urllib.parse import quote

CHAT_PATH = "/ai-gateway/mlflow/v1/chat/completions"
EMBEDDINGS_PATH = "/ai-gateway/mlflow/v1/embeddings"
RESPONSES_PATH = "/ai-gateway/mlflow/v1/responses"
REQUEST_TAGS_HEADER = "Databricks-Ai-Gateway-Request-Tags"

MODEL_SERVICES_API = "/api/2.1/unity-catalog/model-services"
PERMISSIONS_API = "/api/2.1/unity-catalog/permissions/model_service"

APP_TAG = "intelligent-ai-finops"

# Update-mask paths the model-service PATCH accepts and this app is allowed to write.
# `config.routing.destinations` (the primary model) is deliberately NOT writable here.
WRITABLE_MASKS = (
    "config.rate_limits",
    "config.routing.fallback.destinations",
    "config.inference_table",
)


# ---- inference path ---------------------------------------------------------------

def legacy_mode() -> bool:
    """True only when the operator explicitly opted into the legacy serving-endpoint
    adapter. Unity Gateway is the default."""
    return os.environ.get("FINOPS_INFERENCE_PATH", "unity_gateway").strip().lower() == "legacy"


def is_model_service(name: str) -> bool:
    """A UC model-service name is three dotted parts and never a `databricks-*` id."""
    n = name or ""
    return n.count(".") == 2 and not n.startswith("databricks-")


def legacy_endpoint_for(service: str) -> str:
    """Best-effort legacy endpoint name for a `system.ai.<model>` service
    (`system.ai.gpt-oss-20b` -> `databricks-gpt-oss-20b`). Used only by the legacy adapter."""
    if service.startswith("system.ai."):
        return "databricks-" + service.split(".", 2)[2]
    return service


def request_tags(**tags) -> dict[str, str]:
    """Build the request-tag map. Always carries `app` and `project`; drops empty values
    and stringifies the rest (the header only accepts string values)."""
    base = {
        "app": APP_TAG,
        "project": os.environ.get("FINOPS_PROJECT_TAG", "finops-router"),
    }
    env = os.environ.get("FINOPS_ENVIRONMENT_TAG")
    if env:
        base["environment"] = env
    for k, v in tags.items():
        if v is None or v == "":
            continue
        base[str(k)] = str(v)
    return base


def tag_header(tags: dict | None) -> dict[str, str]:
    return {REQUEST_TAGS_HEADER: json.dumps(tags or request_tags(), separators=(",", ":"))}


def _client(user_token: str | None = None):
    """WorkspaceClient as the signed-in user (Databricks Apps on-behalf-of-user token)
    when given, else the app service principal."""
    from databricks.sdk import WorkspaceClient
    if user_token:
        host = os.environ.get("DATABRICKS_HOST", "")
        if host and not host.startswith("http"):
            host = f"https://{host}"
        return WorkspaceClient(host=host or None, token=user_token, auth_type="pat")
    return WorkspaceClient()


def chat_url(host: str, service: str, legacy_endpoint: str | None = None) -> str:
    """Invocation URL for a chat call. Unity Gateway: one shared path, the service goes
    in the body's `model`. Legacy adapter: the per-endpoint invocations path."""
    host = host.rstrip("/")
    if legacy_mode():
        return f"{host}/serving-endpoints/{legacy_endpoint or legacy_endpoint_for(service)}/invocations"
    return f"{host}{CHAT_PATH}"


def embeddings_url(host: str, service: str) -> str:
    host = host.rstrip("/")
    if legacy_mode():
        return f"{host}/serving-endpoints/{legacy_endpoint_for(service)}/invocations"
    return f"{host}{EMBEDDINGS_PATH}"


def build_request(host: str, auth: dict, service: str, body: dict, tags: dict | None,
                  kind: str = "chat", legacy_endpoint: str | None = None) -> tuple[str, dict, dict]:
    """Return (url, headers, body) for one inference call. Pure (no network), so the
    URL / header / body contract is unit-testable offline."""
    headers = {**auth, "Content-Type": "application/json"}
    payload = dict(body)
    if legacy_mode():
        payload.pop("model", None)  # the endpoint name is in the URL on the legacy path
        url = embeddings_url(host, service) if kind == "embeddings" else chat_url(host, service, legacy_endpoint)
        return url, headers, payload
    payload["model"] = service
    headers.update(tag_header(tags))
    url = embeddings_url(host, service) if kind == "embeddings" else chat_url(host, service)
    return url, headers, payload


# ---- model-service discovery + admin ---------------------------------------------

def _strip(name: str) -> str:
    return (name or "").removeprefix("model-services/")


def service_parents() -> list[str]:
    """Schemas to discover model services in: always `system.ai`, plus any custom
    schemas in FINOPS_MODEL_SERVICE_SCHEMAS (comma-separated `catalog.schema`)."""
    extra = [s.strip() for s in os.environ.get("FINOPS_MODEL_SERVICE_SCHEMAS", "").split(",") if s.strip()]
    out = ["system.ai"]
    for s in extra:
        if s not in out:
            out.append(s)
    return out


def list_model_services(parents: list[str] | None = None, w=None) -> list[str]:
    """Three-part names of the model services the caller can see, across `parents`.
    Follows `next_page_token`. Raises on transport errors so callers can decide."""
    w = w or _client()
    names: list[str] = []
    for parent in parents or service_parents():
        token = None
        for _ in range(50):  # hard page cap
            q = {"parent": f"schemas/{parent}"}
            if token:
                q["page_token"] = token
            resp = w.api_client.do("GET", MODEL_SERVICES_API, query=q) or {}
            for s in resp.get("model_services") or []:
                n = _strip(s.get("name") or s.get("full_name") or "")
                if n:
                    names.append(n)
            token = resp.get("next_page_token")
            if not token:
                break
    return names


_DISCOVERY: dict[str, tuple[float, set[str] | None]] = {}
_DISCOVERY_TTL_S = 600.0


def available_services() -> set[str] | None:
    """Cached set of discoverable model services, or None when discovery failed (the
    caller then does not filter; it never empties the candidate set on an outage)."""
    now = time.time()
    hit = _DISCOVERY.get("all")
    if hit and now - hit[0] < _DISCOVERY_TTL_S:
        return hit[1]
    try:
        found: set[str] | None = set(list_model_services())
    except Exception:  # noqa: BLE001 - discovery is best-effort
        found = None
    _DISCOVERY["all"] = (now, found)
    return found


def get_model_service(name: str, user_token: str | None = None) -> dict:
    w = _client(user_token)
    return w.api_client.do("GET", f"{MODEL_SERVICES_API}/{quote(name, safe='.-_')}") or {}


def _nest(path: str, value) -> dict:
    out: dict = {}
    cur = out
    parts = path.split(".")
    for p in parts[:-1]:
        cur[p] = {}
        cur = cur[p]
    cur[parts[-1]] = value
    return out


def _merge(a: dict, b: dict) -> dict:
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            _merge(a[k], v)
        else:
            a[k] = v
    return a


def build_update(patch: dict) -> tuple[str, dict]:
    """Turn {mask_path: value} into (update_mask, body). Only WRITABLE_MASKS are allowed,
    so a UI bug can't replace the whole config or the primary destination."""
    bad = [k for k in patch if k not in WRITABLE_MASKS]
    if bad:
        raise ValueError(f"unsupported model-service field(s): {', '.join(bad)}; "
                         f"allowed: {', '.join(WRITABLE_MASKS)}")
    if not patch:
        raise ValueError("empty patch")
    body: dict = {}
    for k, v in patch.items():
        _merge(body, _nest(k, v))
    return ",".join(patch.keys()), body


def update_model_service(name: str, patch: dict, user_token: str | None = None,
                         etag: str | None = None) -> dict:
    """PATCH a model service with a granular update mask (never `config`, which would
    clear omitted fields)."""
    mask, body = build_update(patch)
    q = {"update_mask": mask}
    if etag:
        q["etag"] = etag
    w = _client(user_token)
    return w.api_client.do("PATCH", f"{MODEL_SERVICES_API}/{quote(name, safe='.-_')}",
                           query=q, body=body) or {}


def build_grant(principal: str, privileges: list[str] | None = None) -> dict:
    return {"changes": [{"principal": principal, "add": list(privileges or ["EXECUTE"])}]}


def grant_execute(name: str, principal: str, user_token: str | None = None) -> dict:
    """Grant EXECUTE on a model service (the UC privilege that replaces CAN_QUERY).
    The principal also needs USE CATALOG / USE SCHEMA on the parents; this does not
    touch those shared grants."""
    w = _client(user_token)
    return w.api_client.do("PATCH", f"{PERMISSIONS_API}/{quote(name, safe='.-_')}",
                           body=build_grant(principal)) or {}


def rate_limit(requests_per_min: int, key: str = "RATE_LIMIT_KEY_USER_DEFAULT") -> dict:
    """One Unity Gateway rate-limit entry, per minute. `requests=0` denies traffic."""
    return {"key": key, "renewal_period": "RATE_LIMIT_RENEWAL_PERIOD_MINUTE",
            "requests": int(requests_per_min)}
