# AI Governance Workshop: questions and answers

## Where should a new participant start?

Open **Start here** in the app or read [the customer walkthrough](https://github.com/databricks-solutions/ai-governance/blob/main/workshop_app/START_HERE.md). It covers preparation, setup, readiness, the core, results, and recovery. You can run the workshop independently once an administrator supplies the required access.

## How long does it take?

Allow 120 minutes for the core after preparation. This includes an introduction/readiness check, Control (35 minutes), Choice (20), Cost (30), results (15), and a recovery buffer (10). Readiness and introduction share the first 10 minutes.

Start account access and feature preparation about a week ahead. First-time deployment takes separate time. Each optional tactical quickstart targets 15–30 minutes after its own preparation. Longer labs remain optional.

## What will the core demonstrate?

Create one model service, review access, send a guardrail test, call the governed service name with a permitted prompt, and inspect available cost and usage evidence. A model service gives your model a Unity Catalog name with its own controls.

Every activity explains what the result supports. The rate-limit check reads configuration; it does not generate an HTTP 429. The budget query reads spend; it does not inspect budget filters, configured actions, or alert delivery. Record manual evidence separately.

## Does a passing check mark an activity Done?

No. Inspect the evidence, save notes, and select **Done** yourself. **N/A** means outside your scope. **Add to POC** means follow-up work; POC stands for proof of concept. A successful configuration query can still leave the activity outcome unconfirmed.

## Which identity makes the calls?

App checks normally run as the app's service principal, its application identity. Some MCP activities can run on behalf of the signed-in user when authorization supports that path. Notebook checks run as the notebook identity. Do not treat one identity's permissions as proof of another's access.

## Do participants need administrator access?

An administrator needs to arrange some preparation, grants, and account-level budget review. A service owner needs the privileges required to create or configure the workshop service. A participant can then follow the instructions independently. Missing permissions should become named blockers with owners, rather than broad administrative grants just to pass an exercise.

## Why does health pass while an activity fails?

`/api/health` checks required configuration values. It does not test SQL access, model availability, system-table grants, or durable storage. Run **Check readiness** on Start here, then inspect the results from each activity.

## Why are usage or audit reports empty?

The workspace may have no matching records, the query may cover a different identity/tag/time range, access may be missing, or telemetry may not have arrived. Review the error and freshness details. Retry read-only reports later rather than repeatedly generating prompts.

Internal-model spend needs `system.billing` access. External-provider dollar reporting alone does not include internal DBU spend. DBU means Databricks Unit. Read each report's pricing basis before treating a figure as an invoice amount.

## Do budgets block usage? Are rate limits exact ceilings?

Supported Unity Gateway budgets can block usage when configured to do so. Behavior depends on the budget's resource type, filters, thresholds, and action. The workshop spend query does not verify those settings. Rate limits can allow short bursts above their configured value; an HTTP 429 demonstrates throttling for the tested identity and path.

See the [official product evidence](https://github.com/databricks-solutions/ai-governance/blob/main/workshop_app/docs/PRODUCT_EVIDENCE.md) and check your account's actual configuration before making enforcement claims.

## How does progress survive a pause?

The app attempts to write one shared progress record to a Unity Catalog volume. Everyone using that deployment shares the record. If storage fails, progress can remain only in memory, so export before leaving and confirm saved progress after reopening. Prerequisite checklist ticks stay in the browser separately.

The notebook uses its own results in the Python session. Save its exports before restarting compute and follow its restore instructions to resume. Notebook results do not update the app's progress.

## How do optional tasks enter the report?

On **Outcomes**, select zero or more follow-up tasks. The report includes the core, selected quickstarts, and included extensions. Selecting an untouched task adds its quickstart criteria; deselecting it preserves saved results but omits that task from the report. Historical core extension results remain visible.

## Can notes and results prove production readiness?

The exports document the evidence and unfinished work from this workshop. They do not replace a production evaluation, security review, or sign-off. Save evidence notes on the activity card or expand its row on Outcomes, then export the POC document as Markdown/PDF and the outcomes JSON (schema version 3).

## What does cleanup remove?

**Reset workshop progress** clears shared progress and task selections, not services, policies, grants, or tables. Export first. Before removing resources, confirm their ownership and dependencies and keep audit records your organization requires. Follow the walkthrough's cleanup sequence; never delete a shared catalog or warehouse as workshop cleanup.

## Where can a participant report a problem?

Use the repository issue links in the app or [open an issue](https://github.com/databricks-solutions/ai-governance/issues/new/choose). Include the activity, error, and relevant configuration without credentials. Databricks support does not cover the workshop content; maintainers help on a best effort basis.
