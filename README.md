# Databricks AI Governance Workshop

[**Start here: customer walkthrough**](workshop_app/START_HERE.md)

Run a two hour core workshop in your own Databricks workspace, on your own or with a team. Complete preparation first. The 120 minutes include the introduction, activities, results review, and a recovery buffer.

The core follows **Control → Choice → Cost**:

- **Control:** create one governed model service, review who can call it, test a guardrail, and inspect audit evidence.
- **Choice:** call that service through its Unity Catalog name, inspect recent traffic, and review model access.
- **Cost:** review available spend, configured rate limits, a prepared budget when in scope, and usage attribution.

Each activity explains its goal, prerequisites, numbered actions, expected result, recovery, and next step. Record what the evidence actually supports: reading a setting does not establish that a control blocked a request. Export confirmed outcomes and unfinished work at the end.

## Choose your route

| Route | Start here | What it needs |
|---|---|---|
| Guided app | [Customer walkthrough](workshop_app/START_HERE.md) | Deploy a React + FastAPI Databricks App using the included bundle |
| Notebook | [Notebook walkthrough](reference/README.md) | Open the full repository in a Databricks Git folder; no app deployment |

Both routes use the instructions in [steps.yaml](workshop_app/config/steps.yaml) and checks in [tests_registry.py](workshop_app/server/tests_registry.py). App checks normally run as the app's service principal; notebook checks run as the notebook identity. Keep those identities explicit when interpreting access results.

An administrator may need to enable features and grant access before you start. Follow the [preparation checklist](workshop_app/docs/PREREQUISITES.md). Model and preview availability can differ between accounts.

## Optional tactical tasks

After the core, choose one [15–30 minute quickstart](accelerators/README.md). Each quickstart has one goal and a clear stopping point. Longer notebooks and production examples remain optional extensions.

| Topic | Independent task |
|---|---|
| [MCPs](accelerators/mcp-servers/QUICKSTART.md) | Inspect an MCP service and evaluate a contextual policy's logic |
| [Agents](accelerators/agent-registry/QUICKSTART.md) | Inspect one registered agent's owner and versions |
| [Coding](accelerators/coding-agents/QUICKSTART.md) | Check a coding agent's route and developer attribution |
| [Providers](accelerators/external-providers/QUICKSTART.md) | Inspect one provider route and its secret references |
| [Policies](accelerators/policies-and-guardrails/QUICKSTART.md) | Compare mask and block responses |
| [Skills](accelerators/skills/QUICKSTART.md) | Create and try one personal Genie Code skill |

## Related material

- [App deployment and configuration](workshop_app/README.md)
- [Facilitator runbook](workshop_app/docs/FACILITATOR_RUNBOOK.md)
- [Refresh tasks and progress](workshop_app/docs/WORKSHOP_TODO.md)
- [Release checklist](workshop_app/docs/RELEASE_CHECKLIST.md) and [participant trial sheet](workshop_app/docs/PARTICIPANT_TRIAL.md)
- [API and setup reference](workshop_app/docs/APIS_AND_SETUP.md)
- [Intelligent AI FinOps](intelligent-ai-finops/README.md): a separate smart model-routing application with its own setup and demo mode. It is optional and outside the core workshop deployment.

## Repository layout

```text
workshop_app/          Guided app, configuration, customer walkthrough, and delivery docs
reference/             Core notebook and manual SQL/API reference
accelerators/          Six tactical quickstarts and optional deeper examples
intelligent-ai-finops/  Separate model-routing application
```

## Maintainers and help

Databricks Field Engineering maintains this content. Maintainers: Scott McKean (scott.mckean@databricks.com) and Tim Lortz (tim.lortz@databricks.com).

For questions or bugs, [open a GitHub issue](https://github.com/databricks-solutions/ai-governance/issues/new/choose). Databricks support does not cover this workshop; maintainers help on a best effort basis. Include the activity, error, and relevant configuration without credentials.

## License

© 2025 Databricks, Inc. All rights reserved. This repository uses the [Databricks License](https://databricks.com/db-license-source). Included third-party libraries retain their licenses. See [LICENSE.md](LICENSE.md), [NOTICE.md](NOTICE.md), and [DEPENDENCIES.md](DEPENDENCIES.md).
