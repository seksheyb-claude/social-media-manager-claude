---
description: Query the vault and answer a question about content performance, audience, or strategy.
argument-hint: <question>
---

Read the vault's atoms using the wiki-pipeline qmd MCP. This command picks a query recipe from references/query-recipes.md that matches your question (e.g., "which format gets more comments?", "what should I build next?", "which tone works best?"), composes lexical and vector sub-queries, and invokes the wiki-query skill. The answer cites every atom it uses, never synthesizes data that doesn't exist yet, and points you to /ci-analyze or /ci-onboard if analysis for your question hasn't run.

If your question doesn't fit the five core recipes (format, audience, tone, what's next, calendar), this command treats it as a generic ad-hoc query: restate it as keywords + natural language, search qmd scoped to the vault, read the atoms that surface, and answer only from what's there with full citations.

Any extra context the user passed: $ARGUMENTS
