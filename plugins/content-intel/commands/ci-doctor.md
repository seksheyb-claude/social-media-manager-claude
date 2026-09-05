---
description: Verify Composio API capabilities and pin Instagram/YouTube slugs.
argument-hint: [--quick]
---

Invoke the ci-doctor skill to discover and test Composio capabilities for the configured Instagram and YouTube accounts. This skill probes media endpoints, metrics, comments, stories, transcription (Deepgram), and YouTube analytics; records which fields are available; asks you to rate transcript quality; and generates a CAPABILITIES.md report. Use --quick to run ~8 checks instead of ~25. Run this after /ci-init and before /ci-ingest, or quarterly to detect capability changes.

Any extra context the user passed: $ARGUMENTS
