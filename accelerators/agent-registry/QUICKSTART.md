# Review one registered agent's owner and versions

**Goal:** find one agent registered as a Unity Catalog model and record its owner and version history. **Audience:** agent developer or platform administrator. **Target time:** 15 minutes after preparation. This task inspects registration; it does not deploy or evaluate the agent.

## Before you start

The workshop app is optional. If you have not run the core, follow [workspace preparation](../../workshop_app/START_HERE.md#1-prepare-your-workspace), then use the prerequisites below. For the app route, [deploy and configure the app](../../workshop_app/START_HERE.md#4-deploy-and-open-the-app) first. App checks usually run as the app identity; notebook checks run as the notebook user. Arrange permissions for the identity you will use.

For the notebook route, open this repository as a Databricks Git folder, then open the named notebook. Attach compatible notebook compute and run the package and widget cells. Fill the required `warehouse_id`, `catalog`, and `schema` widgets, then run the setup cell. Set `run_live_checks` to `yes` only when ready. Use `service` for a model-service name. Run only the sections named below; each calls the app's shared check function. Rerun setup after changing configuration widgets. The notebook does not update the app's saved outcomes. A longer notebook can contain writes or model calls outside this task.

You need one existing registered agent, its catalog and schema, and permission to read registered models and their versions. Ask the agent's owner for its full registered name. Registered models can represent many kinds of models; a model name alone does not establish that it is an agent.

If you do not have a registered agent, complete the separate [agent-building notebook](agent_framework.py) with its owner first. That setup falls outside this task's time estimate.

## Steps

1. Open `reference_queries.py` and run its package/setup cells. Set `catalog` and `schema` to the location of the agent you want to inspect.
2. Run **Step 1 – Inventory registered agents & tools**. Find the registered name supplied by the owner. An empty list means you have not yet found an asset to inspect.
3. Run **Step 2 – Confirm versioning & ownership**. Find the same name. Record the owner and number of versions.
4. In the workspace, open **Catalog**, navigate to that catalog and schema, and open the registered model. Open its versions list. Record one version number and the artifact or run that produced it.
5. Confirm the named owner is the person or group responsible for this agent. Record an unresolved owner or missing version as a follow-up; do not infer it from a nonempty list of unrelated models.

**Expected evidence:** the same full registered name in the inventory and version results, a named owner, and at least one version. This does not prove rollback, quality, traces, or endpoint controls.

**App route:** configure the app catalog/schema to the agent's location before deployment. Open **Agents**, run its two quickstart cards, and inspect the row for your target. If the app targets a dedicated workshop schema and your agent lives elsewhere, use the notebook route; do not deploy a new workshop over a shared application schema merely to list its models.

## If it does not work

- If the list is empty, check the catalog/schema and ask the owner to confirm registration. A deployed endpoint does not necessarily imply a Unity Catalog model registration.
- If listing versions fails, ask the model owner to check your read permissions. A zero count after an error is not proof that no versions exist.
- If the owner is unexpected, record a follow-up for the current owner. Do not transfer ownership on a shared model during this task.

## Cleanup

This task reads metadata and creates no model versions. Keep your evidence. Leave registration, aliases, and ownership unchanged unless the current owner approves a separate change.

## Save the result and stop

Record the service or asset name, time, identity, observed result, and any blocker. Save your evidence notes alongside the exported report. In the app, open **Outcomes** and mark **Done** only for outcomes the evidence supports. Use **Add to POC** for unresolved work. Export the POC document and outcomes JSON. Without the app, save a copy of the notebook output and those same notes.

This completes the tactical task. The other exercises in this folder are optional follow-up work. Their setup and run time are separate from this task.
