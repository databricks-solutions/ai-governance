# AI Governance Workshop app

[**Start here: customer walkthrough**](START_HERE.md)

The customer walkthrough covers preparation, setup, readiness, Control → Choice → Cost, results, resume, and cleanup. Use it to run the workshop independently. The core takes 120 minutes after preparation, including introduction and closeout. Optional tactical quickstarts take separate time.

This app uses React and FastAPI. The notebook route reuses its instructions and checks without deploying the app. Read the [notebook walkthrough](../reference/README.md) to choose that route.

## Deployment

Install the Databricks CLI and Node.js/npm. Authenticate with a named profile for your intended workspace. Replace every `<placeholder>`, including angle brackets, in these examples. Run from `workshop_app/`:

```bash
databricks auth login --host <workspace-url> --profile <profile>
databricks current-user me --profile <profile>
databricks warehouses list --profile <profile>

databricks bundle deploy -t dev --profile <profile> \
  --var="warehouse_id=<warehouse-id>" --var="catalog=<catalog>" \
  --var="schema=<workshop-schema>" --var="workshop_group=<workshop-group>" \
  --var="app_name=<workshop-app>"

databricks bundle run ai_governance_workshop_app -t dev --profile <profile> \
  --var="warehouse_id=<warehouse-id>" --var="catalog=<catalog>" \
  --var="schema=<workshop-schema>" --var="workshop_group=<workshop-group>" \
  --var="app_name=<workshop-app>"
```

Use the same variables on deploy and run. Choose a dedicated schema. The catalog must already exist. Choose a unique app name using lowercase letters, digits, and hyphens, at most 30 characters. Keep it unchanged when updating the same deployment. For an existing deployment, explicitly pass its current name to avoid renaming it. Use the separate `rehearsal` target for disposable validation.

The bundle builds the frontend, creates the schema and progress volume, creates the app, grants its schema privileges, and grants the workshop group CAN_USE on the app. The separate run command starts app compute. Review [databricks.yml](databricks.yml) before deployment, particularly the schema privileges and app access group.

| Variable | Purpose |
|---|---|
| `app_name` | Unique app name; development defaults to a name derived from your user identity. Pass a short explicit name when needed |
| `warehouse_id` | Required warehouse ID; copy from the warehouse's Connection details or CLI list |
| `catalog` | Required existing Unity Catalog catalog; no default |
| `schema` | Dedicated workshop schema; default `workshop` |
| `workshop_group` | Existing group allowed to open the app; default `users` |
| `progress_volume` | Progress volume name; default `workshop_state` |

Review model names, guardrail examples, project tags, and optional routing settings in [config/workshop.yaml](config/workshop.yaml). Deployed catalog/schema/warehouse values come from bundle environment variables. Edit `workshop.yaml` for deployment; `workshop.local.yaml` is a local development override.

## The one manual step: two system grants (account admin)

After deployment, get the app's service principal (application identity):

```bash
databricks apps get <workshop-app> --profile <profile> --output json
```

An account or metastore administrator should review the required access and substitute `service_principal_client_id` for `<app-sp-client-id>` below. The app also needs parent-catalog access, model-service access, and access to the SQL warehouse. Schema grants do not imply USE CATALOG on the parent catalog.

```sql
GRANT USE CATALOG ON CATALOG `<catalog>` TO `<app-sp-client-id>`;
GRANT USE CATALOG ON CATALOG system TO `<app-sp-client-id>`;
GRANT USE SCHEMA, SELECT ON SCHEMA system.ai_gateway TO `<app-sp-client-id>`;
GRANT USE SCHEMA, SELECT ON SCHEMA system.access TO `<app-sp-client-id>`;

-- Also needed for INTERNAL DBU-billed model spend in dollars:
GRANT USE SCHEMA, SELECT ON SCHEMA system.billing TO `<app-sp-client-id>`;
```

Replace `<catalog>` with your catalog name. The first two telemetry schemas support usage/external spend and audit reporting. Without `system.billing`, external-provider dollar reporting does not include internal DBU spend. Missing reporting grants leave those activities unresolved; they do not prevent all model/API activities.

The service owner should grant the app identity USE CATALOG, USE SCHEMA, and EXECUTE on the workshop model service and its parents as appropriate. The person creating the service needs CREATE SERVICE in the schema and EXECUTE on its destination. Logging setup may require CREATE TABLE for the responsible identity. See the [preparation checklist](docs/PREREQUISITES.md).

## Check readiness

Open the app URL, then `<app-url>/api/health`. A configuration-ready response is:

```json
{"status":"ok","config_problems":[]}
```

This checks required configuration values, not actual grants, model availability, SQL access, or durable storage. On **Start here**, run **Check readiness** to test the SQL connection and workspace context before Control. Record any model or telemetry failures separately.

## Progress and exports

The app shares one progress record across the deployment. It attempts to save updates in `/Volumes/<catalog>/<schema>/<progress_volume>/progress.json`. If a write fails, the app can keep progress only in memory. Export before leaving and confirm progress after reopening.

A successful automated check does not mark an outcome Done. Review the evidence, then select Done, N/A, or Add to POC. POC means proof of concept. On Outcomes, select zero or more tactical tasks to include in the checklist and exports. Optional extensions enter the report when selected or when they already have progress; saved historical results remain available.

Download the POC document as PDF or Markdown and the outcomes JSON from Outcomes. Markdown/PDF share the same document builder. Untouched extensions and unselected accelerator topics do not become default follow-up tasks. Reset clears shared progress and task selection; it does not remove services, grants, or policies.

## Local development

Run from `workshop_app/`, passing a profile you chose explicitly:

```bash
DATABRICKS_PROFILE=<profile> DATABRICKS_WAREHOUSE_ID=<warehouse-id> \
  WORKSHOP_CATALOG=<catalog> WORKSHOP_SCHEMA=<workshop-schema> \
  uv run uvicorn app:app --reload --port 8000
```

In another terminal, run from `workshop_app/frontend/`:

```bash
npm ci
npm run dev
```

The app serves built files from `frontend/dist`; `dist` is gitignored. The bundle's build step generates it. For a local build, run `npm run build` in `frontend/`. Do not commit generated `dist` files.

## Content and implementation

- `START_HERE.md`: customer guide; the app embeds the same local file.
- `config/steps.yaml`: shared activity instructions, durations, and preparation/core/extension stages.
- `config/accelerators.yaml`: quickstart scope, prerequisites, entry links, and optional extension steps.
- `server/tests_registry.py`: SQL/API checks; run them against the selected identity and interpret each result within its stated scope.
- `server/scope.py`: shared report scope, including explicit accelerator selections and saved activity history.
- `server/poc.py`: POC document builder for both export formats.
- `reference/core_walkthrough.py`: notebook using the same configuration and check functions.

Keep activity IDs stable when changing content so existing progress remains readable. Add a matching registry function for a new executable action. Optional routing uses configured models and prices; measured tokens and illustrative cost estimates require different claims. Use the [release checklist](docs/RELEASE_CHECKLIST.md) before customer delivery.
