# Workshop release checklist

Use this checklist before calling the refresh ready for customer delivery. File existence or a source review does not complete a live exercise or independent-participant rehearsal. Keep unchecked items open until the named evidence exists.

## Record the release candidate

- [ ] Record the commit, date, app/notebook route, account/region, and current feature availability.
- [ ] Record the explicitly selected CLI profile for live work without including tokens or credentials.
- [ ] Record the participant and app identities, catalog/schema/service names, and grant scope.
- [ ] Link the actual rehearsal results and defects from the delivery report.

## Content and navigation

- [ ] Root README and app lead to the same customer Start here path.
- [ ] Preparation, setup, readiness, Control, Choice, Cost, outcomes, resume, cleanup, and next tasks form a numbered route.
- [ ] Essential instructions and examples live in the repository and work for customer accounts without internal links.
- [ ] Every activity explains goal, inputs, location/identity, actions, expected result, check, recovery, and next action.
- [ ] Terms and acronyms have a first-use explanation; a new participant can follow the language.
- [ ] Public documentation and the selected account support current API, preview, pricing, and product claims.
- [ ] App and notebook instructions target the same object and use the same acceptance criteria.

Use the [participant trial sheet](PARTICIPANT_TRIAL.md) to capture timing, help requests, resume behavior, and cleanup evidence.

## Core rehearsal

- [ ] Prepare a clean customer-like workspace using the customer instructions; record setup time separately.
- [ ] Run the core with an introduction, transitions, questions, recovery, and exports inside 120 minutes; record activity times and unfinished work.
- [ ] Have a participant unfamiliar with the repository complete preparation and the core without live coaching; record every help request and fix its cause.
- [ ] Confirm a governed service and record the identity/path used for its allowed request.
- [ ] Record access grants and distinguish app-identity findings from participant access.
- [ ] Trigger the intended guardrail with a non-sensitive example and save observed evidence.
- [ ] Record configured rate-limit scope and values; require a separate controlled HTTP 429 result for enforcement claims.
- [ ] Read spend and usage with source/time range/freshness; explain empty data, missing grants, and internal versus external cost coverage.
- [ ] Review a prepared budget only when in scope; keep configuration, spend, alert, and blocking claims separate.
- [ ] Review relevant audit/inference records or record the exact unresolved evidence gap.

## Tactical tasks

- [ ] Each of the six topics has a small task with one outcome, prerequisites, entry link, actions, expected evidence, recovery, cleanup, and stopping point.
- [ ] Have an independent participant complete each first task without coaching. Record elapsed time after preparation and resolve missing instructions.
- [ ] Confirm task duration fits its stated 15–30 minute target or revise its scope/estimate.
- [ ] Keep longer notebooks, production frameworks, and extra tasks outside the first task's completion criteria.
- [ ] Confirm each task uses the intended identity and actual service/tool/model availability.

## Outcomes, recovery, and cleanup

- [ ] Review Markdown, PDF, and JSON exports for core-only, partial, blocked, and multiple selected task cases.
- [ ] Confirm exports preserve the actual criteria, manual confirmations, missing evidence, and owned next actions.
- [ ] Save progress, restart/reopen the deployment, and confirm the expected shared record survives.
- [ ] Confirm the walkthrough explains memory-only progress if persistence fails and how to save an export.
- [ ] Test the app and notebook cleanup instructions against only workshop-created resources; confirm shared resources remain available.
- [ ] Check resource dependencies and preserve required audit/inference evidence before cleanup.
- [ ] Resolve release-blocking defects and record accepted limitations with an owner.

No rehearsal has completed merely because this checklist exists. Live account validation, independent participants, and cleanup evidence remain required before release.
