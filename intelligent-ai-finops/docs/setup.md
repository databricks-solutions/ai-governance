# Setup: deploy the FinOps router on Unity Gateway in your workspace

This is the checklist to run the app in **live mode** against your own workspace.
The app degrades gracefully, so you can deploy first and light up each feature as you
grant it. After deploying, open **`/api/setup/readiness`** in the app: it reports every
item below as green or red with the exact fix.

---

## 1. Features to enable in your Databricks instance

| # | Feature / service | Required for | Notes |
|---|---|---|---|
| 1 | **Databricks Apps** | Everything | The app runs as an Apps container. |
| 2 | **Unity Gateway model services** (`system.ai.*`, plus any you create) | Live Compare, Smart routing, the OpenAI-compatible proxy (`/v1/chat/completions`) | Databricks-hosted models already exist as model services in `system.ai`. The app SP needs `USE CATALOG`, `USE SCHEMA` and `EXECUTE`. A model must be available in your **region**; the app only routes to services it can discover. |
| 3 | **Embedding model service** (`system.ai.gte-large-en`) | Semantic cache | SP needs `EXECUTE`. Override with `FINOPS_EMBED_SERVICE` (or the legacy `embed_endpoint` var, mapped to `system.ai.*`). |
| 4 | **Serverless SQL warehouse** | Cost & savings, coding-agents, reliability, tools tabs | Any small serverless warehouse; SP needs `CAN USE`. Set `warehouse_id`. |
| 5 | **Unity Catalog system tables** | Real usage and billed cost | Grant SP `SELECT` on `system.ai_gateway` (usage, external_model_spend) and `system.billing` (usage, list_prices). Metastore-admin action. |
| 6 | **Usage tracking** | Cost / coding-agent / reliability data | **Automatic** for Unity Gateway model services: every call lands in `system.ai_gateway.usage` with no per-service toggle. Rows arrive with some delay. |
| 7 | **On-behalf-of-user scopes + admin consent** | Governance writes (model-service rate limits, fallback destinations, `EXECUTE` grants) | Writes run as the signed-in admin, who needs `MANAGE` on the model service. Scopes are declared in `databricks.yml`; the admin consents once in-browser at first login. If a write fails with a scope error, add the scope your workspace requires for Unity Catalog model-service writes. |
| 8 | **Unity Gateway budget** (account level) | Hard spend cap | Optional but recommended. See section 4. |
| 9 | **Autoscaling Lakebase (Postgres + pgvector)** | Optional durable cache + semantic cache | Blank config falls back to in-process cache. Persists the cost cache + semantic cache across restarts/replicas. Set `lakebase_endpoint` / `lakebase_host` / `lakebase_db` (see section below). |
| 10 | **UC catalog + schema of agent-tool functions** | Optional tools-compression demo | Blank falls back to a sample set. Set `tools_catalog` / `tools_schema`. |

Items 1 to 7 cover the full live story. 8 to 10 are optional.

**Enforce Unity Gateway.** The app works with the workspace setting **Enforce Unity
Gateway** turned on (the default in new workspaces): all inference goes to
`/ai-gateway/mlflow/v1` with model-service names. Only the opt-in legacy adapter
(`FINOPS_INFERENCE_PATH=legacy`) uses `databricks-*` serving endpoints, and enforcement
rejects it. See the public
[Migrate to Unity Gateway](https://docs.databricks.com/aws/en/ai-gateway/migrate-to-unity-gateway) guide.

---

## 2. Find the app service principal

After the first deploy:

```bash
databricks apps get intelligent-ai-finops-v2 --profile <profile> \
  | python3 -c "import sys,json;print(json.load(sys.stdin).get('service_principal_client_id'))"
```

Use that client id as `<APP_SP>` below.

---

## 3. Grants

> **Recommended: attach the warehouse as an app resource.** The bundle can attach the
> warehouse as a native app resource, which auto-grants the app SP `CAN_USE` at deploy
> time (uncomment the `resources:` block in the `prod` target of `databricks.yml`; attach
> only resources that already exist). Model-service `EXECUTE` grants and system-table
> grants run as SQL / CLI below. A serving-endpoint `CAN_QUERY` attachment does not grant
> Unity Gateway access.



### System tables (metastore admin)
```sql
GRANT USE SCHEMA ON SCHEMA system.ai_gateway TO `<APP_SP>`;
GRANT SELECT     ON SCHEMA system.ai_gateway TO `<APP_SP>`;   -- usage, external_model_spend
GRANT USE SCHEMA ON SCHEMA system.billing    TO `<APP_SP>`;
GRANT SELECT     ON SCHEMA system.billing    TO `<APP_SP>`;   -- usage, list_prices (billed $)
```
Without the `system.billing` grant the Cost tab still works, but it labels its numbers as
a rate-card estimate (`costSource`) instead of billed list price. `system.serving` is no
longer read.

### Warehouse (workspace admin or warehouse owner)
Grant the app SP **CAN USE** on the warehouse referenced by `warehouse_id`
(SQL Warehouses, select the warehouse, Permissions, add the SP as "Can use").

### Model services (service owner, or a principal with MANAGE)
Grant the app SP `EXECUTE` on each model service it routes to and on the embedding
service, plus `USE CATALOG` / `USE SCHEMA` on their parents. Serving-endpoint
`CAN_QUERY` does **not** grant Unity Gateway access.

```bash
# parents (skip if the SP already has them)
databricks grants update catalog system \
  --json '{"changes":[{"principal":"<APP_SP>","add":["USE_CATALOG"]}]}' --profile <profile>
databricks grants update schema system.ai \
  --json '{"changes":[{"principal":"<APP_SP>","add":["USE_SCHEMA"]}]}' --profile <profile>

# EXECUTE on each model service you route to, and on the embedding service
for svc in system.ai.gpt-oss-20b system.ai.glm-5-3 system.ai.claude-opus-5 system.ai.gte-large-en; do
  databricks grants update model_service "$svc" \
    --json '{"changes":[{"principal":"<APP_SP>","add":["EXECUTE"]}]}' --profile <profile>
done

# check
databricks grants get-effective model_service system.ai.gpt-oss-20b --principal "<APP_SP>" --profile <profile>
```

You can also grant from the app's admin view (`POST /api/governance/grant`, runs as you). Grant to an
account-level group if several apps share access. Privilege changes can take a few
minutes to apply.

**Optional: a custom model service for fallbacks and your own limits.** `system.ai.*`
services have a single destination. To have Unity Gateway fail over (for example a
frontier primary with an open-model fallback), create a model service in your own
catalog/schema with `config.routing.fallback.destinations`, add `config.rate_limits` and an
inference table, tag it (service tags drive budgets and billing attribution), grant the SP
`EXECUTE`, and add it to `config/models.yaml` with its rate. Set
`FINOPS_MODEL_SERVICE_SCHEMAS=<catalog>.<schema>` so the app discovers it. See
[Model services](https://docs.databricks.com/aws/en/ai-gateway/model-services) and
[traffic splitting and fallbacks](https://docs.databricks.com/aws/en/ai-gateway/configure-traffic-splitting).

Rate limits and fallbacks configured there are the source of truth. The app's own
in-process rate limiter and fallback chain only run in demo mode, or in live mode when you
set `FINOPS_APP_RATE_LIMIT=true` / `FINOPS_APP_FALLBACK=true`, and every receipt says which
layer enforced the control.

### Lakebase durable cache + semantic cache (optional, Autoscaling tier)

This persists the cost-overview cache **and** the semantic cache (pgvector) so hits
survive page reloads, app restarts, and replicas, and the saved-$ is real/cumulative.
Blank config falls back to the in-process cache automatically. Uses the **Autoscaling**
Lakebase tier (`databricks postgres`), not the legacy provisioned tier.

**1. Create an autoscaling project (owns a `production` branch + `primary` endpoint):**
```bash
databricks postgres create-project intelligent-ai-finops \
  --json '{"spec": {"display_name": "Intelligent AI FinOps"}}' -p <profile>
# host: databricks postgres list-endpoints projects/intelligent-ai-finops/branches/production -p <profile> -o json | jq -r '.[0].status.hosts.host'
```

**2. Federate the app service principal as a Postgres role** (this is what lets the
SP's OAuth token authenticate; a plain `CREATE ROLE` does NOT work on autoscaling):
```bash
databricks postgres create-role projects/intelligent-ai-finops/branches/production \
  --role-id finops-app-sp \
  --json '{"spec": {"identity_type": "SERVICE_PRINCIPAL", "postgres_role": "<APP_SP>", "auth_method": "LAKEBASE_OAUTH_V1"}}' -p <profile>
```

**3. Enable pgvector + create the schema/tables, then grant the SP** (connect to the
`databricks_postgres` DB as the instance owner; the semcache embedding dim matches
`system.ai.gte-large-en` = 1024):
```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS finops;
CREATE TABLE IF NOT EXISTS finops.cache    (key text PRIMARY KEY, payload jsonb NOT NULL, updated_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS finops.semcache (id bigserial PRIMARY KEY, prompt text NOT NULL, salient text NOT NULL,
                                            embedding vector(1024) NOT NULL, response jsonb NOT NULL, meta jsonb NOT NULL, ts timestamptz NOT NULL DEFAULT now());
CREATE INDEX  IF NOT EXISTS semcache_emb_hnsw ON finops.semcache USING hnsw (embedding vector_cosine_ops);
GRANT USAGE ON SCHEMA finops TO "<APP_SP>";
GRANT SELECT, INSERT, UPDATE, DELETE ON finops.cache, finops.semcache TO "<APP_SP>";
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA finops TO "<APP_SP>";
```

**4. Point the app at it** by setting the bundle vars (`dev`/`prod` target):
`lakebase_endpoint` = `projects/intelligent-ai-finops/branches/production/endpoints/primary`,
`lakebase_host` = the endpoint host from step 1, `lakebase_db` = `databricks_postgres`.
Autoscaling federates the SP via the role in step 2, so **no `database` app-resource
attachment is needed** (that is the provisioned-tier mechanism). Verify with
`/api/gateway/cache/stats` → `"backend":"lakebase-pgvector"` means the SP connected.

---

## 4. Budgets: Unity Gateway hard cap + app tiering

Two layers, on purpose:

- **Unity Gateway budget (hard cap).** An account admin creates a budget with resource
  type **Unity Gateway**, scoped to your workspace and filtered by a **service tag** on the
  model services this app routes to (for example `app=finops-router`). Request tags do not
  affect which spend a budget counts. Configure an alert and, if you want a cap, a blocking
  threshold. Blocking is enforced approximately and is not an exact cap on billed amounts.
  Budgets alert and block; they do **not** downgrade traffic. See
  [Budgets](https://docs.databricks.com/aws/en/ai-gateway/budgets).
- **App budget tiering (app-enforced).** In the router policy, set `budget.capUsd` and the
  downgrade / open-only thresholds. As spend approaches the cap the router lowers the
  model-tier ceiling (Complex → Medium → Small) before anything blocks. Set the app's cap at
  or below the Unity Gateway budget so the app downgrades first and the gateway blocks last.

**Where the app reads spend.** If `FINOPS_ACCOUNT_ID` and `FINOPS_BUDGET_ID` are set and the
app identity can call the account API, it reads the
[Budget Spend Status API](https://docs.databricks.com/api/budgets/v1/budget-spend-status)
(`GET /api/2.1/accounts/{account_id}/budget-spend-statuses/{budget_id}`), which only returns
data for budgets with a blocking threshold. Otherwise it uses the last 30 days of billed spend
from the system tables. The receipt's `budget.spendSource` says which one it used.

---

## 5. Point the registry at your model services

`config/models.yaml` is a curated registry keyed on model-service names, with the FMAPI DBU
rate card (routing estimates), `price_source`, and `lifecycle` per model. Retired models, and
models past their `lifecycle.retires` date, are not loaded. At runtime the candidate set is
intersected with the model services the app can see (`system.ai` plus
`FINOPS_MODEL_SERVICE_SCHEMAS`). To check, call:

```
GET /api/models/discover
```

It returns `present` (registry services visible here, routable), `missing` (in the registry
but not visible to the app identity), and `extra` (visible services not in the registry,
unpriced, flagged and never priced). Grant `EXECUTE` for anything `missing` you want, and add
any `extra` service with its published DBU rate.

---

## 6. Verify

Open the deployed app and hit:

```
GET /api/setup/readiness
```

Every non-optional check should be green:
warehouse configured, system tables readable, model services discovered, embedding reachable.
Billed cost (`system.billing`) and Lakebase are optional. If anything is red, the response
carries the exact fix.

If system-table grants are missing, `/api/cost/overview` returns `{"source":"demo", ...}`
and the Cost tab shows synthesised data. The app never hard-fails.
