# Create and try one small skill

**Goal:** create a small reusable instruction skill in Genie Code and try its example in a fresh conversation. **Audience:** developer or analyst. **Target time:** 20 minutes after preparation. A skill supplies instructions; it does not grant permissions or create an access-control boundary.

## Before you start

The workshop app is optional. If you have not run the core, follow [workspace preparation](../../workshop_app/START_HERE.md#1-prepare-your-workspace), then use the prerequisites below. For the app route, [deploy and configure the app](../../workshop_app/START_HERE.md#4-deploy-and-open-the-app) first. App checks usually run as the app identity; notebook checks run as the notebook user. Arrange permissions for the identity you will use.

This task uses the workspace editor and Genie Code; no notebook compute, catalog, SQL warehouse, or business dataset is needed. You need access to Genie Code customizations and write permission in your own workspace home. Follow the [official skill format and locations](https://docs.databricks.com/aws/en/genie-code/skills). If **Customizations → Skills** is unavailable, check workspace feature availability before continuing.

## Steps

1. Open Genie Code, then **Customizations → Skills → New**. Choose a personal skill. Use the workspace editor to create `/Users/<username>/.assistant/skills/workshop-plain-summary/SKILL.md`, replacing `<username>` with your workspace username. This is a workspace file, not a path on notebook compute.
2. Save the following complete `SKILL.md` content. The folder name and frontmatter `name` must match:

```markdown
---
name: workshop-plain-summary
description: Summarize a workshop result as three short bullets covering the goal, evidence, and next action.
---

# Workshop plain summary

Use this skill when the user asks for a workshop plain summary.
Return exactly three bullets: Goal, Evidence, Next action.
Keep each bullet under 20 words. Do not run tools or change files.

Example input: A rate limit exists, but no blocked request has been observed.
Example response:
- Goal: Limit request throughput.
- Evidence: The service configuration contains a rate limit.
- Next action: Test enforcement with the service owner.
```

3. Refresh **Customizations → Skills** and confirm `workshop-plain-summary` appears. If it does not, check the folder name, `SKILL.md` filename, and YAML frontmatter. Custom skill folders are also supported; if your team uses one, add its supported location through Customizations and record that location.
4. Start a fresh Genie Code conversation. Ask: `Use workshop-plain-summary. A guardrail blocked the synthetic test prompt. Audit records have not appeared yet.`
5. Save the response. Check that it uses the three named bullets, stays within the requested length, and keeps missing audit evidence as a next action. If the client shows skill-loading information, save that as well. Similar response formatting alone is weak evidence of skill selection.
6. Open a fresh conversation with a second example and check the same rules. Record failures as a follow-up; one successful response does not establish general reliability.

**App route:** open **Skills** and follow **Build and place a minimal skill** then **Load and try the skill**. These are manual activities; mark completion only after observing the loaded skill and example response.

The longer `build_a_skill.py` notebook includes scaffolding, registry entries, an evaluation, and secret scanning. Treat it as an extension. Its file-writing cells can target the notebook compute filesystem; a successful write there does not establish that Genie Code discovered a workspace skill.

## If it does not work

- If skills settings are missing, ask the workspace administrator to check feature availability. Do not substitute a personal filesystem path and assume runtime discovery.
- If the skill appears but the example fails, shorten its instructions, start a new conversation, and retry. Keep both outputs so the failure remains visible.
- If the skill cannot access data, check the caller's actual data permissions. Skill text cannot add privileges.

## Cleanup

Keep the file for personal use, or remove only the `workshop-plain-summary` folder from its original location and refresh skills. Start a fresh conversation after removal. The model can still follow equivalent instructions typed directly; removal from skill discovery does not prevent that behavior.

## Save the result and stop

Record the service or asset name, time, identity, observed result, and any blocker. Save your evidence notes alongside the exported report. In the app, open **Outcomes** and mark **Done** only for outcomes the evidence supports. Use **Add to POC** for unresolved work. Export the POC document and outcomes JSON. Without the app, save a copy of the notebook output and those same notes.

This completes the tactical task. The other exercises in this folder are optional follow-up work. Their setup and run time are separate from this task.
