# Policies accelerator

**[Start the tactical task: Compare PII masking and blocking](QUICKSTART.md)**

Allow about 25 minutes after preparation. The quickstart supplies prerequisites, numbered steps, expected evidence, troubleshooting, and cleanup. You can complete it with or without the workshop app.

The task compares behavior on one dedicated test service using synthetic data, then restores its original configuration. Access to both controls through an editable test configuration is a prerequisite. [Current service-policy guidance](https://docs.databricks.com/aws/en/data-governance/unity-catalog/service-policies/) can differ from older per-service guardrail notebooks; do not assume legacy settings remain editable. One response does not establish policy effectiveness or fail-closed behavior during evaluation errors.

## Optional extensions

These longer exercises have separate setup and run time. They are not required to finish the tactical task.

| Material | Purpose |
|---|---|
| [reference_queries.py](reference_queries.py) | PII probes, response shapes, path checks, and benchmark-source readiness. Inspect errors; an unrelated exception is not a guardrail block. |
| [guardrail_benchmark.py](guardrail_benchmark.py) | Longer labeled-set evaluation. Dataset access, model calls, and extra setup apply. |
| [apply_guardrails.py](apply_guardrails.py) | Additional guardrail configuration patterns; confirm support for the current service type. |

## Record the result

Follow the quickstart’s stopping point. In the app, open **Outcomes**, record what the evidence shows, and download your results. Without the app, save notebook outputs and a short list of unresolved actions. Do not mark an outcome complete based only on a green configuration or readiness check.
