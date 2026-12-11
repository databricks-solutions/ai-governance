# Databricks notebook source
# MAGIC %md
# MAGIC # MCP Servers - reference queries
# MAGIC
# MAGIC Follow [QUICKSTART.md](QUICKSTART.md) for the small task's preparation and stopping point.
# MAGIC These cells call the same backend check functions as the workshop app. Results can differ
# MAGIC with configuration, permissions, identity, and data arrival time; the check implementation is shared.
# MAGIC Use the complete repository in a Databricks Git folder. No app deployment is required.
# MAGIC Checks run as your notebook identity. No app-user token is forwarded by this notebook.
# MAGIC
# MAGIC Live checks start off. Run only the sections named by your quickstart. Optional checks can
# MAGIC send model requests; the policy-creation check needs a second explicit write gate.
# MAGIC Do not use Run All as a substitute for the manual steps or reviewing test-resource targets.

# COMMAND ----------

# MAGIC %pip install -r ../../workshop_app/requirements.txt

# COMMAND ----------

from pathlib import Path
import sys

repo = next((candidate for candidate in [Path.cwd(), *Path.cwd().parents]
             if (candidate / "accelerators/_shared.py").is_file()
             and (candidate / "workshop_app/config/workshop.yaml").is_file()), None)
if repo is None:
    raise RuntimeError("Open this notebook from its folder in the complete repository checkout.")
shared_path = str(repo / "accelerators")
if shared_path not in sys.path:
    sys.path.insert(0, shared_path)
from _shared import create_widgets, initialize

create_widgets(dbutils)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Setup: fill the widgets, then run this cell
# MAGIC Required: warehouse_id, catalog, and schema. The schema must already exist.
# MAGIC Use the service widget for the model-service name. Set MCP/project widgets only for tasks
# MAGIC that use them. Edit workshop_app/config/workshop.yaml if a remaining model or policy input
# MAGIC needs to differ from its example. Rerun this setup cell after changing configuration widgets.
# MAGIC Enable run_live_checks only after reviewing the target. allow_write_checks remains no
# MAGIC unless you deliberately create a new policy function. Preparation makes no workspace calls.

# COMMAND ----------

check, results = initialize(dbutils, repo, globals().get("results", {}))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 1 - Inventory MCP services (`mcp_inventory`)
# MAGIC Inspect the actual shared app result and save evidence for the target named in your quickstart. Resolve missing access or configuration before recording completion.

# COMMAND ----------

result = check("mcp_inventory")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2 - Managed MCP: UC functions as tools (`mcp_managed_tools`)
# MAGIC Inspect the actual shared app result and save evidence for the target named in your quickstart. Resolve missing access or configuration before recording completion.

# COMMAND ----------

result = check("mcp_managed_tools")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3 - MCP Service: the live tool surface (`mcp_service_tools`)
# MAGIC Inspect the actual shared app result and save evidence for the target named in your quickstart. Resolve missing access or configuration before recording completion.

# COMMAND ----------

result = check("mcp_service_tools")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 4 - Who is allowed to call it (`mcp_grants`, Plane 2)
# MAGIC Inspect the actual shared app result and save evidence for the target named in your quickstart. Resolve missing access or configuration before recording completion.

# COMMAND ----------

result = check("mcp_grants")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 5 - Prove on-behalf-of identity (`mcp_obo`)
# MAGIC The app check requires a forwarded app-user token to claim on-behalf-of execution. This standalone notebook does not supply that token; preserve its action-required result. Notebook identity is not proof of app token forwarding.

# COMMAND ----------

result = check("mcp_obo")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 6 - Confirm a policy can attach here (`mcp_policy_target`, Plane 3)
# MAGIC Inspect the actual shared app result and save evidence for the target named in your quickstart. Resolve missing access or configuration before recording completion.

# COMMAND ----------

result = check("mcp_policy_target")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 7 - Write the contextual policy (`create_mcp_policy`, Plane 3)
# MAGIC This explicit check creates or replaces the named SQL function. Choose a new workshop-only function name and enable allow_write_checks only for this cell. It does not attach the policy.

# COMMAND ----------

result = check("create_mcp_policy")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 8 - Verify DENY / ALLOW logic (`mcp_policy_enforcement`)
# MAGIC This evaluates synthetic tool-call events. Inspect both decisions. An action-required result can mean the logic matched but live enforcement remains unproven.

# COMMAND ----------

result = check("mcp_policy_enforcement")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 9 - Review read/write tool classifications (`mcp_readonly_enforcement`)
# MAGIC Tool-name classification is heuristic. It neither attaches a policy nor proves that a write is denied.

# COMMAND ----------

result = check("mcp_readonly_enforcement")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 10 - External-MCP readiness (`mcp_external_readiness`)
# MAGIC Inspect the actual shared app result and save evidence for the target named in your quickstart. Resolve missing access or configuration before recording completion.

# COMMAND ----------

result = check("mcp_external_readiness")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 11 - Scan tools for poisoning (`mcp_tool_metadata_scan`)
# MAGIC Inspect the actual shared app result and save evidence for the target named in your quickstart. Resolve missing access or configuration before recording completion.

# COMMAND ----------

result = check("mcp_tool_metadata_scan")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 12 - What was actually recorded (`mcp_telemetry`)
# MAGIC Inspect the actual shared app result and save evidence for the target named in your quickstart. Resolve missing access or configuration before recording completion.

# COMMAND ----------

result = check("mcp_telemetry")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Save your result and stop
# MAGIC Review the target, caller identity, observed result, and unresolved blockers. Keep the
# MAGIC notebook output with your notes. The `results` dictionary contains the returned app-check
# MAGIC results for this Python session; save it before restarting compute. It does not update an
# MAGIC app's shared progress store. Follow the quickstart's cleanup instructions and restore any
# MAGIC temporary settings. No result marks a manual outcome complete automatically.
