# Tactical accelerators

Choose one task for a specific follow-up goal. Each [quickstart](#choose-a-task) contains preparation, numbered actions, expected evidence, troubleshooting, and cleanup. Target times exclude setup and telemetry delay and still need rehearsal.

You can use the workshop app or follow the linked guide without deploying it. The app's default cards cover the tactical task. Additional cards and notebooks are optional extensions; they do not count toward the task's completion.

## Choose a task

| Topic | Task | Target time | Start |
|---|---|---:|---|
| MCPs | Check one policy function's ALLOW / DENY logic | 25 min | [MCP quickstart](mcp-servers/QUICKSTART.md) |
| Agents | Review one registered agent's owner and versions | 15 min | [Agent quickstart](agent-registry/QUICKSTART.md) |
| Coding | Check one developer's coding-agent route and identity | 20 min | [Coding quickstart](coding-agents/QUICKSTART.md) |
| Providers | Review one provider route and its credential references | 20 min | [Provider quickstart](external-providers/QUICKSTART.md) |
| Policies | Compare PII masking and blocking on one test service | 25 min | [Policy quickstart](policies-and-guardrails/QUICKSTART.md) |
| Skills | Create and try one small instruction skill | 20 min | [Skill quickstart](skills/QUICKSTART.md) |

If you did not run the core, start with [workspace preparation](../workshop_app/START_HERE.md#1-prepare-your-workspace), then use the selected task's prerequisites. Some tasks inspect an existing agent or provider route; their guides say what to arrange before starting.

## Optional extensions

| Topic | Longer material |
|---|---|
| [MCPs](mcp-servers/README.md) | `reference_queries.py`, `managed_mcp.py`, `function_calling.py` |
| [Agents](agent-registry/README.md) | `reference_queries.py`, `agent_framework.py`, `agent_evaluation.py` |
| [Coding](coding-agents/README.md) | `reference_queries.py`, `rate_limiting.py`, `usage_tracking_finops.py`, `openai_agents_sdk.py` |
| [Providers](external-providers/README.md) | `reference_queries.py`, `traffic_routing.py`, `fallbacks.py` |
| [Policies](policies-and-guardrails/README.md) | `reference_queries.py`, `guardrail_benchmark.py`, `apply_guardrails.py` |
| [Skills](skills/README.md) | `build_a_skill.py`, `example_skill.md`, `skills-collaboration-framework/` |

The five `reference_queries.py` notebooks import the same executable checks as the app through `_shared.py`. Their live checks start off and require explicit warehouse/catalog/schema inputs; SQL function creation also needs the separate write gate. Run only the notebook sections named by your guide. Longer labs may send more model requests, change endpoint configuration, create functions, or write files. Read each section before running it. Skills uses a dedicated lab rather than a `reference_queries.py` notebook.

App task definitions live in [accelerators.yaml](../workshop_app/config/accelerators.yaml). Record evidence in **Outcomes** and export it, or save notebook results and next actions if you use the route without the app.
