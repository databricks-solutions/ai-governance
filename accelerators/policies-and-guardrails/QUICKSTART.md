# Compare PII masking and blocking

**Goal:** observe masking and blocking behavior on one dedicated workshop model service. PII means personally identifiable information. **Audience:** security reviewer or platform administrator. **Target time:** 25 minutes after preparation, excluding configuration propagation.

## Before you start

The workshop app is optional. If you have not run the core, follow [workspace preparation](../../workshop_app/START_HERE.md#1-prepare-your-workspace), then use the prerequisites below. For the app route, [deploy and configure the app](../../workshop_app/START_HERE.md#4-deploy-and-open-the-app) first. App checks usually run as the app identity; notebook checks run as the notebook user. Arrange permissions for the identity you will use.

For the notebook route, open this repository as a Databricks Git folder, then open the named notebook. Attach compatible notebook compute and run the package and widget cells. Fill the required `warehouse_id`, `catalog`, and `schema` widgets, then run the setup cell. Set `run_live_checks` to `yes` only when ready. Use `service` for a model-service name. Run only the sections named below; each calls the app's shared check function. Rerun setup after changing configuration widgets. The notebook does not update the app's saved outcomes. A longer notebook can contain writes or model calls outside this task.

You need a dedicated model service, permission to change its guardrails, permission to invoke it, and PII mask/block controls available on the account. Do not use a shared production service. Record its current settings before changing them. Check the current [service-policy guardrail model](https://docs.databricks.com/aws/en/data-governance/unity-catalog/service-policies/): some legacy per-service controls are read-only. This task requires an owner-approved editable test configuration. If your workspace manages PII through an attribute-based access control policy, ask the policy owner to prepare separate MASK and BLOCK test configurations through that supported policy workflow. Do not edit a shared policy to complete this exercise. The test uses synthetic data; do not bring a real person's information.

## Steps

1. Open the model service in the workspace **AI Gateway** page. Open its guardrail or service-policy configuration. Find the PII behavior for the request/response direction you will test and record the original values and attached policy. Continue only when the owner can change a dedicated test configuration through this workspace's supported workflow. If your account does not offer both MASK and BLOCK, stop and record feature availability as the blocker.
2. Using that supported workflow, set the test direction to **MASK** and save, or have the policy owner activate the prepared MASK test configuration. Wait for the updated configuration to take effect. In the app, **Policies → Compare mask vs block** sends a synthetic PII echo prompt. Without the app, open `reference_queries.py`, run package/setup, set `service` to your full model-service name, and run **Step 2 – Mask vs block** only.
3. Inspect the response. Save whether the synthetic value came back intact, a mask/redaction appeared, a refusal occurred, or the response was inconclusive. A model that merely declines to echo the value does not by itself prove masking.
4. Change the same direction to **BLOCK** through the supported workflow, or activate the owner's prepared BLOCK test configuration. Save, wait for the change, and repeat the same probe. Capture a guardrail-specific block response. Authentication errors, timeouts, and missing-service errors do not count as blocks.
5. In the app, run **See how a block is delivered**. In the notebook, use **Step 3 – How a block is delivered** and read the shared check's actual response details. Record HTTP/error shape and any guardrail reason. One block response does not prove behavior during policy evaluation failures.
6. Restore the original guardrail settings and confirm that the service owner can use the service normally.

**Expected evidence:** the test service and direction, both saved settings, synthetic probe results for each setting, and the restored configuration. If either behavior remains inconclusive, keep it as a follow-up instead of marking both modes proven.

## If it does not work

- If behavior does not change, confirm the model name points to this service, the request uses the intended API path, and the updated setting has propagated.
- If you see unrelated keyword or safety blocking, use a dedicated test service with only the intended PII rule for this comparison and record the change with its owner.
- If a result reports an error, inspect its classification and reason. Only a guardrail-specific refusal supports this outcome.

## Cleanup

Restore the original configuration even if the task fails. Keep the synthetic evidence and remove any test-only service only after its owner confirms no other workload uses it. Longer benchmarks and provider-path comparisons are separate exercises.

## Save the result and stop

Record the service or asset name, time, identity, observed result, and any blocker. Save your evidence notes alongside the exported report. In the app, open **Outcomes** and mark **Done** only for outcomes the evidence supports. Use **Add to POC** for unresolved work. Export the POC document and outcomes JSON. Without the app, save a copy of the notebook output and those same notes.

This completes the tactical task. The other exercises in this folder are optional follow-up work. Their setup and run time are separate from this task.
