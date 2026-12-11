# Prepare for the workshop

Complete preparation before starting the two hour core. You can run the workshop on your own once an administrator has supplied the access you need. One person can hold several roles; the workshop does not require a facilitator.

Start with the [customer walkthrough](../START_HERE.md). The [app checklist](../config/prerequisites.yaml) contains the same preparation items in a form you can tick or export. The checklist ticks stay in the browser; they do not prove that a permission or feature works.

## 1. Arrange access about a week ahead

Ask an account or metastore administrator to confirm:

- Unity AI Gateway and Unity Catalog are available in your workspace and your organization permits the features you plan to use.
- A foundation model service is available for the default exercise. Replace model names in `config/workshop.yaml` when your workspace offers different models.
- You can deploy a Databricks App, use a SQL warehouse, and create a new workshop schema inside an existing catalog.
- The app can read usage and audit data. The administrator grants these permissions to the app identity after deployment.
- Network rules allow the model calls and reporting queries. If you plan to use inference tables, confirm that the selected catalog supports them and that payload logging works.

Choose a dedicated schema name. Choose a unique app name and a dedicated schema. Keep both names unchanged when updating the same deployment; use a separate bundle target such as `rehearsal` for validation. Record the workspace URL, catalog name, schema name, warehouse ID, and workshop group name.

The core does not require an external provider key, coding agent, existing custom agent, or MCP server. Prepare those only for the accelerator you choose. MCP means Model Context Protocol, a way for AI applications to call tools. Confirm the MCP and service-policy features on your account before choosing an MCP task; a provided service may not expose a write tool.

## 2. Install tools and choose a connection

The app route needs Git, Node.js with npm, and the Databricks CLI on the computer that deploys it. Use the [installation links and setup commands](../START_HERE.md#2-get-the-code-and-choose-your-route). Replace every `<placeholder>` with your value, including the brackets.

```bash
databricks auth login --host <workspace-url> --profile <profile>
databricks current-user me --profile <profile>
databricks warehouses list --profile <profile>
```

Check that the second command shows the intended user and the third lists the intended warehouse. A CLI profile stores a workspace connection; use the same explicit profile for every command. Copy the warehouse's ID, not its display name. You can also find it on the warehouse's **Connection details** page.

If you cannot deploy an app, choose the [notebook route](../../reference/README.md) instead. Follow that route's setup and identity instructions throughout an activity.

## 3. Deploy, then grant the app access

Follow [the deployment steps](../START_HERE.md#4-deploy-and-open-the-app). Both deploy and run commands need the same profile, warehouse, catalog, schema, and group values. Deployment creates the app, a schema, and a progress volume; starting it and sending model requests can incur charges.

Get the app's service principal, its own non-human identity:

```bash
databricks apps get <workshop-app> --profile <profile> --output json
```

Give `service_principal_client_id` to the administrator. In the SQL editor, the administrator replaces `<app-sp-client-id>` and `<catalog>` and runs:

```sql
GRANT USE CATALOG ON CATALOG `<catalog>` TO `<app-sp-client-id>`;
GRANT USE CATALOG ON CATALOG system TO `<app-sp-client-id>`;
GRANT USE SCHEMA, SELECT ON SCHEMA system.ai_gateway TO `<app-sp-client-id>`;
GRANT USE SCHEMA, SELECT ON SCHEMA system.access TO `<app-sp-client-id>`;

-- Add this when reporting internal DBU-billed model spend in dollars.
GRANT USE SCHEMA, SELECT ON SCHEMA system.billing TO `<app-sp-client-id>`;
```

The bundle grants the app schema and volume privileges and binds the warehouse. The chosen catalog still needs `USE CATALOG` for the app identity. Confirm the grant after deployment.

| Access | What it supports | What missing access means |
|---|---|---|
| Chosen catalog and workshop schema | Workshop functions, inference data, and stored progress | Fix this before activities that create or read these resources |
| SQL warehouse | Reporting queries | Readiness and reporting checks cannot run |
| `system.ai_gateway` | Usage and external-provider spend | Record reporting as blocked; configuration checks may still run |
| `system.access` | Audit records | Record audit evidence as blocked |
| `system.billing` | Internal DBU-billed model spend in dollars | External-provider dollars do not represent all model spend |

The notebook route runs as the notebook user. Grant that identity the relevant access instead of assuming app grants apply to it. Permission to read a report does not establish permission to invoke a model, and a check using the app identity does not establish a participant's access.

## 4. Check readiness before the core

1. Open the app and visit `<app-url>/api/health`. Expect `{"status":"ok","config_problems":[]}`. This checks required configuration values only.
2. Run the workspace connection and context checks. Confirm the expected workspace, user identity, and warehouse response.
3. Confirm an available model service matches the configured base model. Test one harmless sample prompt through the intended route.
4. Run one reporting query under the identity that the exercise will use. Confirm access and inspect its time range. A new workspace may have no history; an empty table does not prove a failed request or working controls.
5. Confirm the app can save and reload progress. When a team will share the app, have another group member open it.
6. Record remaining blockers with an owner. Retry after fixing them. Continue only with activities that do not depend on the missing feature or access.

If an account budget is in scope, create it before the core and record its scope and threshold. Creation and reporting can take time. The core can review a prepared budget; it does not need to wait for an alert or assume that a budget stops spending. Keep budget alert evidence separate from spend-query results.

The optional routing comparison can use the included sample prompts. Supply a negotiated dollar-per-DBU rate for a customer-specific estimate; label default pricing as illustrative. No customer business data is necessary for the default core.

## 5. Keep a recovery path

Use the [troubleshooting table](../START_HERE.md#if-something-does-not-work) when a check fails. Keep error messages without credentials, the activity name, the identity, and the next action in your notes. Usage, audit, and inference data can arrive after a delay; check freshness before deciding that logging failed.

Export results before stopping. Reopen the same deployment to resume and confirm that progress survived. Before cleanup, review workshop-created resources with their owners and preserve evidence your organization needs. The [walkthrough](../START_HERE.md#7-pause-resume-or-clean-up) explains the cleanup order.
