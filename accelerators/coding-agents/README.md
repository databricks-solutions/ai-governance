# Coding accelerator

**[Start the tactical task: Check one developer’s coding-agent route](QUICKSTART.md)**

Allow about 20 minutes after preparation. The quickstart supplies prerequisites, numbered steps, expected evidence, troubleshooting, and cleanup. You can complete it with or without the workshop app.

The task sends one small request and reviews the intended service and developer identity in usage records. It needs an already configured client and can take longer when telemetry has not arrived. It does not prove a rate limit or spend cap.

## Optional extensions

These longer exercises have separate setup and run time. They are not required to finish the tactical task.

| Material | Purpose |
|---|---|
| [reference_queries.py](reference_queries.py) | Shared app routing and attribution checks plus optional path, burst, budget-basis, and audit checks. Review the configured service and caller before enabling live checks. |
| [rate_limiting.py](rate_limiting.py) | Configure limits and observe throttling. Use dedicated test resources. |
| [usage_tracking_finops.py](usage_tracking_finops.py) | Usage and cost analysis; includes [usage_dashboard.lvdash.json](usage_dashboard.lvdash.json). |
| [openai_agents_sdk.py](openai_agents_sdk.py) | Connect an agent stack using the OpenAI-compatible path. |

## Record the result

Follow the quickstart’s stopping point. In the app, open **Outcomes**, record what the evidence shows, and download your results. Without the app, save notebook outputs and a short list of unresolved actions. Do not mark an outcome complete based only on a green configuration or readiness check.

## Throughput and budget extensions

[Rate limits](https://docs.databricks.com/aws/en/ai-gateway/rate-limits) can allow short bursts above the configured rate. A successful HTTP 429 probe demonstrates that rejection for that caller and request; it does not prove an exact immediate spend ceiling. [Budgets](https://docs.databricks.com/aws/en/admin/account-settings/budgets) can support alerts and **Block usage** according to the actual configuration and available account features. Inspect that configuration and capture the relevant behavior separately from usage queries.
