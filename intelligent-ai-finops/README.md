# Intelligent AI FinOps: a FinOps router pattern built on Unity Gateway

A deployable Databricks App that routes each query to the cheapest model that still
clears a quality bar, built on **Unity Gateway model services**. Unity Gateway governs
every model call (Unity Catalog access, rate limits, fallbacks, budgets, usage
tracking, inference tables). The app adds the FinOps layer on top: complexity routing,
budget tiering that downgrades before anything blocks, a semantic cache, and a cost
view built from billing system tables.

- **An OpenAI-compatible router.** `POST /v1/chat/completions` with `model="finops-auto"`
  classifies each prompt, picks the cheapest sufficient **model service**
  (`system.ai.<model>` or `<catalog>.<schema>.<service>`), and calls it on
  `/ai-gateway/mlflow/v1/chat/completions`. Every call carries the
  `Databricks-Ai-Gateway-Request-Tags` header (`app`, `project`, `tier`, `routing`, ...)
  so spend is attributable to the routing decision that caused it.
- **Unity Gateway enforces the controls.** Rate limits, fallback destinations, and
  inference tables are configured on the model service; access is the UC `EXECUTE`
  grant; budgets are account-level Unity Gateway budgets. The app reads and edits that
  config through the model-service API, and labels its own app-side pre-checks as
  fallbacks.
- **Cost comes from billing.** Hosted-model spend is `system.billing.usage` joined to
  `system.billing.list_prices`; external-model spend is
  `system.ai_gateway.external_model_spend`; usage, chargeback by request tag,
  coding-agent spend (`session_metadata`), and reliability (`routing_information.attempts`)
  come from `system.ai_gateway.usage`. Billing rows carry no request tags or session
  metadata, so **hosted-model chargeback (and coding-agent cost) is a token-share
  approximation**: each model service's daily billed $ is split by each tag's (or agent's)
  share of that service's tokens that day. External-model spend carries its own request tags.

Everything is **config-driven**: nothing workspace-specific is hardcoded in the
backend or `app.yaml`. It also **degrades gracefully**: any piece you have not wired
up yet (warehouse, Lakebase, billing grant, model services) falls back to a safe,
labelled default instead of failing, so the app always runs.

### Architecture

```
 clients (App · agent · job · notebook · OpenAI SDK)
        │  POST /v1/chat/completions  model=finops-auto
        ▼
 ┌──────────────────── FinOps router (this app) ─────────────── app-enforced ──┐
 │ classify complexity → pick cheapest sufficient model service                │
 │ budget tiering (Complex → Medium → Small before block) · semantic cache     │
 │ PII/keyword scan · prompt compression · request tags                        │
 └─────────────────────────────────────────────────────────────────────────────┘
        │  POST /ai-gateway/mlflow/v1/chat/completions
        │  model=system.ai.<model>   Databricks-Ai-Gateway-Request-Tags: {...}
        ▼
 ┌──────────────────── Unity Gateway model service ─────── gateway-enforced ───┐
 │ UC EXECUTE · rate limits · fallback destinations · budgets (alert / block)  │
 │ usage tracking (automatic) · inference table · service policies (Beta)      │
 └─────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
 system.ai_gateway.usage · system.billing.usage × list_prices · external_model_spend
        └──► Cost tab · coding agents · reliability · live budget spend
```

| Control | Enforced by | Notes |
|---|---|---|
| Access | Unity Gateway (UC `EXECUTE` on the model service) | Replaces serving-endpoint `CAN_QUERY` |
| Rate limits | Unity Gateway (`config.rate_limits`) | A gateway 429 is passed through. The app's in-process limiter runs only in demo mode or with `FINOPS_APP_RATE_LIMIT=true`, labelled as a fallback |
| Fallbacks | Unity Gateway (`config.routing.fallback.destinations`) | Visible in `routing_information.attempts`. The app's fallback chain runs only in demo mode or with `FINOPS_APP_FALLBACK=true` |
| Budget hard cap | Unity Gateway budgets (account level) | Alert, and optionally block; enforced approximately. Budgets do not downgrade traffic |
| Budget tiering (downgrade before block) | App | Lowers the tier ceiling as spend approaches the cap |
| Complexity routing, semantic cache, compression, PII/keyword scan | App | |
| Usage tracking, inference tables | Unity Gateway | Usage tracking is automatic for model services |

> **Roadmap status** (see the public [Unity Gateway docs](https://docs.databricks.com/aws/en/ai-gateway/model-services))
> - **Smart Router** is in Beta and covers coding agents only. General-purpose
>   routing is on the Unity Gateway roadmap; until then this app's router fills that gap.
> - **Semantic caching** is not on the Unity Gateway roadmap. It stays an app feature here.
> - **Service policies** (gateway-side guardrails) are in Beta. The app's PII/keyword
>   scan remains as an app-side layer.

### Migrating from serving endpoints / legacy AI Gateway

Earlier versions called `/serving-endpoints/<databricks-*>/invocations` and wrote the
per-endpoint `ai_gateway` block. This version moves to Unity Gateway model services:

- `config/models.yaml` ids are model-service names (`system.ai.gpt-oss-20b`, not
  `databricks-gpt-oss-20b`). Saved router policies with old `databricks-*` ids are
  mapped to `system.ai.*` automatically.
- Retired models were removed (DeepSeek V4 Pro 0813, DeepSeek V4 Flash 0731, GPT-5) and
  replaced with current `system.ai` models. Each entry now carries `lifecycle` and
  `price_source` metadata, and models past their retirement date are not loaded.
- Grant the app service principal `EXECUTE` on the model services (plus `USE CATALOG` /
  `USE SCHEMA`). Serving-endpoint `CAN_QUERY` does not grant Unity Gateway access.
- Legacy settings do not move. Re-create rate limits, fallbacks, and inference tables
  on the model service.
- The app works with **Enforce Unity Gateway** turned on. An opt-in legacy adapter
  (`FINOPS_INFERENCE_PATH=legacy`) remains only for workspaces without `system.ai`
  services; it sends no request tags, gets no model-service governance, and is rejected
  once enforcement is on.

Follow the public [Migrate to Unity Gateway](https://docs.databricks.com/aws/en/ai-gateway/migrate-to-unity-gateway)
guide for the workspace-side steps and timelines.

---

## Two ways it runs

| Mode | Set | What you get | Setup needed |
|---|---|---|---|
| **Live** (default) | `demo_mode=false` | Real Unity Gateway answers/tokens/latency, real judge, billed cost from system tables | Model-service grants + warehouse + system-table grants (see [setup.md](docs/setup.md)) |
| **Demo** | `demo_mode=true` | Synthesised numbers + placeholder answers, rate-card estimates (labelled) | Nothing. Runs on any workspace, offline |

Live mode is the shipped default. Anything not yet configured degrades to demo for
that feature only, so a first live deploy still runs end to end.

---

## Prerequisites

To deploy into a workspace you need:

- **Databricks CLI** >= 0.229.0 (`databricks --version`), authenticated to the target
  workspace: `databricks auth login --host <workspace-url> --profile <name>`. The
  optional durable cache (Autoscaling Lakebase) needs CLI **>= 0.285.0** for the
  `databricks postgres` commands.
- **Node.js** >= 18 and **npm** (to build the frontend into `dist/`). Node is needed
  only at build time; the deployed app is Python-only.
- **Python** >= 3.11 (only for running locally; the deployed app uses the Apps runtime,
  which pip-installs `requirements.txt` for you, no manual install in the workspace).
- Permission to **create a Databricks App** in the target workspace.
- For **live mode**, the Databricks features in [setup.md](docs/setup.md): `EXECUTE` on the
  Unity Gateway model services (chat + `system.ai.gte-large-en` for embeddings), a
  serverless SQL warehouse, and the system-table grants. The app self-checks all of these
  at `/api/setup/readiness`.

---

## Config-driven design (nothing hardcoded)

Every workspace-specific value is a **bundle variable** in `databricks.yml`, resolved
per **target**. The backend reads only environment variables; the bundle sets them via
the app `config.env` block, which overrides `app.yaml` at deploy time. So the committed
files stay generic and each target injects its own values.

| Variable | Env var | Default | Purpose |
|---|---|---|---|
| `demo_mode` | `FINOPS_DEMO_MODE` | `false` | Offline synthesised vs real model services |
| `judge_enabled` | `FINOPS_JUDGE_ENABLED` | `true` | LLM-as-judge column in Compare |
| `dbu_to_usd` | `FINOPS_DBU_TO_USD` | `0.07` | $/DBU for per-request **estimates** and the labelled demo fallback only; billed cost uses `system.billing.list_prices` |
| `data_source` | `FINOPS_DATA_SOURCE` | `system_tables` | Cost tab: real system tables vs demo |
| `embed_endpoint` | `FINOPS_EMBED_ENDPOINT` | `databricks-gte-large-en` | Semantic-cache embeddings. Legacy names map to `system.ai.*`; `FINOPS_EMBED_SERVICE` sets a model service directly |
| `warehouse_id` | `FINOPS_WAREHOUSE_ID` | *(blank)* | Serverless SQL warehouse the app SP uses |
| `lakebase_endpoint` / `lakebase_host` / `lakebase_db` | `LAKEBASE_*` | *(blank)* / `databricks_postgres` | Optional durable cache + semantic cache (Autoscaling Lakebase + pgvector) |
| `tools_catalog` / `tools_schema` | `FINOPS_TOOLS_*` | *(blank)* | Optional real agent-tool functions |
| *(env only)* | `FINOPS_MODEL_SERVICE_SCHEMAS` | *(blank)* | Extra `catalog.schema` list to discover custom model services in (always includes `system.ai`) |
| *(env only)* | `FINOPS_PROJECT_TAG` / `FINOPS_ENVIRONMENT_TAG` | `finops-router` / *(blank)* | Request-tag values sent on every call |
| *(env only)* | `FINOPS_CHARGEBACK_TAG` | `project` | Request-tag key the Cost tab charges back by |
| *(env only)* | `FINOPS_ACCOUNT_ID` / `FINOPS_BUDGET_ID` | *(blank)* | Optional: read live budget spend from the Budget Spend Status API |
| *(env only)* | `FINOPS_APP_RATE_LIMIT` / `FINOPS_APP_FALLBACK` | `false` | Opt into the app-side rate limiter / fallback chain in live mode |
| *(env only)* | `FINOPS_INFERENCE_PATH` | `unity_gateway` | `legacy` = opt-in serving-endpoint adapter (not for Enforce Unity Gateway workspaces) |

Blank workspace variables are safe: the cost tab falls back to demo, the semantic
cache falls back to in-process, the tools demo falls back to a sample set.

Two targets ship in `databricks.yml`:
- **`dev`** (default, the maintainer target) ships with blank values. The maintainer's
  real sandbox values + `dev` app-resource attachments live in a **gitignored**
  `databricks.dev.local.yml` (merged via `include`; see `databricks.dev.local.yml.example`),
  so nothing workspace-specific is committed. Without that file, `dev` degrades safely.
- **`prod`** is the customer target: **fill in its `variables` block** in `databricks.yml`
  (`warehouse_id`, `lakebase_endpoint`/`lakebase_host`/`lakebase_db`, `dbu_to_usd`,
  optional `tools_*`) or pass `--var`, then `bundle deploy -t prod`.

Also editable, no code changes:
- `config/models.yaml`: the model-service registry in three tiers (`frontier`,
  `large-oss`, `small-oss`), each with its FMAPI DBU rate card (used for routing
  estimates), `price_source`, and `lifecycle` (status + public retirement date).
  Candidates are intersected with the model services the app can discover, and
  `/api/models/discover` shows which are available, missing, or unpriced.
- `config/policy.yaml`: routing thresholds, budget ceilings, fallback, rate limits.

---

## Quickstart

### Run locally
```bash
git clone <this repo> ai-governance && cd ai-governance/intelligent-ai-finops
cp .env.example .env             # set DATABRICKS_CONFIG_PROFILE for live mode

# frontend
npm ci
npm run build                    # produces ./dist

# backend (serves ./dist + /api)
uv venv --python 3.12 .venv && . .venv/bin/activate
uv pip install -r requirements.txt
uvicorn backend.main:app --port 8000 --env-file .env
# open http://localhost:8000
```
For hot-reload frontend dev: `npm run dev` (Vite on :5173, proxies `/api` and `/v1` to :8000).

### Optional deployment helper
```bash
./deploy.sh --profile <your-profile>                       # build + deploy + run + print URL
./deploy.sh --profile <your-profile> --var demo_mode=true  # zero-setup offline demo
```
`deploy.sh` runs the three steps below in order and prints the app URL. Everything
workspace-specific is a bundle variable with a safe default, so the first deploy always
comes up (features degrade gracefully until you grant them). See `./deploy.sh --help`.

Full **live** setup in one shot - deploy, grant the app's service principal, check
readiness, and smoke-test a real routed call:
```bash
./deploy.sh --profile <your-profile> \
  --warehouse-id <serverless-warehouse-id> \
  --grant-embedding --check --smoke
```
This sets `warehouse_id`, grants the app SP `CAN_USE` on that warehouse and `CAN_QUERY`
on the embedding endpoint (best-effort), runs `/api/setup/readiness`, and posts a
`finops-auto` test call. The one step it can't script is the first-login OAuth consent
(`model-serving` + `sql`) - it prints the app URL so you approve it in the browser.

### Deploy to your workspace (Asset Bundle)
```bash
# 1. put your workspace values in the `prod` target of databricks.yml
#    (warehouse_id, dbu_to_usd, and optionally lakebase_endpoint/host/db / tools_*)
# 2. deploy + run
databricks bundle deploy -t prod --profile <your-profile>
databricks bundle run  intelligent_ai_finops_v2 -t prod --profile <your-profile>
```
The bundle build step runs `build.sh` and requires bash (WSL or Git Bash on Windows).

`bundle deploy` runs `npm ci && npm run build`, fails if `dist/index.html` is missing,
and uploads `dist/` (index.html and
assets together) plus the backend, and `bundle run` starts the app and installs the
Python dependencies from `requirements.txt`. The target workspace comes from `--profile`.
Then apply the grants in [setup.md](docs/setup.md) and open `/api/setup/readiness` to
confirm every check is green.

Development uses `-t dev` and a per-user app name. Override `app_name` with
`--var app_name=finops-your-name` if the default exceeds 30 characters or collides.
Service-principal dev deploys should also pass `--var app_name=finops-your-sp`, since
the generated default can exceed the 30-character limit. Use lowercase letters, digits,
and hyphens. Production keeps `intelligent-ai-finops-v2`.

### Deploy manually (without a bundle)
```bash
npm run build
databricks apps create intelligent-ai-finops-v2 --profile <profile>
databricks sync . /Workspace/Users/<you>/intelligent-ai-finops-v2 \
  --exclude node_modules --exclude src --exclude .venv --exclude package.json \
  --exclude package-lock.json --exclude "*.config.ts" --exclude tsconfig.json --profile <profile>
databricks workspace import-dir dist /Workspace/Users/<you>/intelligent-ai-finops-v2/dist --overwrite --profile <profile>
databricks apps deploy intelligent-ai-finops-v2 \
  --source-code-path /Workspace/Users/<you>/intelligent-ai-finops-v2 --profile <profile>
```
In the manual path, `app.yaml` supplies the env, so set your values there (the bundle
`config.env` only applies to bundle deploys).

---

## The tabs

1. **Compare models**: one prompt, up to three lanes, live streaming plus an LLM judge;
   the cheapest answer within a judge point of the best wins. Includes an example-question
   library across Simple / Medium / Complex.
2. **Smart routing**: the live `POST /v1/chat/completions` proxy (point any OpenAI client at
   it with model `finops-auto`). Pick the model services you would route across and the
   governance to apply (each tick says whether Unity Gateway or the app enforces it); it routes to the
   cheapest model that clears the complexity bar, and as the budget fills that bar tightens.
   Every response carries a routing receipt (served-by, cost, savings, complexity, guardrail /
   cache / fallback badges) plus the semantic-cache stats. A User / Admin persona toggle locks
   the model set for end users.
3. **Cost & savings**: billed spend (`system.billing` + `external_model_spend`), spend by
   model and tier, the routed vs frontier counterfactual (what routing avoided on real
   traffic), coding-agent spend by agent and developer (`session_metadata`), gateway
   reliability (`routing_information.attempts`), chargeback by request tag, and a projection.
4. **Why Databricks**: build-vs-inherit, with the real config and SQL artifacts.
5. **How it works**: the request flow end to end: the FinOps router picks the model, Unity
   Gateway governs the call, and each control is labelled with who enforces it.

---

## Repo structure

```
├── app.yaml                 Apps entrypoint + generic env defaults (manual deploy)
├── databricks.yml           Asset Bundle: variables + config.env + dev/prod targets
├── requirements.txt         backend deps (pinned, permissive licenses)
├── .env.example             local-dev env
├── config/                  models.yaml (registry + DBU rate card) · policy.yaml
├── backend/                 FastAPI, serves ./dist + /api
│   ├── main.py              routes (/api/*, /v1/chat/completions)
│   ├── appconfig.py         config loader + env flags
│   ├── proxy.py             the router: classify → route → govern → serve
│   ├── gateway.py           routing policy, complexity, budget ceiling
│   ├── models.py            model-service registry (lifecycle, rate card) + invocation
│   ├── unitygateway.py      Unity Gateway client: /ai-gateway/mlflow/v1, request tags, model-service API, grants
│   ├── governance.py        model-service config read + PATCH, EXECUTE grants
│   ├── budgets.py           Budget Spend Status API (optional) for budget tiering
│   ├── datasource.py        cost SQL: billing × list_prices, external_model_spend, chargeback
│   ├── costcache.py         cost overview cache (memory → Lakebase → compute)
│   ├── semcache.py          semantic cache (embeddings + cosine; L1 in-process, L2 pgvector on Lakebase)
│   ├── lakebase.py          Autoscaling Lakebase pool (SP OAuth) + durable-store helpers
│   ├── guardrails.py        app-layer PII / keyword guardrails
│   ├── codingagents.py      coding-agent spend from session_metadata
│   ├── reliability.py       gateway fallback / error telemetry
│   ├── setup.py             /api/setup/readiness + model-service discovery
│   ├── compare.py           Compare streaming lanes
│   └── judge.py             LLM-as-judge (+ best-effort MLflow)
├── src/                     Vite + React + TS frontend
└── dist/                    built frontend (generated by npm run build)
```

---

## Notes / scope

- **Config-driven and portable.** The only "which workspace" input is the CLI profile.
  All values are bundle variables (or `app.yaml` env for the manual path).
- **Degrades gracefully.** Missing warehouse, Lakebase, model-service grant, or embedding
  never hard fails; the affected feature falls back and `/api/setup/readiness` shows what to fix.
- **Pricing sources are labelled.** Billed cost is list price from `system.billing.list_prices`
  (not negotiated discounts) plus estimated external spend. Per-request receipts and routing
  use the published DBU rate card; if billing isn't readable the Cost tab says it is showing
  a rate-card estimate. Services without a published rate are flagged, never priced.
  Request-tag chargeback for hosted models is a token-share approximation across each
  service/day (see above); spend that can't be matched to usage is shown as unattributed.
  Overview totals and budget spend use unlimited aggregates; only display lists are capped.
- **Out of scope by design:** end-user auth beyond the Databricks Apps identity.

## Application security and cost semantics

Production configuration writes require the forwarded identity in FINOPS_ADMINS
(comma-separated email allow-list). Databricks Apps must supply trusted identity
headers and prevent clients from reaching the process directly. Missing identities
or an empty allow-list deny writes. Demo mode explicitly allows all configuration
writes; the UI persona switch only demonstrates presentation and grants no authority.

Saved router controls are mandatory: request overrides may only tighten them (enable
guardrails, lower a budget, narrow models or disable fallback). Live inference uses
/v1/chat/completions; /api/gateway/run only supports demo mode. App-layer input scanning covers every message/text
part, and output scanning defaults on with guardrails (outputEnabled: false opts out).
These controls complement Unity Gateway service policies.

Semantic reuse partitions by requester, policy hash/version and generation settings.
Multi-turn, multipart and custom-generation requests skip cache reuse. Receipts include
embedding estimates (FINOPS_EMBED_USD_PER_1M, default $0.10/million estimated input
tokens), classifier cost, billed input tokens across continuation rounds, logical
initial input size, and the upstream finish reason. Costs represent estimates; unknown
rate-card models carry null cost and an unpriced flag rather than a guessed rate.

Router budgets prefer Unity Gateway Budget Spend Status (FINOPS_ACCOUNT_ID and
FINOPS_BUDGET_ID), then fall back to cached UTC calendar month-to-date billed spend.
The receipt identifies the source and its period. budget.unavailableAction
defaults to fail-closed (503 when spend data cannot load); fail-open explicitly
allows routing and reports unavailable spend in the receipt. Persist budget configuration
through /api/gateway/policy. The consumed-percent UI is a simulation; production
ignores that slider. App-side fallback stays within the budget tier and primary price
ceiling; Unity Gateway retains ownership of service-level fallback policy.

Prompt compression defaults off (compression.enabled opts in); structured or quoted
spans retain their exact bytes and multipart messages retain non-text parts. Compare uses
POST for prompts; its legacy GET endpoint remains deprecated for compatibility.

FINOPS_ADMIN_GROUP does not grant access in this implementation: group resolution
requires a trusted identity provider. Expand the approved group membership into
FINOPS_ADMINS. Never use client-supplied group headers. See the commented deployment
entries in app.yaml. Budget readiness/startup warnings identify fail-closed policies
without a configured spend source; live sources still require working permissions.

## Related sections

- [Coding agents](../accelerators/coding-agents/) — agent usage tracking and rate limits.
- [External providers](../accelerators/external-providers/) — traffic routing and fallbacks.
- [Policies and guardrails](../accelerators/policies-and-guardrails/) — governance controls.
- [AI Governance Workshop](../workshop_app/) — guided Choice, Cost, and Control lessons.
