# Databricks notebook source
# MAGIC %md
# MAGIC # Policies & Guardrails - reference queries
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
# MAGIC ## Step 1 - Safety & PII guardrail on input/output (`test_guardrail`)
# MAGIC Inspect the actual shared app result and save evidence for the target named in your quickstart. Resolve missing access or configuration before recording completion.

# COMMAND ----------

result = check("test_guardrail")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2 - Mask vs block (`pii_mask_vs_block`)
# MAGIC Use synthetic data on a dedicated test service. Compare the actual result under each prepared MASK/BLOCK configuration and restore the original settings.

# COMMAND ----------

result = check("pii_mask_vs_block")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3 - How a block is delivered (`guardrail_block_shape`)
# MAGIC Only a guardrail-specific block counts. An authentication failure, timeout, or missing service does not prove enforcement or fail-closed evaluation behavior.

# COMMAND ----------

result = check("guardrail_block_shape")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 4 - Compare the two configured guardrail paths (`path_coverage_check`)
# MAGIC Compare the actual responses on the two configured paths. This does not prove rate-limit enforcement or coverage for every path.

# COMMAND ----------

result = check("path_coverage_check")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 5 - Guardrail + judge readiness (`pii_safety_readiness`)
# MAGIC This checks available benchmark sources. It does not run a labeled-set effectiveness benchmark.

# COMMAND ----------

result = check("pii_safety_readiness")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 6 - Review guardrail activity (`guardrail_activity`)
# MAGIC Inspect the actual shared app result and save evidence for the target named in your quickstart. Resolve missing access or configuration before recording completion.

# COMMAND ----------

result = check("guardrail_activity")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Save your result and stop
# MAGIC Review the target, caller identity, observed result, and unresolved blockers. Keep the
# MAGIC notebook output with your notes. The `results` dictionary contains the returned app-check
# MAGIC results for this Python session; save it before restarting compute. It does not update an
# MAGIC app's shared progress store. Follow the quickstart's cleanup instructions and restore any
# MAGIC temporary settings. No result marks a manual outcome complete automatically.
