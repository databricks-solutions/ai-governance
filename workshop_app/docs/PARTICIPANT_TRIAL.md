# Record an independent workshop trial

Use this sheet with a participant who has not worked on this repository. Start at the root README and follow the customer guide. An administrator can complete the named preparation tasks before the participant starts the core. Record setup time separately.

## Before starting

- Date, repository commit, and chosen app or notebook route:
- Workspace and dedicated workshop resource names:
- Participant role and previous Databricks experience:
- Administrator preparation completed and remaining access gaps:
- Setup start/end times and requests for help:

Do not include tokens, keys, real personal data, or raw customer prompts in this record. Keep shared resources outside the cleanup scope.

## During the core

Ask the participant to follow the written instructions without coaching. Record every question and the exact page or activity where it arose. If an administrator needs to fix access or a facilitator needs to explain a step, capture the intervention and its elapsed time. Keep failed or incomplete outcomes visible.

| Activity | Planned minutes | Actual minutes | Confirmed evidence or blocker | Help requested |
|---|---:|---:|---|---|
| Introduction and readiness | 10 | | | |
| Control: Create the governed model service | 15 | | | |
| Control: Review who can call the model service | 6 | | | |
| Control: Prove a guardrail blocks a prompt | 10 | | | |
| Control: Scan the audit trail for leaks and denials | 4 | | | |
| Choice: Inventory endpoints and flag legacy vs model services | 4 | | | |
| Choice: Put a model behind a governed name | 10 | | | |
| Choice: Choose which models teams can access | 6 | | | |
| Cost: Read 30-day spend by model | 8 | | | |
| Cost: Review rate-limit configuration | 10 | | | |
| Cost: Set budgets and alert thresholds | 5 | | | |
| Cost: Attribute usage by team and task | 7 | | | |
| Outcomes, export, and next actions | 15 | | | |
| Recovery and questions | 10 | | | |
| **Total** | **120** | | | |

Check that the participant can explain the calling identity, service name, allowed response, blocked response, configured limits, report coverage, and any missing evidence. Record their explanation in their own words. Confirm that the export matches their manual completion selections and saved notes.

## Check pause and resume

1. Save a note and select a completion outcome based on observed evidence.
2. Download the report and outcomes file.
3. For the app route, check progress storage, reopen the app, and compare the recovered note and outcome. Record any save-status message and whether its instructions help.
4. For the notebook route, end the Python session, rerun setup, restore the export before Readiness, and compare the recovered checks, notes, and confirmations.
5. Confirm that a storage or reporting failure leaves a clear next action for the participant.

## Try one tactical task

Choose the task from the accelerator index and start at its quickstart link. Record the chosen goal, preparation time, start/end times, help requests, observed evidence, and remaining work. Test each of the six topics with a suitable participant before release; do not infer every task's duration from one trial.

## Finish and record changes

Export results before cleanup. Ask the resource owner to review dependencies, then follow the customer cleanup steps for this run's dedicated resources. Record what remains and why. Confirm that shared resources remain available.

List every instruction change with the participant's observed problem and the revised acceptance check. Submit the findings through the repository's Workshop Delivery Report template when appropriate. Keep the trial open until the participant can complete the corrected path and its stated evidence within the planned time.
