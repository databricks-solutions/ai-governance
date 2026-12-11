# Tactical accelerator delivery plan

Updated 2026-12-10. The [workshop todo](WORKSHOP_TODO.md) tracks implementation and rehearsal. This document replaces the earlier plan for two-hour deep dives.

## Current delivery shape

The core occupies a two hour session. Accelerators follow separately as small tasks customers can run independently. Each topic has one default task with a target duration of 15–30 minutes after preparation. Durations need rehearsal; feature provisioning, registration of a source asset, and telemetry delay are additional time.

The [task catalog](../../accelerators/README.md) links six customer quickstarts. Each guide names the audience, inputs and permissions, numbered actions, expected evidence, troubleshooting, cleanup, and stopping point. The longer notebooks remain optional extensions.

## Configuration contract

`config/accelerators.yaml` adds these fields to each topic:

- `duration_minutes`: planned task duration after prerequisites.
- `entry_url`: public quickstart guide.
- `prerequisites`: short preparation list for the app.
- `quickstart_step_ids`: existing step IDs that form the default task.

The five `reference_queries.py` notebooks call the app's existing check functions through `accelerators/_shared.py`; they do not keep separate API/SQL implementations. Setup uses explicit widgets and notebook-runtime identity, live checks default off, and policy creation needs a separate write gate. The Skills lab remains a separate manual instruction-file exercise.

The `steps` list retains all original IDs to preserve saved results. The app can display the selected quickstart steps by default and offer the rest as extensions. Scope and exports should follow selected tasks rather than requiring every extension.

## Completion evidence

| Task | Sufficient evidence | Claims outside this task |
|---|---|---|
| MCP policy logic | New function and intended ALLOW/DENY results on two synthetic inputs | Attached policy or live tool-call enforcement |
| Agent ownership and versions | Target registered name, owner, and version details | Deployment, evaluation, rollback, or tracing |
| Coding route and identity | Recent usage consistent with intended service, client path, and developer | Throttling, guardrail behavior, or cost savings |
| Provider credentials | Confirmed target provider and secret references in inspected credential fields | Successful invocation or complete credential security |
| PII mask/block | Saved test settings and synthetic responses for each mode, with original settings restored | Broad effectiveness or fail-closed behavior during evaluation errors |
| Personal skill | Skill visible in settings and example behavior in fresh conversations | Data authorization, non-bypassable allowlist, or Unity Catalog Skill registration |

## Release checks

1. Have a new participant follow each quickstart without coaching, starting from its link.
2. Record preparation time separately from task time and telemetry waits.
3. Check current product availability and navigation on the target workspace. New service-policy and Unity Catalog Skills surfaces may differ from older notebooks.
4. Confirm app and notebook evidence support the same narrow outcome. Keep unresolved behavior as follow-up.
5. Check selected-task exports exclude unselected optional extensions.
6. Confirm every task restores test settings and preserves shared resources.

The quickstarts currently describe repository source behavior. They do not establish successful delivery on a current customer workspace.
