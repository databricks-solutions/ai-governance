# Check one MCP policy's decisions

**Goal:** create a small policy function and confirm that two example tool calls return the intended ALLOW and DENY decisions. **Audience:** platform administrator or developer. **Target time:** 25 minutes after preparation; allow extra time for setup. This task tests policy logic, not live enforcement.

## Before you start

The workshop app is optional. If you have not run the core, follow [workspace preparation](../../workshop_app/START_HERE.md#1-prepare-your-workspace), then use the prerequisites below. For the app route, [deploy and configure the app](../../workshop_app/START_HERE.md#4-deploy-and-open-the-app) first. App checks usually run as the app identity; notebook checks run as the notebook user. Arrange permissions for the identity you will use.

For the notebook route, open this repository as a Databricks Git folder, then open the named notebook. Attach compatible notebook compute and run the package and widget cells. Fill the required `warehouse_id`, `catalog`, and `schema` widgets, then run the setup cell. Set `run_live_checks` to `yes` only when ready. Use `service` for a model-service name. Run only the sections named below; each calls the app's shared check function. Rerun setup after changing configuration widgets. The notebook does not update the app's saved outcomes. A longer notebook can contain writes or model calls outside this task.

You need an existing MCP Service you can inspect; a catalog and schema you can use; SQL compute; and permission to create and execute a new SQL function. MCP means Model Context Protocol. Use a service registered as a Unity Catalog MCP Service; a managed functions endpoint is a different object and cannot carry this policy. Ask its owner for its full name, such as `catalog.schema.service`.

## Steps

1. Open `reference_queries.py`. In setup, set `warehouse_id`, `catalog`, `schema`, and `mcp_service`. Use a new `policy_function` name, for example `workshop_tool_policy`; the notebook uses `CREATE OR REPLACE FUNCTION`, so do not choose a shared function.
2. Run **Step 3 – MCP Service: the live tool surface**. Each section now calls the shared app check independently, so you do not need to run earlier optional sections. Record two distinct tool names from the result. Set `deny_tools` to one of them, and set `allow_probe_tool` to the other. Rerun the setup cell to apply those changed widgets before creating the function. The provided GitHub service may expose only reads: denying a named read tool can test the logic, but does not establish read-only enforcement.
3. Run **Step 6 – Confirm a policy can attach here**. Confirm the result names your full service and reports the `MCP_SERVICE` securable type. If the check cannot confirm that type, stop and review the available-service details or permissions.
4. Run **Step 7 – Write the contextual policy** only after reviewing the catalog, schema, and new function name. Set `allow_write_checks=yes` to allow that explicit creation check, then run its cell. Expect a result naming the function; turn the write gate back to `no` afterward. This creates or replaces only the named function and does not attach it.
5. In **Step 8 – Verify DENY / ALLOW logic**, run the shared synthetic-probe check. It uses `deny_tools` and `allow_probe_tool` from setup. Expect DENY for the first name and ALLOW for the second.
6. Save the function name, both example inputs, and both decisions. Stop here. Attaching the function and proving a live tool call requires a separate approved exercise with the service owner.

**App route:** set the same service and policy inputs in `config/workshop.yaml` before deployment. Open **MCPs** and follow the three quickstart cards. The verification may show “action required” because it also describes the later enforcement exercise. Record the ALLOW/DENY details as evidence of logic only.

## If it does not work

- An empty tools list or 403 can mean missing access or incomplete provider login. Ask the service owner to check access; complete the service's login step if required, then retry.
- A function error can mean missing schema access, `CREATE FUNCTION`, or `EXECUTE`. Keep the error and ask the schema owner to check the named grant.
- If both decisions match, confirm the denied name and allowed name differ and match the configured inputs.

## Cleanup

Keep the function if you plan a later enforcement task. Otherwise, verify it is the new function from this run and ask the schema owner to remove it. Do not remove a function used by an attached policy. This task does not attach a policy or change the service's tool permissions.

## Save the result and stop

Record the service or asset name, time, identity, observed result, and any blocker. Save your evidence notes alongside the exported report. In the app, open **Outcomes** and mark **Done** only for outcomes the evidence supports. Use **Add to POC** for unresolved work. Export the POC document and outcomes JSON. Without the app, save a copy of the notebook output and those same notes.

This completes the tactical task. The other exercises in this folder are optional follow-up work. Their setup and run time are separate from this task.
