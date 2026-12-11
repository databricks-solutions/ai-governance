# Start here: run the workshop without the app

This route runs the same workshop instructions and checks from a Databricks notebook. It uses your notebook identity and does not require an app deployment. The core follows **readiness → Control → Choice → Cost → results**. Allow 120 minutes after preparation, including results review and a recovery buffer.

## 1. Prepare access

Use the [preparation checklist](../workshop_app/docs/PREREQUISITES.md). Ask your administrator to confirm Unity Gateway availability, an existing workshop catalog/schema, a running SQL warehouse, and permission to create a model service. You need access to the chosen model destination. The identity running the notebook needs the grants that the app route gives its service principal.

For reporting, request access to `system.ai_gateway` and `system.access`. Internal-model dollar reporting also needs `system.billing`. Missing grants leave those checks unresolved; they do not establish zero spend or successful enforcement. Prepare a budget only if you plan to review it.

**Expected result:** you know the workspace URL, warehouse ID, existing catalog/schema, available model name, and the identity that will run your notebook. An administrator can help with preparation; the remaining instructions do not require a facilitator.

## 2. Open the full repository

In your Databricks workspace, create a Git folder from `https://github.com/databricks-solutions/ai-governance.git`. Open [core_walkthrough.py](core_walkthrough.py) inside that folder and attach Python compute that can reach your workspace APIs and SQL warehouse.

Run the setup cells in order. The package cell installs the app's Python dependencies so the notebook can reuse its checks. Keep the full checkout: importing just this notebook leaves out the shared instructions, queries, and checks.

**Expected result:** setup locates `workshop_app/config/steps.yaml` and imports the check functions. If packages cannot install, ask your platform owner to provide the dependencies in [requirements.txt](../workshop_app/requirements.txt) through your approved package registry.

## 3. Configure and check readiness

Fill the notebook widgets with your warehouse ID, catalog, existing schema, and workshop service name. Review the available model names in [workshop.yaml](../workshop_app/config/workshop.yaml). The default service name is `governed`; its full name becomes `<catalog>.<schema>.governed`.

Leave `run_live_checks` set to `no` while reading instructions. Set it to `yes` when ready to make SQL/API calls and short model requests, then rerun the configuration cell. Review the printed workspace and identity. Run **Connect to the workspace** and inspect the SQL result before starting Control.

If you use terminal commands separately, choose a named CLI profile explicitly:

```bash
databricks auth login --host <workspace-url> --profile <profile>
databricks current-user me --profile <profile>
databricks warehouses list --profile <profile>
```

The notebook itself uses its Databricks Runtime identity, without a CLI profile. Its results do not change the app's progress store.

## 4. Work through Control, Choice, and Cost

Each activity has an instruction cell followed by its check cell. Read **Goal**, **Before you start**, and **Steps**, then perform any manual workspace action before running the check. Compare its output with **Expected result / Check your work**. Follow **If it does not work** before retrying.

| Phase | Scheduled activities | Minutes |
|---|---|---:|
| Readiness and introduction | Check identity, SQL, and scope | 10 |
| Control | Create service, review access, test guardrail, review audit evidence | 35 |
| Choice | Inspect recent traffic, call the governed name, review model access | 20 |
| Cost | Review spend, configured limits, prepared budget, and attribution | 30 |
| Results | Review confirmations and export next actions | 15 |
| Buffer | Questions, transitions, or recovery | 10 |
| **Total** | | **120** |

The notebook loads the current core from the same configuration as the app. It keeps model comparisons, routing, and contextual MCP policy work outside the default path.

Do not use **Run All** to skip manual setup. The default core check cells can read SQL/API data and send two short synthetic model prompts when live checks are on. A check stops its activity when it needs action. An error or empty report does not establish successful governance.

After checking the evidence, uncomment that activity's `confirm(...)` line, replace the example note, and choose `done`, `na`, or `poc`. POC means proof of concept: work that needs follow-up. The notebook never marks a step complete just because a check passed.

## 5. Export results

Run the results cell. It creates the same POC document format as the app, with your confirmed activities and unresolved next actions.

For file exports, set `results_directory` to an existing directory you can write under `/Volumes/<catalog>/<schema>/<volume>/...`. The export writes `workshop_outcomes.json` and `ai-governance-poc-doc.md`, replacing files with those names in that directory. Keep a separate directory for each workshop run. If you leave the widget blank, the notebook displays the report and JSON for you to save from the output.

**Expected result:** the report names the service and identity, records what each check established, and lists unresolved tasks. Assign owners and dates before sharing it.

## 6. Pause, resume, and clean up

Save the exports before restarting Python or stopping compute. Notebook variables do not provide durable progress. To resume, rerun setup/configuration, set `results_directory` to your previous export directory, and set `restore_saved_results` to `yes`. Run the restore cell before Readiness or any export cell, review the recovered evidence, then return that widget to `no`. Restoring results does not change resources or rerun checks.

Before cleanup, preserve your report and any inference records your organization needs. Ask the resource owner to confirm that workshop-created policies, grants, and model services have no other users, then remove only those resources. This route creates no app or bundle resources. Keep shared catalogs, schemas, warehouses, and volumes intact.

## 7. Choose one tactical task

Open the [accelerator index](../accelerators/README.md) and choose a 15–30 minute quickstart for one goal. Each task explains its own prerequisites, actions, evidence, recovery, and stopping point. Longer reference notebooks are optional further work.

For manual SQL inspection, the plain queries live in [workshop_app/queries](../workshop_app/queries). Replace every `${placeholder}` as its header directs before pasting it into the Databricks SQL editor. The notebook reuses the app's validated query loader. The [CLI reference](cli.md) retains historical examples; check current public product documentation before using its API examples.
