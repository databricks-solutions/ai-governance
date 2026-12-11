# Workshop coverage

Updated 2026-12-10 for the self-service refresh. This document replaces the previous step-count and field-guide comparison. Use [steps.yaml](../config/steps.yaml) for the current core activities, [accelerators.yaml](../config/accelerators.yaml) for optional tasks, and [the customer walkthrough](../START_HERE.md) for the route through them. Configuration changes can alter activity counts; this document describes outcomes rather than promising a fixed number of cards.

## Delivery contract

Preparation happens before the core. Allow time for account access, deployment, and readiness checks. The core has a **120-minute total budget**, including introduction, transitions, questions, and results export. Customers must be able to follow the same path without a facilitator.

The default order is **Control → Choice → Cost** after a connection check. The session creates and inspects one governed model service. A model service is a named Unity Catalog asset that clients invoke through the Gateway. The workshop records what each check proves and carries unresolved work into the exported next actions.

Tactical accelerators target **15–30 minutes per task after preparation**. Longer reference notebooks and frameworks support further work. They do not extend the core agenda.

The [facilitator runbook](FACILITATOR_RUNBOOK.md) supplies the time budget. Timing remains a delivery target until rehearsal establishes actual completion times. The [release checklist](RELEASE_CHECKLIST.md) tracks the required evidence.

## Outcome coverage and evidence

| Area | Core outcome | Evidence to record | Limit of that evidence |
|---|---|---|---|
| Governed service | Create or select one workshop model service | Its full `catalog.schema.service` name and service configuration | Existence does not prove controls fired |
| Access | Review who can call or change the service | Effective grants, identity used for the check, and any broad principal | App-identity access does not prove participant access; one service review does not find every bypass path |
| Guardrails | Send a sample request that should trigger a configured guardrail | The response or refusal and, when available, its matching inference record | A single example does not establish effectiveness across all prompts or API paths |
| Model choice | Invoke the intended governed name and inspect available models | Request target and response, plus inventory findings | A successful call alone does not establish enforcement parity or complete a migration |
| Rate limits | Inspect the limits configured on the workshop service | Limit values, target service, scope, and calling identity | Configuration inspection does not prove an HTTP 429; use a separate controlled test for that claim |
| Cost | Read spend with clear source and time range | Returned rows, source tables, pricing basis, and missing permissions | External-provider dollars exclude internal DBU spend unless billing data is available |
| Attribution | Inspect usage by team or task | Request/service tags, caller, target, and freshness | Caller-supplied tags support analysis; they do not create a trusted budget boundary |
| Budget review | Inspect a prepared budget when in scope | Scope, threshold, recipient, and any separate alert evidence | A spend query does not verify budget configuration, alert delivery, or hard blocking |
| Audit | Locate relevant audit or inference evidence | Query, time range, matching record, or the reason evidence is missing | An empty delayed result does not prove that a request did not occur |
| Closeout | Export confirmed results and next actions | POC document, outcomes file, owners, and dates | Workshop completion does not certify production readiness |

Use manual confirmation only when the participant can name the evidence. Mark blocked or incomplete work as follow-up. Keep configuration checks, behavioral tests, and readiness checks distinct in the record.

## Accelerator scope

| Topic | Tactical focus | Further work outside the first task |
|---|---|---|
| MCPs | Evaluate one policy function against synthetic ALLOW and DENY inputs | Identity comparison, managed/external service differences, metadata review, telemetry |
| Agents | Inspect an existing registered agent's owner and versions | Evaluation, promotion, retirement, and operational ownership |
| Coding | Check an existing developer client's route and attribution | Per-path controls, rate-limit enforcement, routing, attribution |
| Providers | Inspect an existing provider route and its credential references | Catalog bindings, migration, fallback, and cost reconciliation |
| Policies | Compare mask and block responses | Labeled-set evaluation, custom policies, path coverage |
| Skills | Create and invoke one minimal skill | Registry tiers, review gates, deployment, evaluation, audit |

Each accelerator must state its own inputs, identity, expected result, recovery steps, cleanup, and stopping point. Its README is a customer entry point, not a facilitator's outline.

## Work that requires a separate plan

The core does not perform an estate-wide migration, redesign enterprise access roles, configure private networking, rotate production credentials, benchmark production latency, or establish long-term monitoring. It can identify a need for these and assign next actions.

For a migration, inventory clients and legacy routes, create the new service alongside the current route, validate behavior and reporting, move clients in stages, and remove old access only after the owner agrees. Keep rollback criteria and production acceptance separate from workshop outcomes.

The [POC document template](POC_DOC_TEMPLATE.md) and app export support follow-up planning. Use public product documentation to confirm current APIs and feature availability on the chosen account. Historical observations from another workspace do not establish the current account's behavior.
