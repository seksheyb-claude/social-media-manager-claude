---
description: "Onboard a client: analyze up to 100 posts and generate pillars, hooks, tones, personas, baseline, and state-of-account brief."
argument-hint: "[--posts N] [--force]"
---

Invoke the ci-onboard skill to run a one-time deep analysis of the client's content history. This skill fetches up to N posts (default 100), mines comments, computes a performance baseline, and synthesizes pillars, hooks, tones, personas, and a state-of-account brief with open questions. It runs in waves: fetching raw notes, mining comments and baselines, then synthesizing analysis notes. After completion, run /wiki-ingest to atomize all notes, then /ci-analyze for the first weekly report. Use --force to re-run onboarding even if already complete.

Any extra context the user passed: $ARGUMENTS
