# Workshop refresh: validation record, 2026-12-10

This record distinguishes source checks and an automated workspace rehearsal from independent participant trials. The latter remain release requirements.

## Rehearsal resources

The user selected the `uaigw-stable` CLI profile and approved these separate resources:

- Catalog/schema: `uaigw_fe.workshop_refresh_20261210`
- App: `aigov-workshop-review-1210`
- Model service: `uaigw_fe.workshop_refresh_20261210.governed`
- Destination: `models/system.ai.databricks-claude-sonnet-4-5`
- App URL: https://aigov-workshop-review-1210-7474646434331552.aws.databricksapps.com
- Bundle target: `rehearsal`, with state separate from `dev` and `prod`

The running `ai-governance-workshop` app uses a different resource. This rehearsal created its own app, schema, progress volume, model service, inference table configuration, and service-specific PII policy. Existing system/catalog grants supplied the reporting access; the rehearsal did not change shared grants or policies.

## Local checks

- Eighteen focused Python regression checks pass, including failed storage/retry and notebook restore coverage: selected/unselected task scope, multiple-task Markdown/PDF exports, historical extension preservation, notes preserving results, manual completion confirmation, inherited-grant inspection, secret-pattern redaction, request classification, and the 120-minute schedule.
- TypeScript type checking passes with `npm run typecheck`.
- The production frontend build passes and packages all six canonical quickstart guides for the app.
- Strict Databricks bundle validation passes. The resolved app name uses only lowercase letters, digits, and hyphens and stays below 30 characters.
- Python syntax, YAML parsing, local walkthrough links, and diff whitespace checks pass.
- The core notebook contains all 12 scheduled IDs with readiness first. All five accelerator reference notebooks call the shared backend checks, preserving their 33 numbered check mappings.
- The shared notebook adapter's offline checks confirm no workspace calls during setup, no execution while the live gate is off, and no function writes before the separate write gate. A separate serverless run also executed the core notebook, as recorded below.

Commands for local regression and type checks, from the repository root:

```bash
PYTHONPATH=workshop_app .venv/bin/python -m unittest discover -s workshop_app/tests -v
```

Run `npm run typecheck` and `npm run build` from `workshop_app/frontend/`. The bundle invokes `build.sh`, which also packages quickstart documentation.

## Workspace observations

- The app starts and returns configuration-ready health. Its content endpoints include the local customer guide and all six packaged quickstarts.
- The app identity reaches the configured SQL warehouse.
- The configured model service exists and answers the permitted workshop prompt through the governed chat path.
- A Sensitive Data Detection policy, scoped only to the new service and the named rehearsal identities, blocks the synthetic US SSN prompt. Policy mode is ENFORCE, phase PRE_CALL, action BLOCK.
- The service reports a configured service-wide limit of 50 requests per minute. No burst test ran; this is configuration evidence, not HTTP 429 evidence.
- Existing external-spend, internal-billing, and audit queries return data. These reports can cover other workspaces/services visible to the identity and do not establish spend or audit correlation for this workshop alone. No account-spend amounts or raw audit arguments appear in this record.
- The permitted call includes project/task request tags. The first attribution queries returned action required. At 19:32–19:33 UTC, project and task queries returned matching request-tagged traffic for one caller/service pair. No server-side tag evidence appeared; caller-controlled tags do not establish a budget filter.
- Logging configuration initially failed during combined creation and an update returned an HTTP/2 transport error. The service did not show logging afterward. A separate update retry with HTTP/2 disabled succeeded and returned the expected `workshop_governed_payload` table configuration. At 19:33 UTC, the inference table was reachable but contained no blocked/failed rows. The earlier block preceded logging setup; a new post-logging block and later ingestion check are required for correlation.
- Access inspection exposed a source defect: direct grants alone returned an empty list despite inherited access. The corrected source reads effective grants, keeps inheritance details, and leaves empty visibility unconfirmed. A regression check covers it. The deployed fix returned 13 visible effective principals, including two with MANAGE; these counts describe visible grants, not a completed least-privilege review.

## Browser and export checks

An isolated headless browser (separate from the user's browser profile) confirmed desktop Start here, the expandable local guide, multiple selected tasks, a working evidence-notes editor, mobile navigation, and no uncaught page errors. The native browser connector could not attach to its already-open profile, so this check used a separate temporary context.

Live API checks confirmed two selected tactical tasks enter outcomes JSON, Markdown, and PDF together. PDF output begins with the expected PDF signature. Passing automated checks retain an awaiting-confirmation status until someone explicitly confirms the outcome. The UI check restored the rehearsal report to core-only scope afterward.

## Delivery and release gates still open

1. Time a complete facilitated or solo participant core, including setup handoff, manual activities, questions, and closeout; adjust the provisional schedule from observed times.
2. Have a customer unfamiliar with the repository complete preparation and the core without coaching. Record unclear words, missing instructions, help requests, and blockers.
3. Have independent participants complete the six selected tactical tasks and record actual durations. The 15–30 minute figures remain estimates.
4. Rehearse notebook resume with a participant after a Python restart. The core notebook completed serverless run `412591604646931` successfully (task `546020465875276`) and wrote its Markdown/JSON exports to the rehearsal volume. The automated run kept all 12 outcomes unconfirmed, as intended. The restore follow-up run `669160985147764` also reached SUCCESS, recovered all twelve saved records, and preserved their evidence without changing app progress. A participant should still confirm its usability.
5. Validate inference/audit/usage correlation for the actual test service after ingestion, and review a prepared budget only when in scope.
6. Review retained resource ownership and cleanup evidence, then complete the [release checklist](RELEASE_CHECKLIST.md).

The rehearsal resources remain available for review. Export evidence before stopping or removing them. The customer walkthrough documents cleanup; no destructive cleanup ran as part of these checks.

## Follow-up implementation, 2026-12-11

The session journal showed no active child workers. The previous notebook run reached SUCCESS; no restart or duplicate run was necessary. Its automatic checks covered SQL readiness, effective grants, synthetic blocking, permitted invocation, and project/task usage. It also returned a legacy-traffic finding and missing inference candidates, which remain separate review items.

Notebook restore now precedes readiness and export so a participant can recover notes and confirmations before writing a new report. The app exposes storage status and a retry action, keeping failed writes visible to participants. Local recovery checks cover preserving evidence after a failed write and reading prior results on a retry after startup failure.

The 2026-12-11 rehearsal deployment returns the new progress-storage status, and an isolated browser check confirms the failed-save message and retry recovery with no page errors. The latest inference query returned no candidate refusal/failure records. An aggregate query found two HTTP 200 rows dated 2026-12-10, so logging captured permitted traffic; block-log correlation remains unresolved after the initial ingestion window.

The release checklist and participant trial sheet now link from the root README. These documents define the remaining human trials; they do not record participant completion.

Serverless restore run `669160985147764` (task `524845078207946`) reached SUCCESS on 2026-12-11. Its result reports `restored_activities: 12`, `evidence_preserved: true`, and `app_progress_changed: false`. The run read the prior notebook JSON from the rehearsal volume; it sent no model prompts. Both serverless validation runs have terminal results, so no job monitor needs recovery.

At 17:57 UTC on 2026-12-11, the final rehearsal deployment returned healthy configuration. A live storage retry reported a successful save and preserved all ten existing app progress records unchanged. The app ran the updated reporting checks and storage-recovery implementation. No local commands or serverless runs remain active from this validation pass.
