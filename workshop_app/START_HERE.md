# Start here: run the AI Governance Workshop

Use this workshop to try AI access controls, guardrails, and cost reporting in your own Databricks workspace. You can work through it on your own or with a team.

The core follows **Control → Choice → Cost**. A model service gives a model a name in Unity Catalog, Databricks' catalog for data and AI assets. You will use that name to review access, test a guardrail, and inspect usage and cost.

Plan for a two hour core session after preparation. Allow extra time for your first setup. Account access and feature enablement can take several days; start the preparation checklist about a week ahead. Optional tactical quickstarts take about 15–30 minutes each. Choose one after the core; longer labs remain optional extensions.

## 1. Prepare your workspace

You need a Databricks workspace, permission to deploy an app, and permission to create a schema inside an existing Unity Catalog catalog. A schema holds related workshop resources. A SQL warehouse runs the reporting queries.

Ask an account or metastore administrator to help with feature access and grants. You can complete the workshop independently once the required access is ready.

Use the [preparation checklist](docs/PREREQUISITES.md) and its [full checklist source](config/prerequisites.yaml). Confirm:

- Your account and workspace support Unity AI Gateway and the features you plan to try.
- An existing catalog and a running SQL warehouse are available to you.
- You can create the workshop schema and app. Choose a new schema name for this workshop so its resources stay easy to identify.
- An administrator can grant the app access to usage and audit data after deployment.
- At least one foundation model is available. Model availability differs between workspaces.

If you plan to try budgets, ask the account administrator to create a small workshop budget ahead of time. If you plan to try the MCP policy activity, enable the required MCP and service-policy features first. MCP means Model Context Protocol, a way for an AI application to call tools.

**Check your work:** record your workspace URL, catalog name, warehouse ID, workshop schema name, and the administrator who can help with access. Continue when those inputs are ready.

## 2. Get the code and choose your route

For the guided app route, install [Git](https://git-scm.com/downloads), [Node.js with npm](https://nodejs.org/en/download), and the [Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/install). The CLI is the command-line tool used for deployment.

Run these commands in a terminal on your computer:

```bash
git clone https://github.com/databricks-solutions/ai-governance.git
cd ai-governance/workshop_app
```

**Expected result:** the current folder contains `databricks.yml`, `config/`, and `frontend/`.

This guide follows the app route. If your organization cannot deploy apps, use the [notebook and SQL route](../reference/README.md). That route loads the same instructions and checks in the same activity order. Stay with your chosen route while completing an exercise.

## 3. Connect and configure

Replace every `<placeholder>` below with your own value, including the angle brackets. Choose a profile name, such as `workshop`. A profile stores the connection to your workspace.

```bash
databricks auth login --host <workspace-url> --profile <profile>
databricks current-user me --profile <profile>
databricks warehouses list --profile <profile>
```

**Expected result:** login opens your browser, the second command shows your Databricks user, and the third lists the SQL warehouses you can access. Use the warehouse's `ID`, not its display name. You can also find the ID in the warehouse's **Connection details** in Databricks.

Open [config/workshop.yaml](config/workshop.yaml) in a text editor. Review these values before deployment:

| Setting | What to enter |
|---|---|
| `governed_endpoint.service` | Keep `governed` to use `<catalog>.<schema>.governed` for the workshop |
| `governed_endpoint.base_model` | A foundation model service available in your workspace |
| `governed_endpoint.fallback_model` | An available fallback model, if your exercise uses one |
| `gateway` model settings | Available model services for the Choice activities |
| `cost.routing.endpoints` | Available model services if you run the routing comparison |
| `cost.routing.dbu_to_usd` | Your negotiated dollar rate per Databricks Unit (DBU); the default gives illustrative pricing |
| `mcp.builtin_service` | An available MCP service, only if you run MCP activities |

The file already includes sample prompts and workshop tags. You can use those examples without bringing business data or an existing agent. Do not put provider API keys in this file. The Providers accelerator explains the separate credential setup.

Supply the catalog, schema, and warehouse through the deployment commands in the next step. You do not need to duplicate them in the YAML file for an app deployment. Edit `config/workshop.yaml` for deployment; `workshop.local.yaml` serves local development.

## 4. Deploy and open the app

Use the same values in both commands. For `<workshop-group>`, use an existing Databricks group whose members should open the app. Choose a unique `<workshop-app>` name using lowercase letters, digits, and hyphens, at most 30 characters. Keep that name for both commands. Use a separate bundle target for a rehearsal of an existing deployment.

```bash
databricks bundle deploy -t dev --profile <profile> \
  --var="warehouse_id=<warehouse-id>" --var="catalog=<catalog>" \
  --var="schema=<workshop-schema>" --var="workshop_group=<workshop-group>" \
  --var="app_name=<workshop-app>"

databricks bundle run ai_governance_workshop_app -t dev --profile <profile> \
  --var="warehouse_id=<warehouse-id>" --var="catalog=<catalog>" \
  --var="schema=<workshop-schema>" --var="workshop_group=<workshop-group>" \
  --var="app_name=<workshop-app>"
```

The first command builds the app and creates its schema, progress volume, and app resource. A volume stores files, including workshop progress. The second command starts the app. These actions create resources and can incur compute and model usage charges.

**Expected result:** deployment finishes without errors and the app starts. Open its URL from the command output or the workspace's **Compute → Apps** page. Open `<app-url>/api/health` in your browser. Expect:

```json
{"status":"ok","config_problems":[]}
```

This response confirms required configuration values exist. It does not check model access, SQL permissions, telemetry, or progress storage.

Get the app's identity:

```bash
databricks apps get <workshop-app> --profile <profile> --output json
```

Give the `service_principal_client_id` value to your administrator. A service principal is the app's own identity. Ask the administrator to follow the [system-schema grant instructions](README.md#the-one-manual-step-two-system-grants-account-admin). The app needs `system.ai_gateway` for usage and external-provider spend, and `system.access` for audit data. Internal-model dollar reporting also needs `system.billing`. The app identity needs `USE CATALOG` on your chosen catalog in addition to the schema privileges from the bundle.

## 5. Check readiness, then follow the core

Open **Prerequisites** in the app and review unfinished preparation. On **Start here**, expand **Check readiness**. Run its action and verification to confirm the workspace identity and SQL connection. Then open **Control**.

Work through **Control**, then **Choice**, then **Cost**. Open each step by selecting its title. Use the same sequence each time:

1. Read the outcome and concept. Check where the action happens.
2. Follow any instructions for the Databricks workspace or account console.
3. Run the action button, then **Verify** if the step provides it.
4. Read the result details. Compare them with the stated outcome.
5. Record useful evidence or a blocker in the step's notes. Select **Done** only when you have confirmed the outcome. Select **N/A** for work outside your scope, or **Add to POC** for a follow-up. POC means proof of concept.

An action that reads settings proves those settings exist. It does not prove that a request triggered enforcement. In particular, the core rate-limit check reads configured limits, and the budget check reads spend. Use separate behavioral or manual evidence before claiming that a rate limit blocked a request or a budget alert arrived.

Most checks use the app's identity. Some MCP checks use your signed-in identity. Read the result before treating it as proof of your own access.

**If a result needs action:** follow its instructions and retry. If a required feature or permission is missing, record the exact message and the role needed to resolve it. Continue only with activities that do not depend on that result. Do not mark a blocked outcome Done.

## 6. Review results and save your next actions

Open **Outcomes**. Review your Done, N/A, and follow-up selections. Add notes explaining what each result proves and what remains unresolved.

Download the POC document as PDF or Markdown and the outcomes JSON file. The document captures confirmed outcomes and follow-up work. JSON stores the results in a format other tools can read. Add owners and dates for unfinished tasks before sharing the document.

Your results should explain which service you governed, who can call it, what the guardrail did, what the rate-limit and budget checks showed, and which usage or spend records you found. Note missing evidence explicitly.

Choose an [accelerator quickstart](../accelerators/README.md) for your next goal. On Outcomes, select the tasks you want to include in exports; you can select more than one. Check that topic's README before starting. Accelerator results share the app's progress store and exports.

## 7. Pause, resume, or clean up

The app shares one progress record across everyone using that deployment. Coordinate updates with your team. Progress writes go to `/Volumes/<catalog>/<schema>/workshop_state/progress.json` by default. If a volume write fails, the app keeps the current results in memory and shows a progress-storage message. Keep the page open, download your outcomes, and select **Retry progress storage** after the app owner fixes volume access. Confirm saved progress after reopening.

To resume, reopen the same app and review **Outcomes**. Keep the same catalog, schema, and progress volume when redeploying. Save a fresh export before changing or removing resources. **Reset workshop progress** clears the shared progress; it does not remove model services or other workspace resources.

To clean up, first export results and identify the resources this run created. Remove only workshop-specific policies, grants, and model services after confirming that no other workload uses them. Then review the bundle's resource list with your administrator before destroying the app, schema, and progress volume. Preserve inference data if your organization needs it for audit. Do not delete a shared catalog, warehouse, or schema as workshop cleanup. The [app README](README.md) describes the bundle resources.

### Cleanup sequence for the app route

1. Download your outcomes and POC document. Preserve any inference data your organization needs.
2. In **Unity Gateway → Models → your workshop service → Policies**, remove only the policy created for this workshop after its owner confirms its scope. Leave shared or inherited policies to their owners.
3. On the workshop model-service page, use its delete action only after checking that no other client calls that service. Remove workshop-only inference tables only when their owner approves the retention decision.
4. From `workshop_app/`, inspect the bundle resources using `databricks bundle summary --target <target> --profile <profile>` with the same `--var` values used for deployment. Use `dev` for a new customer deployment or `rehearsal` for the separate rehearsal target.
5. After checking that the listed app, schema, and volume belong only to this run, use `databricks bundle destroy --target <target> --profile <profile>` with those same variables. Read the confirmation prompt before continuing. This deletes managed resources and can remove the progress file. If a schema still contains resources, resolve their retention with the owner; do not force-delete a shared schema.

## If something does not work

| What you see | What to do next |
|---|---|
| CLI command uses the wrong workspace | Repeat it with the profile you created in step 3; check `current-user me` before deployment |
| Deployment cannot build the frontend | Confirm Node.js and npm work and your computer can reach its configured npm registry; retry deployment after fixing the build error |
| You cannot open the app | Ask the app owner to check `CAN_USE` for your workshop group and confirm your group membership |
| Health reports missing configuration | Correct the named value and repeat both deployment commands with the same variables |
| Health passes but SQL fails | Confirm the warehouse runs and the app's identity has warehouse and catalog/schema access; ask the administrator to check the grant named in the error |
| A model or feature does not exist | Confirm availability in your workspace; choose an available model in `config/workshop.yaml`, redeploy, and retry, or record the unavailable feature as follow-up work |
| Usage or audit results are empty | Check the requested time range, grants, and whether requests reached the expected service; telemetry can lag by minutes, so save notes and retry later |
| Internal-model spend shows no dollars | Ask the administrator to check `system.billing` access; external-provider totals do not include internal DBU spend |
| Progress disappears after reopening | Keep the downloaded outcomes and ask the app owner to check volume permissions and app logs before continuing |

For a problem you cannot resolve, save the activity name, error text, and relevant configuration without credentials. Use the repository's [issue templates](https://github.com/databricks-solutions/ai-governance/issues/new/choose) to report it.
