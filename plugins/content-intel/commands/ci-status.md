---
description: "Print vault and workspace health: config, capabilities, staleness, budget, raw note counts."
argument-hint: "none"
---

Validate the workspace config against schema, check vault identity and capabilities gates, read the last ingest timestamp and staleness, report remaining Composio budget, and count raw notes per family by walking `_raw/instagram`, `_raw/youtube`, `_raw/account`, `_raw/analysis` (as `rollup.py` already does — content-intel does not read wiki-pipeline's `_state/source-ledger.jsonl`). Print one summary table showing: client slug / vault path / last ingest / data freshness / Composio calls this month / capabilities status (PASS/DEGRADED/FAIL) / raw notes queued (instagram / youtube / account / analysis). This command is read-only and runs whenever you want a quick health check.

Any extra context the user passed: $ARGUMENTS
