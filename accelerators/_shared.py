"""Notebook adapter for the workshop app's executable checks.

Import from a complete repository checkout. Importing this module makes no workspace calls.
Each notebook creates widgets, then calls initialize() after the participant fills them in.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

# The explicit write gate applies even when live read/model checks are enabled.
_WRITE_CHECKS = {"create_mcp_policy", "apply_tags"}


def create_widgets(dbutils: Any) -> None:
    """Create the same explicit inputs for every reference notebook."""
    inputs = (
        ("warehouse_id", "", "SQL warehouse ID (required)"),
        ("catalog", "", "Existing catalog (required)"),
        ("schema", "", "Existing workshop schema (required)"),
        ("service", "governed", "Workshop model service name or full name"),
        ("project", "ai_governance_workshop", "Project tag"),
        ("mcp_service", "system.ai.github", "MCP Service full name"),
        ("policy_function", "workshop_tool_policy", "New MCP policy function name"),
        ("deny_tools", "get_file_contents", "Denied tool names, comma-separated"),
        ("allow_probe_tool", "get_commit", "Different allowed tool name"),
        ("identity_probe_tool", "get_me", "Identity-echo read tool"),
        ("inference_table_prefix", "workshop_governed", "Inference table prefix"),
    )
    for name, default, label in inputs:
        dbutils.widgets.text(name, default, label)
    dbutils.widgets.dropdown("run_live_checks", "no", ["no", "yes"],
                             "Enable SQL/API/model checks")
    dbutils.widgets.dropdown("allow_write_checks", "no", ["no", "yes"],
                             "Allow explicit policy/function write checks")


def initialize(dbutils: Any, repo: Path, results: dict | None = None):
    """Bind app checks to the notebook identity and explicit widget configuration.

    Returns (check, results). No workspace request or SQL statement runs during setup.
    Rerun this function after changing configuration widgets. The live/write gates refresh
    on every check so a participant can turn execution off without rerunning setup.
    """
    if not os.environ.get("DATABRICKS_RUNTIME_VERSION"):
        raise RuntimeError(
            "Run on Databricks notebook compute. For local tools, choose an explicit profile; "
            "this adapter does not select one."
        )
    repo = Path(repo).resolve()
    config_file = repo / "workshop_app" / "config" / "workshop.yaml"
    if not config_file.is_file():
        raise FileNotFoundError("Open the notebook from the complete repository checkout.")
    required = {key: dbutils.widgets.get(key).strip()
                for key in ("warehouse_id", "catalog", "schema")}
    if any(not value for value in required.values()):
        raise ValueError("Fill the warehouse_id, catalog, and schema widgets, then rerun setup.")
    os.environ["DATABRICKS_WAREHOUSE_ID"] = required["warehouse_id"]
    os.environ["WORKSHOP_CATALOG"] = required["catalog"]
    os.environ["WORKSHOP_SCHEMA"] = required["schema"]
    # Pin this checkout's shared configuration, rather than an ambient local override.
    os.environ["WORKSHOP_CONFIG"] = str(config_file)
    app_path = str(repo / "workshop_app")
    if app_path not in sys.path:
        sys.path.insert(0, app_path)
    from server import config

    config.get_config.cache_clear()
    settings = config.get_config()
    service = dbutils.widgets.get("service").strip()
    if service:
        settings.setdefault("governed_endpoint", {})["service"] = service
    settings.setdefault("governed_endpoint", {})["inference_table_prefix"] = (
        dbutils.widgets.get("inference_table_prefix").strip()
    )
    settings.setdefault("project", {})["name"] = dbutils.widgets.get("project").strip()
    mcp = settings.setdefault("mcp", {})
    mcp["builtin_service"] = dbutils.widgets.get("mcp_service").strip()
    policy = mcp.setdefault("service_policy", {})
    policy.update(
        function_name=dbutils.widgets.get("policy_function").strip(),
        deny_tools=[value.strip() for value in dbutils.widgets.get("deny_tools").split(",")
                    if value.strip()],
        allow_probe_tool=dbutils.widgets.get("allow_probe_tool").strip(),
        identity_probe_tool=dbutils.widgets.get("identity_probe_tool").strip(),
    )
    from server.tests_registry import REGISTRY, run_test

    records = results if results is not None else {}
    print("Configuration ready. Checks use the notebook execution identity.")
    print("Catalog/schema:", required["catalog"] + "." + required["schema"])
    print("Workshop service:", config.governed_service_fqn())
    print("Live checks:", dbutils.widgets.get("run_live_checks"))
    print("No workspace call ran during setup. Review the target before enabling checks.")

    def check(name: str) -> dict | None:
        """Run one unchanged app check after the participant enables live execution."""
        if name not in REGISTRY:
            raise ValueError(f"Unknown workshop check: {name}")
        if dbutils.widgets.get("run_live_checks") != "yes":
            print("Checks are off. Read this section, then set run_live_checks=yes to continue.")
            return None
        if name in _WRITE_CHECKS and dbutils.widgets.get("allow_write_checks") != "yes":
            print("Write check skipped. Review the target and function name. Set "
                  "allow_write_checks=yes only when ready, then rerun this explicit check cell.")
            return None
        result = run_test(name)
        records[name] = result
        visible = result
        if name == "audit_scan":
            # Keep the actual returned result for parity, but do not render raw audit arguments.
            visible = {**result, "detail": {
                key: value for key, value in (result.get("detail") or {}).items()
                if key != "rows"
            }}
        print(json.dumps(visible, indent=2, default=str))
        print("Review the evidence before confirming completion. A passing check can inspect "
              "configuration without proving enforcement.")
        return result

    return check, records
