# Workshop refresh: progress and todo

Review date: 2026-12-10. Target: a two hour core workshop plus small tactical accelerators. Customers must be able to complete both independently, using clear, simple language and a complete walkthrough.

This review covers repository content and source code at `3649dd5`. It does not establish that the app or notebooks work on a current customer workspace. Checked items below mean the repository contains the implementation, not that a delivery rehearsal passed.

The session's Tasks tab tracks all 46 open items from this review as `task-09` through `task-54`. Keep this checklist and those task statuses synchronized as implementation progresses.

Implementation update, 2026-12-10: the customer guide, shared app/notebook core, six tactical quickstarts, scope selection, evidence notes, and delivery documents now exist. The default schedule includes readiness plus 11 core activities; the three original extensions retain their saved IDs. See [rehearsal evidence](REHEARSAL_2026-12-10.md) for the local and live checks. Timed delivery and independent participant trials remain open.

## Progress

- [x] Restructure the core to Control → Choice → Cost. `config/steps.yaml` retains its original 15 activity IDs; the default path now schedules readiness and 11 core activities, with three optional extensions.
- [x] Put governed model-service creation first and attach subsequent controls to that service.
- [x] Give core steps outcomes, action locations, tier labels, and executable actions or manual instructions.
- [x] Add a workshop flow map and shared progress/outcomes tracking.
- [x] Export workshop outcomes and a Markdown/PDF POC document, including follow-up items and selected accelerator content.
- [x] Include a static maturity assessment and prerequisite checklist; move slow budget creation into preparation.
- [x] Separate six optional accelerator topics from the core: MCPs, Agents, Coding, Providers, Policies, Skills.
- [x] Supply standalone reference material and notebooks so participants have a route without app deployment.

The October restructure (`c6ae78a`, PR #81) establishes most of this foundation. The remaining work centers on delivery scope, evidence, and independent completion.

## P0: make the whole workshop self-contained and self-explanatory

Independent customer completion is a release requirement for the core and every accelerator. The repository and app must supply the explanations, examples, and instructions needed to finish; a facilitator can help, but no step should depend on a spoken explanation, slide deck, internal document, or account-team intervention beyond explicitly named administrative prerequisites.

- [x] Create one customer-facing **Start here** entry point linked from the root README and app. Explain who the workshop suits, what participants will accomplish, what they need, how long preparation takes, and the next action.
- [x] Provide a numbered path from preparation → setup → readiness check → core activities → results export → cleanup or resume → optional accelerators. Keep the app and notebook routes easy to follow without requiring participants to switch routes mid-exercise.
- [x] Make setup complete: list required tools and permissions, explain where to find each configuration value, provide copyable commands with clearly marked replacements, and show the expected result after each setup action.
- [x] Supply sample prompts, task data, and configuration examples for the default core. Require customer-specific assets only when an activity explicitly needs them, and explain how to obtain or create them.
- [x] Rewrite participant copy in short sentences and familiar words. Define acronyms and product terms on first use; explain why a concept matters before asking participants to configure it.
- [x] Give every activity the same walkthrough: **Goal → Before you start → Steps → Expected result → Check your work → If it does not work → Next step**. State where each action happens and which identity or role needs to perform it.
- [x] Replace vague instructions such as “configure it in the UI” with exact navigation, field names, example values, and a clear return point in the walkthrough. Add screenshots or diagrams where they resolve ambiguity, with text instructions alongside them.
- [x] Explain readiness failures in plain language: what is missing, who can fix it, how to fix it, and whether the participant can continue. Include expected wait times and a retry or resume instruction.
- [x] Document resource changes, how to save and resume progress, and how to remove workshop-created resources. Identify resources participants may want to keep and provide a safe cleanup sequence.
- [x] Make every required resource accessible to customers. Include essential instructions and examples in the repository; use public product documentation for supporting detail and remove required internal links.
- [x] Add a final “What you accomplished” walkthrough that explains the evidence, unresolved items, exported next actions, and which tactical task to choose next.

Acceptance check: a customer unfamiliar with the repository can start at the root README, prepare their workspace with the named administrator where necessary, finish the core, interpret the results, and complete a chosen accelerator without live coaching. Record every point where the participant needs an explanation and fix the walkthrough before release.

## P0: settle and enforce the delivery contract

- [x] Make 120 minutes the total core booking, including introduction, transitions, questions, and outcomes export. Current intro/prerequisite copy says two hours hands-on **plus** slides, while the brochure promises one two-hour session.
- [x] Assign minutes to each retained activity and identify a minimum completion path. Tier badges alone do not establish a schedule.
- [x] Resolve sequencing: run the existing workspace connection/context check during preflight, before the first Control activity. The current connection card sits in the later Choice section.
- [x] Consolidate model-service creation and the later governed-name/client-contract lesson into one continuous exercise, or explain the distinct proof each requires.
- [x] Move contextual MCP policy authoring into a tactical accelerator; keep the core focused on one governed model service unless customer scope specifically requires MCP.
- [x] Align budget scope: the core marks `cost_budgets` mandatory, but preparation makes budget creation optional. Decide what every participant must demonstrate and provide a path when account-console access is unavailable.
- [x] Define the default session exit criteria: a governed service, an allowed request and blocked request, an access review, rate-limit evidence, spend/usage interpretation, and exported next actions with owners.

Proposed schedule for review, not measured delivery timing:

| Segment | Minutes | Participant result |
|---|---:|---|
| Introduction and readiness confirmation | 10 | Agree scope and confirm preparation |
| Control | 35 | Create the service, review access, prove a guardrail, locate evidence |
| Choice | 20 | Invoke the governed name and understand model/path choices |
| Cost | 30 | Review limits, spend, attribution, and a prepared budget |
| Outcomes and next actions | 15 | Export results and select independent follow-up work |
| Questions and recovery buffer | 10 | Absorb transitions and setup issues |
| **Total** | **120** | |

Keep routing comparisons and extra model demonstrations available as extensions if rehearsal timing requires more space.

## P0: turn accelerator topics into small independent tasks

The original topic pages contained 51 steps: MCPs 10, Agents 7, Coding 9, Providers 7, Policies 8, Skills 10. Those IDs remain available. Each topic now defaults to one tactical quickstart; other steps appear only as selected extensions or saved history.

- [ ] Adopt a provisional target of 15–30 minutes per tactical task; confirm durations through rehearsal.
- [x] Give each task one concrete outcome, named audience, prerequisites, inputs, numbered actions, expected evidence, troubleshooting, cleanup, and a clear stopping point.
- [x] Support entry directly from a README/notebook link. State any core dependency explicitly and provide setup instructions for participants who have not run the core.
- [x] Keep longer notebooks and production frameworks as further reading beyond the task's completion criteria.
- [x] Add duration, prerequisites, and standalone entry links to accelerator configuration and the app's selection flow.
- [x] Review scope persistence and exports for multiple independently selected tasks. The Outcomes page currently displays one accelerator at a time; POC export infers selection from progress.
- [x] Reconcile each task's app instructions, reference notebook, and README against the same acceptance criteria.

Candidate first tasks, using existing material:

| Topic | First tactical task | Completion evidence |
|---|---|---|
| Coding | Inspect one developer's configured coding-agent route | Recent service and developer usage consistent with the client request |
| Policies | Compare PII mask and block on one model service | Recorded responses show both behaviors |
| MCPs | Create and evaluate one contextual policy function | Synthetic ALLOW and DENY logic; live attachment remains an extension |
| Providers | Inspect an existing external-provider route | Provider configuration and inspected credential references |
| Agents | Inspect one registered agent | Owner and version visible for the target asset |
| Skills | Create and invoke one minimal skill | Skill loads and completes a defined example |

Split routing/Omnigent, agent evaluation/lifecycle, MCP poisoning/telemetry, provider isolation/fallback, and skill promotion/evaluation into later tasks as demand warrants.

## P1: make completion match the evidence

- [x] Reconcile the core rate-limit outcome with its action. `t_rate_limits` reads configured limits; it does not produce the promised HTTP 429. Either narrow the outcome or require a controlled enforcement check with the relevant identity and propagation time accounted for.
- [x] Reconcile budget claims with `t_budget_status`. It queries spend; it does not verify budget existence, scope, thresholds, or alert delivery. Capture manual evidence or narrow the completion claim.
- [x] Replace the Policies effectiveness step's readiness-only check (`pii_safety_readiness`) with an actual labeled-set result, or rename it to preparation and move measurement into its own task.
- [x] Review every action's successful result against the step outcome. Distinguish configuration inspection, behavioral proof, manual confirmation, and readiness in the UI and export.
- [x] Document execution identity for each proof: app service principal versus participant identity. Ensure participant access claims use evidence from that participant.
- [x] Prepare historical telemetry and explain ingestion lag, empty results, and partial cost coverage. Document how `system.billing` access affects internal-model dollar reporting.
- [x] Recheck current APIs, preview availability, and product claims against official documentation before release. In particular, substantiate the Skills README's absolute claims that its directory allowlist cannot be bypassed.

## P1: synchronize delivery material

- [x] Update root/app READMEs, brochure, prerequisite copy, and accelerator landing pages to the same agenda and timing.
- [x] Refresh `COVERAGE.md` and `GAP_ANALYSIS_ENABLEMENT.md`: both still describe a 14-step core and contain older scope references. `COVERAGE.md` also retains an extra hour of slides/discussion.
- [x] Replace or clearly archive the old `ACCELERATOR_PLAN.md`; it targets deeper two-hour sessions and warns that its counts reflect an earlier version.
- [x] Bring `reference/README.md` and `reference/core_walkthrough.py` into parity with the revised core; the README still describes a 14-step route in the old order.
- [x] Add Skills to the accelerator index and reconcile the root README's promise of a `reference_queries.py` in every folder: Skills currently supplies `build_a_skill.py` instead.
- [x] Produce a facilitator runbook with minute marks, preparation checks, expected results, recovery choices, and a closeout checklist.
- [x] Remove or label internal-only links in participant material, and confirm that independent participants can reach every required resource.

## P2: rehearse and release

- [ ] Run the proposed core on a clean customer-like workspace with a facilitator and participant; record actual activity times and blockers.
- [ ] Have a participant unfamiliar with the repository complete preparation and the entire core from **Start here** without live coaching. Record missing explanations, unclear language, navigation problems, and requests for help; resolve these before release.
- [ ] Have someone complete each first tactical task from its entry link without facilitator help; record time and missing instructions.
- [x] Check outcomes and Markdown/PDF exports for core-only, partial completion, blocked steps, and multiple selected tasks.
- [ ] Check app and notebook routes against the same expected evidence; confirm cleanup leaves shared resources intact.
- [x] Extend the existing workshop delivery report template to capture actual core duration, unfinished activities, and independent accelerator completion.
- [ ] Publish one release checklist and make the customer walkthrough, reviewed agenda, task catalog, and facilitator runbook easy to find from the root README. Documentation and links now exist, including the participant trial sheet; final release waits for the prerequisite participant and cleanup trials.

Suggested work order: agree the 120-minute path and independent completion criteria → build the customer walkthrough and extract the first tactical tasks → align completion evidence → synchronize documentation → rehearse with independent participants and trim → release.

## Follow-up implementation, 2026-12-11

- The app now shows progress-storage failures and offers a retry action. A failed startup read keeps the existing volume file intact until retry can read it and merge the current session's edits.
- Notebook restore now precedes Readiness and export. It validates the notebook export format and preserves recorded checks, notes, and manual confirmations.
- The latest reporting changes distinguish available spend from budget coverage and keep legacy-traffic findings as inventory results.
- [Participant trial sheet](PARTICIPANT_TRIAL.md) provides per-activity timing, help-request, resume, and cleanup records. Human completion trials remain open.
