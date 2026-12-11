# Databricks notebook source
# MAGIC %md
# MAGIC # Start here: AI Governance Workshop without the app
# MAGIC
# MAGIC Follow the numbered path in [reference/README.md](README.md). Prepare access first,
# MAGIC then run setup, readiness, Control, Choice, Cost, and the results cells below.
# MAGIC This notebook loads the same instructions and executable checks as the app.
# MAGIC Calls run as **your notebook identity**, not an app service principal. Results stay separate.
# MAGIC
# MAGIC Run each activity's instruction cell before its check. Live checks start **off**.
# MAGIC Enabling them allows SQL/API reads and two short model prompts in the default core.
# MAGIC Configure the workshop-only service and guardrail manually when the instructions ask.
# MAGIC Do not use Run All as a substitute for the manual activities.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Setup
# MAGIC Clone the complete repository into a Databricks Git folder, open this notebook there,
# MAGIC and attach supported Python compute. The compute must reach your SQL warehouse and
# MAGIC workspace APIs. The package-install cell needs access to your Python package registry.
# MAGIC The notebook does not deploy an app, create a schema, or grant permissions.

# COMMAND ----------

# MAGIC %pip install -r ../workshop_app/requirements.txt

# COMMAND ----------

import json
import os
from pathlib import Path
import sys
from datetime import datetime, timezone

import yaml
from IPython.display import Markdown, display as show

# Locate the full checkout; importing a single notebook without the repo is insufficient.
repo = next((p for p in [Path.cwd(), *Path.cwd().parents]
             if (p / "workshop_app/config/steps.yaml").exists()), None)
if repo is None:
    raise RuntimeError("Open this notebook from the full repository's reference Git folder.")

# Set these widgets before running the configuration cell.
dbutils.widgets.text("warehouse_id", "", "SQL warehouse ID")
dbutils.widgets.text("catalog", "", "Existing catalog")
dbutils.widgets.text("schema", "workshop", "Existing workshop schema")
dbutils.widgets.text("service", "governed", "Workshop model service")
dbutils.widgets.text("results_directory", "", "Optional existing /Volumes/... export directory")
dbutils.widgets.dropdown("restore_saved_results", "no", ["no", "yes"], "Restore a previous notebook export")
dbutils.widgets.dropdown("run_live_checks", "no", ["no", "yes"], "Run live checks (SQL/API/model usage)")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Configure and check readiness
# MAGIC Set the warehouse ID, existing catalog/schema, and model-service name in the widgets.
# MAGIC Ask the schema owner to create a dedicated workshop schema if needed. Select available
# MAGIC model destinations in workshop_app/config/workshop.yaml before creating your service.
# MAGIC Set run_live_checks to yes when ready to make workspace calls, then run this cell again.
# MAGIC Review the printed workspace URL before proceeding. No CLI profile applies inside a
# MAGIC Databricks notebook: its execution identity supplies authentication.

# COMMAND ----------

required = {key: dbutils.widgets.get(key).strip() for key in ("warehouse_id", "catalog", "schema", "service")}
if any(not value for value in required.values()):
    raise ValueError("Fill warehouse_id, catalog, schema, and service widgets before continuing.")

from databricks.sdk import WorkspaceClient

workspace = WorkspaceClient()
# Databricks Runtime normally supplies this variable. Do not set it to impersonate a runtime locally.
if not os.environ.get("DATABRICKS_RUNTIME_VERSION"):
    raise RuntimeError("Run this notebook on Databricks Runtime; use an explicit profile for local tools.")

os.environ["DATABRICKS_WAREHOUSE_ID"] = required["warehouse_id"]
os.environ["WORKSHOP_CATALOG"] = required["catalog"]
os.environ["WORKSHOP_SCHEMA"] = required["schema"]
sys.path.insert(0, str(repo / "workshop_app"))
from server import config
config.get_config.cache_clear()
settings = config.get_config()
settings["governed_endpoint"]["service"] = required["service"]
from server.tests_registry import run_test
from server.poc import build_poc_doc, render_markdown

content = yaml.safe_load((repo / "workshop_app/config/steps.yaml").read_text())
activities = {step["id"]: (group, step) for group in content["pillars"] for step in group["steps"]}
# Preserve results when rerunning a cell in the same Python session. Export before a restart.
results = globals().get("results", {})
print("Workspace:", workspace.config.host)
print("Notebook identity:", workspace.current_user.me().user_name)
print("Workshop service:", config.governed_service_fqn())
print("Live checks:", dbutils.widgets.get("run_live_checks"))


def instructions(step_id):
    group, step = activities[step_id]
    text = step["concept"].replace("app identity", "notebook identity").replace("app service principal", "notebook identity").replace("this app", "this notebook")
    show(Markdown(f"## {step['title']} ({step['duration_minutes']} min)\n\n" + text))
    show(Markdown("**Notebook action:** instructions that name an app button map to the action or verification printed by the following `check(...)` cell. Manual workspace/account-console actions still happen in Databricks. Pause between manual setup and checks. Use the `confirm(...)` line to record Done, N/A, or follow-up work; this notebook has no app navigation buttons."))
    print("Location:", step.get("where"), "| Checks run as your notebook identity.")


def check(step_id):
    if dbutils.widgets.get("run_live_checks") != "yes":
        print("Live checks are off. Read the instructions first, then set run_live_checks=yes.")
        return
    _, step = activities[step_id]
    record = results.setdefault(step_id, {"outcome": None, "notes": "", "checks": {}})
    for kind in ("action", "verify"):
        action = step.get(kind, {})
        if not action.get("test"):
            continue
        result = run_test(action["test"])
        record["checks"][kind] = result
        print(action["label"] + ":")
        print(json.dumps(result, indent=2, default=str))
        # Stop after an unsuccessful prerequisite rather than calling dependent checks blindly.
        if not result.get("ok") or result.get("status") == "action_required":
            print("Resolve this result, then rerun this activity. Leave its outcome unconfirmed.")
            break


def confirm(step_id, outcome, notes):
    """Explicitly confirm evidence; checks never mark an outcome complete automatically."""
    if step_id not in activities or outcome not in ("done", "na", "poc"):
        raise ValueError("Use a known step ID and outcome done, na, or poc.")
    if not notes.strip():
        raise ValueError("Record evidence or a blocker in notes.")
    record = results.setdefault(step_id, {"checks": {}})
    record.update(outcome=outcome, notes=notes)
    print("Recorded:", step_id, outcome)

# COMMAND ----------

# MAGIC %md
# MAGIC ### Resume a previous session before starting activities
# MAGIC For a new workshop, keep restore_saved_results set to no. To resume, set results_directory
# MAGIC to the directory holding your notebook export, set restore_saved_results to yes, and run
# MAGIC this cell before any activity or export cell. Review the restored notes and confirmations.
# MAGIC Then set restore_saved_results back to no. Rerunning restore replaces notebook results.
# MAGIC Checks still use the current notebook identity; previous evidence records earlier work.

# COMMAND ----------

if dbutils.widgets.get("restore_saved_results") == "yes":
    from server.notebook_results import restore_results
    restored = restore_results(dbutils.widgets.get("results_directory").strip(), activities,
                               service=config.governed_service_fqn())
    results.clear()
    results.update(restored)
    print(f"Restored {len(results)} activity records. Review evidence, then turn restore_saved_results to no.")
else:
    print("Restore skipped. Existing in-session results remain available.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Readiness
# MAGIC Run the instructions and checks below. Confirm the identity and warehouse before starting
# MAGIC Control. Each activity has a separate confirmation line; uncomment it only after inspecting
# MAGIC the evidence and replace the example notes. Use outcome="poc" for pending work or "na" for
# MAGIC work outside your scope. POC means proof of concept.

# COMMAND ----------

instructions("choice_connect")

# COMMAND ----------

check("choice_connect")
# confirm("choice_connect", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

instructions("control_model_service")

# COMMAND ----------

check("control_model_service")
# confirm("control_model_service", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

instructions("control_endpoint_acl")

# COMMAND ----------

check("control_endpoint_acl")
# confirm("control_endpoint_acl", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

instructions("control_guardrails")

# COMMAND ----------

check("control_guardrails")
# confirm("control_guardrails", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

instructions("control_audit")

# COMMAND ----------

check("control_audit")
# confirm("control_audit", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

instructions("choice_list_endpoints")

# COMMAND ----------

check("choice_list_endpoints")
# confirm("choice_list_endpoints", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

instructions("choice_model_services")

# COMMAND ----------

check("choice_model_services")
# confirm("choice_model_services", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

instructions("choice_default_access")

# COMMAND ----------

check("choice_default_access")
# confirm("choice_default_access", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

instructions("cost_spend_by_model")

# COMMAND ----------

check("cost_spend_by_model")
# confirm("cost_spend_by_model", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

instructions("cost_rate_limits")

# COMMAND ----------

check("cost_rate_limits")
# confirm("cost_rate_limits", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

instructions("cost_budgets")

# COMMAND ----------

check("cost_budgets")
# confirm("cost_budgets", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

instructions("cost_usage")

# COMMAND ----------

check("cost_usage")
# confirm("cost_usage", outcome="done", notes="Replace with the evidence you reviewed.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Review and export results
# MAGIC Run this cell to generate the same POC report format as the app. It includes all core
# MAGIC activities and your explicit confirmations, with pending activities as follow-up work.
# MAGIC A passing automated check alone never marks an activity Done.
# MAGIC Set results_directory to a writable existing /Volumes/catalog/schema/volume/path if you
# MAGIC want files. The export overwrites workshop_outcomes.json and ai-governance-poc-doc.md there.
# MAGIC Leave it blank to inspect and copy the results from this notebook's output instead.

# COMMAND ----------

outcome_groups = []
for group in content["pillars"]:
    rows = []
    for step in group["steps"]:
        if step.get("stage") == "extension":
            continue
        saved = results.get(step["id"], {})
        outcome = saved.get("outcome")
        rows.append({"step_id": step["id"], "title": step["title"], "criterion": step["outcome"],
                     "status": "done (marked)" if outcome == "done" else "n/a" if outcome == "na" else "not_started",
                     "complete": outcome == "done", "na": outcome == "na", "poc": outcome == "poc",
                     "outcome": outcome, "notes": saved.get("notes"), "checks": saved.get("checks", {})})
    outcome_groups.append({"pillar_id": group["id"], "title": group["title"], "steps": rows})
all_rows = [s for g in outcome_groups for s in g["steps"]]
done = sum(s["complete"] for s in all_rows)
applicable = sum(not s["na"] for s in all_rows)
export = {"schema_version": 3, "generated_at": datetime.now(timezone.utc).isoformat(),
          "execution_route": "notebook", "service": config.governed_service_fqn(), "execution_identity": workspace.current_user.me().user_name,
          "pillars": outcome_groups, "accelerators": [],
          "poc_items": [{"pillar_id": g["pillar_id"], **s} for g in outcome_groups for s in g["steps"] if s["poc"]],
          "summary": {"done": done, "applicable": applicable, "na": len(all_rows) - applicable,
                      "pct": round(100 * done / applicable) if applicable else 0}}
report = render_markdown(build_poc_doc(export))
show(Markdown(report))
export_json = json.dumps(export, indent=2, default=str)
export_dir = dbutils.widgets.get("results_directory").strip()
if export_dir:
    destination = Path(export_dir)
    if not export_dir.startswith("/Volumes/") or not destination.is_dir():
        raise ValueError("Choose an existing writable /Volumes/... directory, or leave results_directory blank.")
    (destination / "workshop_outcomes.json").write_text(export_json)
    (destination / "ai-governance-poc-doc.md").write_text(report)
    print("Saved both result files in", destination)
else:
    print(export_json)
    print("No files written. Save these results before restarting Python or leaving compute.")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Pause, resume, or clean up
# MAGIC Export results before ending the Python session. To resume, run setup and configuration,
# MAGIC then the restore cell before Readiness with the same results_directory. Review each restored outcome
# MAGIC before rerunning checks. Restoring does not make workspace calls or change resources.
# MAGIC App and notebook results are separate; this notebook never edits app progress.

# COMMAND ----------

# COMMAND ----------

# MAGIC %md
# MAGIC ## 6. Choose a follow-up task
# MAGIC Open [accelerators/README.md](../accelerators/README.md) and choose one 15–30 minute
# MAGIC quickstart. Its instructions name any extra permissions or assets it needs.
# MAGIC Keep its evidence with these results. Optional deeper labs take separate time.
# MAGIC
# MAGIC Before cleanup, keep the exported report and any inference data your organization needs.
# MAGIC Remove only policies, grants, and services you created for this workshop, after the owner
# MAGIC confirms nothing else uses them. Do not remove a shared catalog, warehouse, schema, or
# MAGIC storage volume. This notebook does not create an app, so it has no app deployment to destroy.
