# Check one developer's coding-agent route

**Goal:** confirm that a coding-agent request reaches the intended governed model service and appears under the intended developer identity. **Audience:** developer or platform administrator. **Target time:** 20 minutes after preparation, excluding telemetry delay.

## Before you start

The workshop app is optional. If you have not run the core, follow [workspace preparation](../../workshop_app/START_HERE.md#1-prepare-your-workspace), then use the prerequisites below. For the app route, [deploy and configure the app](../../workshop_app/START_HERE.md#4-deploy-and-open-the-app) first. App checks usually run as the app identity; notebook checks run as the notebook user. Arrange permissions for the identity you will use.

For the notebook route, open this repository as a Databricks Git folder, then open the named notebook. Attach compatible notebook compute and run the package and widget cells. Fill the required `warehouse_id`, `catalog`, and `schema` widgets, then run the setup cell. Set `run_live_checks` to `yes` only when ready. Use `service` for a model-service name. Run only the sections named below; each calls the app's shared check function. Rerun setup after changing configuration widgets. The notebook does not update the app's saved outcomes. A longer notebook can contain writes or model calls outside this task.

You need a coding client already configured to use your workspace Gateway, a known model-service name, and permission to read `system.ai_gateway.usage`. The model-service name has three parts, such as `catalog.schema.service`. Ask the service owner for the supported client configuration and login method. Complete installation and sign-in before starting. Client protocols differ; an OpenAI-compatible URL is not interchangeable with every provider-native client URL.

## Steps

1. Open the coding client's connection settings. Record the workspace host, API path, model-service name, and signed-in developer identity. Keep credentials out of your notes. Confirm these values with the service owner.
2. Start a new client session. Send: `Explain what a rate limit does in two sentences. Do not use tools or change files.` Record the request time and the selected model.
3. Open `reference_queries.py`, run setup, then run **Step 1 – Is it actually routed?**. Find the target full model-service name under `service_name`. A row that only names a legacy endpoint does not prove this model-service route.
4. Run **Step 2 – Per-developer attribution**. Find the intended developer under `requester` and inspect the client/API type. These queries aggregate seven days of traffic, so matching older rows alone does not identify the request from step 2. The returned result includes the SQL that produced these rows. Copy it to your SQL editor, narrow its time filter to your request window, and compare with the client time before recording completion. Keep that filtered evidence alongside the shared check result.
5. Save both results. If telemetry has not arrived, wait and rerun these read-only queries. Do not repeatedly generate prompts just to fill the table.

**Expected evidence:** recent usage for the intended service and developer, consistent with the client/API path. This task does not measure cost savings or prove that a rate limit or guardrail blocked a request.

**App route:** open **Coding** and run **Confirm it is actually routed** and **Attribute spend per developer**. Review the detailed rows, not just the result badge. Use the returned SQL with a narrower time filter in your SQL editor if the aggregated result cannot distinguish your test request.

## If it does not work

- If the client cannot connect, check the workspace host, client-specific API path, service name, and sign-in. Ask the owner for the supported configuration rather than trying a different production route.
- If the query fails, ask the administrator to check `USE CATALOG`, `USE SCHEMA`, and `SELECT` for the query identity.
- If rows remain empty after telemetry delay, confirm that the client's user-agent string matches the notebook filter. The filter recognizes several common clients, not every client.
- A shared service principal can attribute traffic to that shared identity. Record that limitation; do not label it per-developer evidence.

## Cleanup

Close the test session. Keep or restore the client configuration according to your team's normal setup. This task sends one small model request and does not burst traffic, change rate limits, or edit files.

## Save the result and stop

Record the service or asset name, time, identity, observed result, and any blocker. Save your evidence notes alongside the exported report. In the app, open **Outcomes** and mark **Done** only for outcomes the evidence supports. Use **Add to POC** for unresolved work. Export the POC document and outcomes JSON. Without the app, save a copy of the notebook output and those same notes.

This completes the tactical task. The other exercises in this folder are optional follow-up work. Their setup and run time are separate from this task.
