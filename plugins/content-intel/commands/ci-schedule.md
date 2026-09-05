---
description: "Set up five recurring scheduled tasks: one-time onboarding, daily refresh, weekly full ingest + analyze, bi-weekly calendar, quarterly doctor."
argument-hint: "none"
---

Print the five scheduled-task prompts from the plan with {{WS}} = current working directory and {{VAULT}} = config vault_path substituted:
1. One-time: run /ci-doctor --quick, then /ci-onboard
2. Daily 06:00: run /ci-ingest refresh
3. Weekly Mon 07:00: run /ci-ingest full, /wiki-ingest, /ci-analyze, /wiki-ingest again
4. Bi-weekly: run /ci-calendar --days 14, /wiki-ingest
5. Quarterly: run /ci-doctor --quick

Then offer to create these with the scheduled-tasks MCP (mcp__scheduled-tasks__create_scheduled_task) only if you confirm yes. If you decline, the prompts remain printed for manual setup or later scheduling.

Any extra context the user passed: $ARGUMENTS
