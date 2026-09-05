---
description: "Fetch Instagram/YouTube posts, stories, and account snapshots; derive metrics; produce raw notes."
argument-hint: "[full|refresh] [--since YYYY-MM-DD] [--limit N] [--backfill] [--dry-run]"
---

Invoke the ci-ingest skill to fetch new and updated content from Instagram and YouTube via Composio, compute engagement metrics, transcribe videos (Deepgram or captions), infer hooks/tones/pillars, and write raw note files. Use `full` to discover new content since last ingest, or `refresh` to update metrics on existing posts. Pass --limit to cap posts per platform; --since to override the ingest date; --backfill to fan out large batches to parallel workers; --dry-run to validate without API calls. After successful ingest, run /wiki-ingest to atomize the raw notes.

Any extra context the user passed: $ARGUMENTS
