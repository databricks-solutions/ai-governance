# Enablement gaps and follow-up scope

Updated 2026-12-10. This document replaces the historical feature-by-feature analysis from July/August 2026. That analysis mixed older endpoint ACLs, earlier workshop counts, preview assumptions, and reference-workspace observations. Git history retains those observations; they do not establish current customer behavior.

The current requirement is a **two hour total core** plus **small self-service tactical tasks**. Customers need complete preparation, a clear numbered walkthrough, simple explanations, and enough evidence to interpret their own results. See [coverage](COVERAGE.md), [preparation](PREREQUISITES.md), and the [refresh todo list](WORKSHOP_TODO.md).

## Gaps to resolve in the delivery package

| Gap | Required result | Acceptance evidence |
|---|---|---|
| Independent completion | A customer can start from the repository and finish without coaching | A new participant's recorded preparation and core run, including every request for help |
| Consistent navigation | App and notebook instructions follow preparation, readiness, Control, Choice, Cost, and closeout | Completed run in each route without an unexplained jump |
| Timing | Introduction and results fit inside 120 minutes | Actual timings and unfinished activities from rehearsal |
| Plain language | Explain each term before using it and give a clear next action | Review by someone unfamiliar with the repository |
| Guardrail proof | Distinguish a configured policy from a request it actually blocked | Recorded allowed/blocked requests and identity/path information |
| Rate-limit proof | Describe configuration inspection accurately | Values and scope for the core; separate HTTP 429 evidence when enforcement is the claimed outcome |
| Budget proof | Separate spend reporting, budget settings, and alert delivery | Separate evidence for each claimed result |
| Telemetry | Explain missing access, empty results, lag, and partial cost coverage | Known request/query/time-range evidence and recovery guidance |
| Tactical scope | One small concrete outcome per accelerator | Independent completion time, evidence, cleanup, and stopping point |
| Exports | Carry incomplete work into owned next actions | Core-only, partial, blocked, and multiple-task export review |

## Checks to keep in the core

Review the workshop service's access grants and the broader model access relevant to it. Record inheritance and the identity used for the review. Do not assume the defaults observed on a reference account apply to the customer's account. A participant who can call a base model directly may have another route around the workshop service; record that as an access-design follow-up.

Keep the governed service name and client path together in the explanation. Legacy serving endpoints and Unity Catalog model services use different control surfaces. Read permissions from the object the client actually invokes, and record that object in the results.

Keep the distinction between request tags and service tags in the cost explanation. Request tags come from the caller; service tags come from the owner. Inspect the tags and table freshness before concluding that attribution failed. Use the billing source needed for the model type and label illustrative pricing.

## Work for tactical accelerators

- **Coding:** start with a configured client, confirm its actual target and identity, and restore the original configuration if you changed it. An optional controlled rate-limit exercise needs a dedicated service and a propagation/retry plan.
- **MCPs:** inspect the service's actual tools before choosing a policy test. A read-only service cannot prove denial of a write tool it does not expose. Record whether the check uses the user or app identity.
- **Policies:** confirm the policies available on the current account. A readiness check for inference data does not measure effectiveness. Use a labeled prompt set for effectiveness claims and record mask/block behavior separately.
- **Providers:** inspect an existing provider route and credential references without revealing secret values. Arrange any route and credential setup before this task; migration and fallback are separate exercises.
- **Agents:** inspect the owner and versions of an existing registered agent before expanding to registration, evaluation, or lifecycle management.
- **Skills:** create and invoke a small skill before introducing production review gates. A file allowlist does not establish that users cannot send equivalent instructions through another route.

## Customer-specific follow-up

Plan separate work for enterprise identity provisioning, network changes, production credential rotation, infrastructure automation, custom cost dashboards, external application integration, long-term monitoring, or full migration. These tasks have their own dependencies and acceptance criteria.

Before promising any feature or service-level behavior, consult current public documentation and confirm availability on the selected workspace. Do not turn an old preview observation or an unavailable built-in policy name into a customer commitment.

## Release evidence still required

The repository refresh does not complete workspace rehearsal. Record the chosen account and region, current feature availability, identities, actual timings, expected and observed results, exports, cleanup, and remaining defects using the [release checklist](RELEASE_CHECKLIST.md). Keep that evidence separate from statements that content or code exists in the repository.
