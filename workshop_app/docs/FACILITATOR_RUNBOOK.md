# Run the two hour core

Customers can use [Start here](../START_HERE.md) on their own. This runbook adds time markers for a facilitator or a participant pacing a solo session. It uses the same instructions and completion criteria as the customer walkthrough.

The agenda targets **120 minutes total** after preparation. It includes introduction, transitions, questions, and export. Treat timings as a working budget until rehearsal confirms them. Do not add a slide session before the clock or move closeout after it.

## Before starting the clock

1. Complete [preparation](PREREQUISITES.md), including app or notebook setup, account grants, model access, warehouse access, and a saved-progress check.
2. Choose one dedicated workshop model service and confirm its base model is available. Record its `catalog.schema.service` name.
3. Confirm which identity will run each check. App checks normally use the app's service principal; a notebook normally uses its participant's identity.
4. Prepare an allowed sample prompt and the exercise's guardrail trigger. Use non-sensitive examples. Record a baseline result and verify the chosen guardrail can apply to this service.
5. Confirm usage/audit query access and freshness. Prepare historical records from the same workspace if recent requests have not arrived. Label historical examples with their dates and source; do not present them as evidence of today's requests.
6. If reviewing a budget, prepare it ahead of time. Collect its scope and threshold. Do not wait for budget creation or an alert during the core.
7. Keep the chosen route open. Confirm participants can reach all required material without an internal document or account-team explanation.

If a required dependency is missing, resolve it before the session or explicitly narrow the scope and record the blocked outcome. A healthy app configuration response alone does not establish readiness.

## Agenda

| Clock | Minutes | Activity | Exit check |
|---|---:|---|---|
| 00:00–00:10 | 10 | Introduction and readiness confirmation | Explain the goal, identify the service and calling identity, confirm connection |
| 00:10–00:45 | 35 | Control | Create/select the service, review access, send a guardrail test, locate evidence |
| 00:45–01:05 | 20 | Choice | Invoke the governed name and inspect model/path choices |
| 01:05–01:35 | 30 | Cost | Review configured limits, spend, attribution, and a prepared budget when in scope |
| 01:35–01:50 | 15 | Outcomes and next actions | Export results, assign owners and dates, select a follow-up task |
| 01:50–02:00 | 10 | Questions and recovery buffer | Resolve short questions or record remaining work |
| **Total** | **120** | | |

The buffer can absorb a short interruption earlier in the session. Preserve the 15-minute closeout even if an activity runs long.

## At each activity

1. Read the outcome and state what evidence will satisfy it.
2. Identify where the action runs and whose permissions it uses.
3. Follow the walkthrough's numbered actions, then read the result details.
4. Ask whether the result proves readiness, configuration, or behavior. Record that distinction.
5. Mark the outcome Done only after confirming it. Use N/A for out-of-scope work and Add to POC for an unresolved next action. POC means proof of concept.

A blocked request can prove a guardrail behavior for that prompt, identity, and route. A green configuration check does not establish that a rate limit returned HTTP 429 or a budget alert arrived. Capture those separately when making those claims.

## Recovery and scope choices

| Problem | In-session action | Follow-up |
|---|---|---|
| Model service or base model unavailable | Confirm the configured name and permitted alternative; stop dependent activities until it exists | Owner confirms feature/model availability and access |
| Permission denied | Record object, identity, and error; avoid repeatedly rerunning the same denied operation | Administrator applies the required grant and participant retries |
| Reporting empty or delayed | Check time range and freshness; inspect labeled historical evidence if available | Retry after ingestion; keep today's result unconfirmed |
| Inference logging unavailable | Save the observed request/response evidence and record missing logging | Platform owner fixes storage/logging and checks matching records |
| Budget not prepared | Skip the optional review and record budget setup as a next action | Budget owner creates/reviews it outside the core |
| Activity exceeds its budget | Record current evidence and next action, then proceed to an independent activity | Complete the unfinished proof as follow-up |

MCP policy authoring belongs in its tactical task. Routing comparisons and extra model demonstrations are extensions. Keep them outside the minimum path when time is short.

## Closeout

- Review what each outcome actually proves and note missing evidence.
- Download the POC document and outcomes file. Check contacts, scope, and selected task content.
- Give every unfinished task an owner, next action, and target date.
- Select at most the next useful tactical task; read its prerequisites before starting it later.
- Explain shared progress, resume, and cleanup from the customer walkthrough.
- Record actual timings, help requests, incomplete activities, and defects in the [delivery report](https://github.com/databricks-solutions/ai-governance/issues/new?template=workshop-delivery-report.yml).

The workshop produces evidence and next actions. Production acceptance requires a separate review of the customer's intended workloads, controls, operations, and recovery requirements.
