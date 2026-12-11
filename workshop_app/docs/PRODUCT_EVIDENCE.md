# Product documentation review

Checked 2026-12-10 against the public Databricks documentation linked below. This review checks workshop claims against documentation. It does not establish that a particular workspace exposes the same features, models, permissions, or API behavior. A customer-workspace rehearsal remains a release requirement.

## Model services and access

Sources:

- [Create a custom model service](https://docs.databricks.com/aws/en/ai-gateway/create-model-services)
- [Govern model services](https://docs.databricks.com/aws/en/ai-gateway/govern-model-services)

The documented creation paths are:

1. Open **Unity Gateway → Models → Add custom model**, or open **Catalog Explorer → your schema → Create → Service → Model service**.
2. Enter the service name and select its catalog and schema.
3. Select an available primary destination.
4. Select **Create**. The resulting service page includes **Use model** examples and, for chat models, a **Playground**.

The creator needs `USE CATALOG`, `USE SCHEMA`, and `CREATE SERVICE` on the destination location, plus `EXECUTE` on each referenced model. Model-provider destinations also require parent access and `EXECUTE` on that provider. Inference logging needs `CREATE TABLE` on its target schema as well as parent access.

A caller needs `USE CATALOG`, `USE SCHEMA`, and `EXECUTE` on the service. The service uses the owner's destination privileges. A caller does not need direct destination access. The owner or an identity with `MANAGE` can modify service configuration and grants. Legacy serving-endpoint privileges such as `CAN_QUERY` do not establish access to a Unity Catalog model service.

The creation page still documents the REST base `/api/2.1/unity-catalog/model-services`. Resource names in request fields can use prefixes such as `models/`, `schemas/`, and `model-services/`; the three-part catalog name alone is not interchangeable with every API resource-name field.

**Workshop implication:** service existence, configuration, and successful invocation are different checks. Read back the intended service and send the permitted request through its governed path. Do not claim that a successful call establishes access for other users or proves every control.

## Rate limits

Source: [Apply rate limits to model and MCP services](https://docs.databricks.com/aws/en/ai-gateway/rate-limits).

Model services support requests per minute (QPM) and tokens per minute (TPM). MCP services support QPM. Settings can cover the service, a default user limit, or custom identities and groups. An exceeded rate limit returns HTTP 429.

The documentation explicitly allows short bursts above a configured limit. Concurrent requests can finish before the limiter records usage. Service instances also enforce limits independently. Over a longer period, average traffic converges to the limit.

**Workshop implication:** a configuration read confirms settings, not an HTTP 429. A controlled enforcement check needs the intended identity and service, allowance for propagation, and an interpretation of bursts. Throughput limits do not guarantee an exact dollar ceiling. Avoid claims of immediate or perfectly strict enforcement.

## Budgets, prices, and actions

Source: [Create and monitor budgets](https://docs.databricks.com/aws/en/admin/account-settings/budgets).

The documented account-console path is **Usage → Budgets → Create budget**. Budgets measure USD at SKU list price, including platform add-ons. Account administrators can create and manage budgets; workspace administrators can manage budgets scoped to their workspaces through Governance Hub. Budget roles can grant other users view or management access.

Current documentation supports **Block usage** for budgets with the **Unity Gateway** resource type. Shared and per-user thresholds can have actions. **Block usage** does not apply to budgets with resource type **All**. Inspect the actual budget's scope, periods, thresholds, and configured actions before describing its behavior.

Unity Gateway budget filters match endpoint and Unity Catalog tags. Caller-supplied request tags do not affect budget matching. Provisioned-throughput inference requests do not count toward Unity Gateway budgets.

**Workshop implication:** the spend query does not inspect budget existence, filters, alert recipients, thresholds, blocking, or alert delivery. Capture those separately from the account console or another suitable interface. Do not describe a spend result as proof that a budget action fired. Keep list-price reporting distinct from negotiated prices or invoice totals.

The installed Unity Gateway skill's budget reference described alerts as non-blocking when this review ran. The fetched public budget page now documents blocking options. Product documentation and an account's actual settings take precedence over an older skill example when describing current behavior.

## Guardrails

Sources:

- [Guardrails for AI services](https://docs.databricks.com/aws/en/data-governance/unity-catalog/service-policies/)
- [Create and manage guardrails](https://docs.databricks.com/aws/en/data-governance/unity-catalog/service-policies/manage-guardrails)
- [Detect sensitive data](https://docs.databricks.com/aws/en/data-governance/unity-catalog/service-policies/detect-sensitive-data)

The pages mark this feature **Beta** and name the workspace preview **Unity Gateway Service Policies**. Current guardrails use Unity Catalog attribute-based access control policies, with service policy type `POLICY_TYPE_SERVICE`.

The documented path for a single model service is:

1. Open **Unity Gateway → Models → your service → Policies → New policy**.
2. Enter a **Name** and select the **Guardrail** policy type.
3. In **Principals and scope**, select the **Applied to** principals and confirm the intended service under **Scope**. Include the app service principal when the app sends the test, or the notebook caller on the notebook route.
4. Confirm **Applies to** targets the correct service type and choose the **Guardrail type** and its settings.
5. Set **Rank** and **Phase** where the selected guardrail type exposes them. Custom function guardrails run in both phases and have no Phase setting.
6. Keep an enforcing mode for a blocking exercise. **Log** records decisions without blocking.
7. Select **Create policy**. Allow a minute or two for a change before testing.

For the workshop's synthetic social-security-number input, the documented guardrail type is **Sensitive Data Detection**. Select the appropriate **Classifiers**, choose **Deny**, and select **Input guardrails** and **Enforce**. The UI action **Deny** corresponds to `BLOCK` in the sensitive-data REST configuration; use the UI label when giving click instructions.

Creating or changing a policy on a single service requires `MANAGE` on it and parent catalog/schema access. Custom function guardrails additionally need access to the function when configuring the policy. An evaluator or connection can introduce its own authoring requirements. Ordinary callers need their usual service access.

The current create API is `POST /api/2.1/unity-catalog/policies`. Legacy attached guardrails are read-only and require migration to the current policy model. Do not assume older attachment instructions or management APIs work for creating policies on a new account.

Service-policy coverage depends on the invocation API. The documentation lists supported chat-style model APIs and MCP `tools/call`; it excludes some model requests and other MCP methods such as `resources/read` and `prompts/get`. Excluded requests skip evaluation. Fail-closed behavior applies to evaluated requests, not skipped ones. Streaming content already released to a client cannot be recalled after a later denial.

**Workshop implication:** select a documented supported request path and confirm a real block. Capture the identity, service, policy scope, enforcement mode, and response. A single synthetic prompt cannot establish general filter effectiveness or protection on every client path. Policy-function evaluation with synthetic events does not establish live policy attachment or enforcement.

## Local Genie Code skills and governed Unity Catalog skills

Sources:

- [Extend Genie Code with agent skills](https://docs.databricks.com/aws/en/genie-code/skills)
- [Skills support in Unity Gateway](https://docs.databricks.com/aws/en/agents/uc-skills/)
- [Govern skills](https://docs.databricks.com/aws/en/ai-gateway/govern-skills)

Genie Code supports personal skills under `/Users/{username}/.assistant/skills/<skill>/SKILL.md` and workspace skills under `/Workspace/.assistant/skills/`. It also supports registering additional skill folders. The current UI path is **Customizations → Skills → New**. A new chat picks up skill edits; a hard refresh can clear stale skill metadata.

These local or workspace-folder instructions do not establish an unbypassable runtime allowlist. A workflow that places a file in a directory demonstrates skill discovery and use, not enforcement of underlying data permissions or organization-wide execution controls.

Unity Gateway Skills form a separate **Beta** feature with `catalog.schema.skill` securables. The documentation names the account preview **Enhanced Unity AI Gateway**. Consumers need parent access and `READ VOLUME` to read or download a skill. Authors need `CREATE VOLUME` and suitable read/write privileges. Ownership or `MANAGE` controls grants. This registry has its own governance and audit model.

**Workshop implication:** name the skill system each task uses. A minimal Genie Code file exercise can prove that a skill loads and handles a defined example. It cannot prove registration, access control, or audit for Unity Catalog skills.

## Release checks that remain open

- Confirm feature enablement, available models, supported regions, UI labels, and API behavior on the selected customer workspace.
- Rehearse model creation and guardrail setup under the actual participant and app identities.
- Validate live policy attachment and response classification against the current policy model.
- Confirm telemetry schemas, ingestion lag, pricing coverage, and evidence links using real workshop requests.
- Check each selected accelerator's evidence against its stated outcome. Label synthetic evaluation, configuration inspection, and behavioral proof separately.

No workspace profile or credentials were used for this documentation review. No customer-account feature availability or successful live execution is implied.
