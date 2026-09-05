# Refresh procedure (`ci-ingest refresh`, also run inside `full`)

Refreshes metrics on **existing** raw posts that are due for their next
metrics snapshot — never discovers new posts (that's `full`'s discovery
step) and never touches transcripts, comments, or attribution.

## What "due" means

`content-intel.config.yaml ingest.refresh_slots_h: [24, 168, 720]`
documents the intended cadence in hours (24 = 1 day, 168 = 7 days, 720 = 30
days) but is **informational only** — the actual schedule is hard-coded in
`write_raw_post.py`/`refresh_raw.py` (`none`→`24h` slot at `published+1d`,
`24h`→`7d` slot at `published+7d`, `7d`→`30d` slot at `published+30d`), keyed
off each note's own `next_refresh_at` field. Do not read `refresh_slots_h` to
compute due dates — it exists for a human skimming the config, not for a
script.

## 1. List due posts

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/due_refresh.py --vault <vault_path>
```

Run with no `--limit` first, purely to size the budget reservation (guards.md
step 6): `reserve ≈ count(rows where platform == "instagram") +
ceil(count(rows where platform == "youtube") / 50)`. Then re-run with
`--limit` only if you need to cap the actual work done this invocation (the
default `ci-ingest refresh` run processes every due row returned — refresh
calls are cheap, one Execute per Instagram post and one batched Execute per
50 YouTube posts, so budget is the real constraint, not row count).

Each row: `{content_id, platform, rel, format, native_id, slot, due_at,
overdue_days, stale}`. `slot` is the bucket this refresh will reach
(`24h`/`7d`/`30d`) — it tells you nothing extra to fetch, it is informational
for the summary/log. `stale: true` (overdue > 7 days) is also just a summary
flag — process the row exactly the same as any other due row; do not skip
or defer it.

## 2. Fetch fresh metrics

**Instagram** — one `ig_media_insights` Execute per due row, `{media_id:
native_id, metric: "<pinned group for that row's format>"}` (same three
groups and mapping table as `platform-instagram.md` §4 — reuse it verbatim;
a story never appears here since `due_refresh.py` already excludes
`format == "story"` and `metrics_final` rows).

**YouTube** — batch every due YouTube row's `native_id` into groups of ≤50
and call `yt_video_details_batch` once per group (never per-video), then
split the single response back out per `content_id` using the mapping table
in `platform-youtube.md` §2 (`statistics.viewCount/likeCount/commentCount`
only — duration and title do not change on refresh, skip re-parsing them).

## 3. Write the refresh

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/refresh_raw.py --vault <vault_path> \
  --content-id <content_id> --metrics '<json of raw metric keys>' \
  --fetched-at <iso timestamp of the fetch above>
```

One call per `content_id` (this script has no batch mode). `--metrics` is
only the raw metric keys that changed this fetch (views/reach/likes/etc. —
whatever `by_name` produced); do not pass derived or freshness keys, the
script recomputes those itself. Do **not** pass `--force-body` — that flag
exists for other flows (a manual correction pass), not the routine
24h/7d/30d cadence; the script already rewrites the body on its own at the
`30d`/final transition.

- **7d refresh**: `refresh_raw.py` updates frontmatter only — the body (and
  therefore `body_sha256`) is untouched, so the eventual promoted post atom
  is **not** re-authored by this refresh. 7-day numbers live only in the raw
  note's frontmatter and in `_analytics/rollup.json` until the 30-day final.
- **30d refresh**: rewrites `## Metrics` and `## Profile` in the body and
  sets `metrics_final: true` — this changes `body_sha256`, so `/wiki-ingest`
  will see a revision and supersede the promoted post atom in place (log
  under "Source Revisions" per `CLAUDE.md` §6 — that log entry is
  wiki-pipeline's job during promotion, not `ci-ingest`'s).
- A row that `refresh_raw.py` reports `{"skipped": "metrics_final"}` for is
  a bug in the due list (it should have been excluded) — log it, don't retry.

## 4. Batch the call log

After all rows in this refresh pass are done, log once:

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/budget.py --vault <vault_path> \
  --log-call ci-ingest-instagram <ig_due_count>
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/budget.py --vault <vault_path> \
  --log-call ci-ingest-youtube <ceil(yt_due_count / 50)>
```

(Two calls, one per platform that actually had due rows this run — never one
`--log-call` per row.)

## Errors

Same error taxonomy as `composio-conventions.md`: a `429` on either platform
stops refreshing *that platform* for the rest of this pass — the un-refreshed
rows simply stay due (their `next_refresh_at` is untouched, so `due_refresh.py`
picks them up again next run without any special "deferred" bookkeeping
needed here). A `401` aborts the whole skill run per the standard rule.
