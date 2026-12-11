# Review one provider route and its credential references

**Goal:** identify an existing external-provider route and confirm that the credential fields you inspect use secret references. **Audience:** platform administrator or provider-route owner. **Target time:** 20 minutes after preparation. This task reviews configuration; it does not establish successful invocation or complete credential security.

## Before you start

The workshop app is optional. If you have not run the core, follow [workspace preparation](../../workshop_app/START_HERE.md#1-prepare-your-workspace), then use the prerequisites below. For the app route, [deploy and configure the app](../../workshop_app/START_HERE.md#4-deploy-and-open-the-app) first. App checks usually run as the app identity; notebook checks run as the notebook user. Arrange permissions for the identity you will use.

For the notebook route, open this repository as a Databricks Git folder, then open the named notebook. Attach compatible notebook compute and run the package and widget cells. Fill the required `warehouse_id`, `catalog`, and `schema` widgets, then run the setup cell. Set `run_live_checks` to `yes` only when ready. Use `service` for a model-service name. Run only the sections named below; each calls the app's shared check function. Rerun setup after changing configuration widgets. The notebook does not update the app's saved outcomes. A longer notebook can contain writes or model calls outside this task.

You need one existing external-model route, its name, permission to read its configuration, and permission to list secret scopes if you use that notebook cell. Ask the route owner for the provider and expected credential field. If your workspace has no provider route, arrange provider access, network egress, and secret-backed setup with the owner before this task.

## Steps

1. Open `reference_queries.py`, run package/setup, then run **Step 1 – Inventory current provider access**. Find the route name supplied by its owner.
2. Run **Step 2 – Route a provider through the Gateway**. Treat the result as a name-based discovery hint. It can miss routes with other names and can match unrelated names.
3. Open the target route in the workspace's serving or AI Gateway page. Review the configured provider and backend/model. Confirm these identify the provider you intended. Record the route and provider names, without credential values.
4. Run **Step 3 – Credentials in secrets, never inline**. For the target route, look for a reference of the form `{{secrets/<scope>/<key>}}`. Review the intended credential field as well: a secret reference somewhere else in a configuration does not prove that all credentials use secrets.
5. Record the route name, provider, inspected field, reference form, and unresolved findings. Never copy the secret value. Ask the route owner to fix an inline credential separately through the organization's credential process.

**Expected evidence:** a confirmed provider configuration for the target route and secret references in the inspected credential fields. A route listing or `references a secret = True` alone is insufficient.

**App route:** open **Providers**, inspect the route and credential quickstart cards, and perform the same manual provider/field review. No app result requires retrieving a provider secret value.

## If it does not work

- If discovery finds nothing, use the exact name from the owner. Name heuristics do not prove absence of provider routes.
- If a credential uses OAuth or another supported mechanism, record that mechanism and ask the owner for its configuration evidence. Do not label it an inline API key or force a secret reference where none applies.
- If permission prevents inspecting configuration, record the exact permission issue and request review by the route owner.

## Cleanup

This task reads metadata and changes no route or credential. Keep your findings. Do not delete a secret scope, rotate a key, or alter a shared route as cleanup.

## Save the result and stop

Record the service or asset name, time, identity, observed result, and any blocker. Save your evidence notes alongside the exported report. In the app, open **Outcomes** and mark **Done** only for outcomes the evidence supports. Use **Add to POC** for unresolved work. Export the POC document and outcomes JSON. Without the app, save a copy of the notebook output and those same notes.

This completes the tactical task. The other exercises in this folder are optional follow-up work. Their setup and run time are separate from this task.
