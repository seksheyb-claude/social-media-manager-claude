# `--backfill` fan-out

`ci-ingest full`'s own discovery step handles the ordinary case inline (a
handful of new posts since the last run). `--backfill` exists for the
catch-up case: more pending (undiscovered) posts than
`content-intel.config.yaml ingest.weekly_limit` (default 40) across both
platforms combined — e.g. the scheduled task missed several weeks. Use it
when either:

- the user passes `--backfill` explicitly, or
- discovery (§1/§2 of `platform-instagram.md`/`platform-youtube.md`) finds
  more new items than `weekly_limit` and the skill has not been given an
  explicit `--limit` that caps it back under that number.

This is a **different** fan-out from `ci-onboard`'s Wave 1 (the once-only
`--posts 100` historical pull) — different trigger, different manifest size
— but both reuse the exact same `agents/ci-raw-worker.md` agent and the
mechanics below. `ci-ingest --backfill` never fans out the refresh path
(`refresh-slots.md`) — refresh is always cheap enough to run inline.

## 1. Build the manifest

One row per pending post (both platforms mixed, newest-first, capped at
`--limit` if given): `{content_id, platform, media_id_or_video_id, format,
existing_transcript_source}` — `existing_transcript_source` is `null` for a
genuinely new post, or the current value when this is a retry of a
previously `partial` row. Split into chunks of **6 rows** each (the
`ci-raw-worker` agent's contract caps it there).

## 2. Reserve budget

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/budget.py --reserve <pending_posts * 3> --vault <vault_path>
```

`* 3` is the conservative per-post worst case: 1 insights call + 1 comments
call + 1 transcript call (Deepgram or caption download) — most posts need
fewer, but reserving the worst case avoids a mid-fan-out budget refusal. On
refusal, stop before dispatching any worker and print the reason (per
`guards.md` step 6).

## 3. Dispatch in waves of ≤4 concurrent workers

Take the chunked manifest (§1) in groups of 4 chunks (≤24 posts per wave).
For each chunk in the wave, dispatch one `ci-raw-worker` invocation with:

- `vault_path`
- the pinned Composio slugs + `connected_account_ids` from
  `_state/capabilities.json.composio`
- this chunk's ≤6-row manifest
- the run's `ingest_run_id`
- `dry_run` (per `dry-run.md` — propagates unchanged to every worker)

Wait for **all 4** dispatched workers in the wave to return before
dispatching the next wave. This caps sustained throughput near Instagram's
documented ≈200 calls/hour ceiling (4 concurrent workers × 6 posts × ~3
calls ≈ 72 calls per wave-round; a wave-round takes long enough in practice
that this stays well under the hourly ceiling without an explicit sleep).

## 4. Per-wave bookkeeping

Each worker returns the `ci-raw-worker.md` contract:
`{"posts": [{content_id, path, transcript_source, metrics, comments, error}],
"calls": N, "rate_limited": bool}`. After a wave finishes:

1. Sum `calls` across the wave's returns and log once:
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/budget.py --vault <vault_path> \
     --log-call ci-ingest-<instagram|youtube> <wave_total_calls_for_that_platform>
   ```
   (Log separately per platform if the wave mixed both — one `--log-call` per platform, never per row.)
2. Collect every row's `content_id`/`error` for the final summary (a
   non-null `error` means that row wrote `ingest_status: partial` — the raw
   note still exists, just incomplete).

## 5. 429 handling

If **any** worker in a wave returns `rate_limited: true`: do not dispatch any
further waves for that platform this run. Manifest rows for that platform not
yet dispatched are **not** written at all (no raw note exists for them yet —
they were never attempted, so there is nothing to mark `partial`); list them
in the final summary as `"deferred: N <platform> posts (rate limited),
picked up automatically next run"`. Rows for the other platform continue
dispatching normally (rate limits are per-platform).

## 6. After all waves

Continue with the single common tail exactly as the non-backfill `full`
path: `rollup.py`, `validate_raw.py`, update `_state/client.json`, append the
`_analytics/log.md` line, print the summary + handoff line. Do not run this
tail per-wave — once, after the last wave (or after the 429 stop above).
