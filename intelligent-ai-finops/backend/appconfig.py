"""Load and merge config/models.yaml + config/policy.yaml (§4).

Prices and policy come from config - never hardcoded in a component or a route.
"""
import os
from functools import lru_cache
from pathlib import Path

import yaml

_ROOT = Path(__file__).resolve().parent.parent
_CONFIG_DIR = _ROOT / "config"


def _env_bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


def _env_float(name: str, default: float) -> float:
    v = os.environ.get(name)
    if v is None or v.strip() == "":
        return default
    try:
        return float(v)
    except ValueError:
        return default


# Demo-mode / estimate-only fallback $/DBU. Never the primary billed-cost source.
DEMO_DBU_TO_USD = 0.07


@lru_cache(maxsize=1)
def load_config() -> dict:
    """Merged config the frontend reads via GET /api/config."""
    with open(_CONFIG_DIR / "models.yaml") as f:
        reg = yaml.safe_load(f) or {}
    models = reg.get("models", [])
    with open(_CONFIG_DIR / "policy.yaml") as f:
        policy = yaml.safe_load(f)

    # $ per DBU used ONLY for per-request ESTIMATES (routing "which candidate is cheaper",
    # the receipt on a single call, and demo mode). It is NOT the billed-cost source: in
    # system_tables mode the Cost tab prices hosted models with system.billing.list_prices
    # and external models with system.ai_gateway.external_model_spend. 0.07 is a labelled
    # demo default (the published AWS/GCP Model Serving list rate); override per workspace.
    dbu_to_usd = _env_float("FINOPS_DBU_TO_USD", DEMO_DBU_TO_USD)

    return {
        "models": models,
        "priceSources": reg.get("price_sources", {}),
        "embeddingService": os.environ.get("FINOPS_EMBED_SERVICE")
        or reg.get("embedding_service", "system.ai.gte-large-en"),
        "policy": policy,
        "dbuToUsd": dbu_to_usd,
        "demoMode": _env_bool("FINOPS_DEMO_MODE", True),
        "judgeEnabled": _env_bool("FINOPS_JUDGE_ENABLED", True),
        # V2: where the Cost tab's data comes from. "system_tables" reads real
        # spend/usage from Unity Catalog system tables via the warehouse; "demo"
        # (default) synthesises it. warehouseId is the SQL warehouse the App SP
        # queries with.
        "dataSource": os.environ.get("FINOPS_DATA_SOURCE", "demo"),
        "warehouseId": os.environ.get("FINOPS_WAREHOUSE_ID", ""),
        "dbuToUsdIsEstimate": True,
        "inferencePath": "legacy-serving-endpoints"
        if os.environ.get("FINOPS_INFERENCE_PATH", "").strip().lower() == "legacy"
        else "unity-gateway",
        "priceFootnote": (
            f"Per-request estimates = published FMAPI DBU rate card × ${dbu_to_usd:g}/DBU. "
            f"Billed spend on the Cost tab comes from system.billing.list_prices "
            f"(hosted models) and system.ai_gateway.external_model_spend (external models)."
        ),
    }
