---
name: ci-ingest
description: Fetches new and updated Instagram/YouTube content via Composio, computes engagement metrics, transcribes video, classifies hook/tone/CTA, and writes raw notes under _raw/. Two modes — full (discover + refresh) and refresh (metrics-only) — plus a weekly account snapshot. Never writes atoms.
model: sonnet
---

`ci-ingest` is the only skill that talks to Composio for ordinary day-to-day
content pull. It turns Instagram/YouTube API responses into the raw notes
`/wiki-ingest` later atomizes: one note per post/story under
`_raw/instagram/`/`_raw/youtube/`, one weekly account snapshot per platform
under `_raw/account/`. Every number in a raw note comes from a Composio
response or from `derive_metrics.derive` (called inside `write_raw_post.py`/
`refresh_raw.py`) — this skill never estimates a metric, and it never writes
anything under the vault's governed root.

## Trigger

`/ci-ingest full|refresh [--since YYYY-MM-DD] [--limit N] [--backfill] [--dry-run]`

`full` = discover new content since the last ingest, refresh due metrics, and
(weekly) write the account snapshot. `refresh` = metrics-only, no discovery,
no transcription, no account snapshot (this is the mode the daily scheduled
task uses). `--limit` overrides `content-intel.config.yaml
ingest.weekly_limit` (default 40, new posts per platform). `--since`
overrides `_state/client.json.last_ingest_at` as the discovery boundary.
`--backfill` and `--dry-run` are documented in their own reference files below.

## Step 0 — guards

Run every step of `${CLAUDE_PLUGIN_ROOT}/references/guards.md`, in order,
before anything below. This resolves `dry_run`, `vault_path`, `client_slug`,
checks vault identity, checks the `ingest` gate (and `transcription` if this
run will transcribe — `full` with no `--backfill`-deferred rate limit),
checks contract drift, checks staleness (banner only — `ci-ingest` never
refuses on staleness, it's the fix for staleness), and reserves budget.
**Budget estimate to pass to `--reserve`**:

- `full` (no `--backfill`): `(new_ig + new_yt) * 3 + ig_due_count +
  ceil(yt_due_count / 50) + 5` (the `+5` covers the weekly account-snapshot
  calls, only actually spent when this run is the weekly one — see step 6).
- `refresh`: `ig_due_count + ceil(yt_due_count / 50)`.
- `--backfill`: see `references/backfill-fanout.md` (its own reserve
  formula supersedes the `full` one above).

Get `ig_due_count`/`yt_due_count` cheaply by running
`due_refresh.py --vault <vault_path>` once before reserving (see
`references/refresh-slots.md` step 1); get `new_ig`/`new_yt` from the first
discovery list page's count vs. existing `_raw/*` filenames.

## Procedure — `full`

1. **Discover new Instagram media**: `references/platform-instagram.md` §1
   (`ig_user_media`, paginate to `--since`/`last_ingest_at` or `--limit`).
2. **Discover new YouTube uploads**: `references/platform-youtube.md` §0–§1
   (`yt_channel_stats` once, then `yt_playlist_items` paginated).
3. If the combined new-item count exceeds `ingest.weekly_limit` and
   `--backfill` was not already requested, switch to the fan-out path —
   `references/backfill-fanout.md` — for the rest of discovery processing,
   then skip to step 7. Otherwise continue inline below.
4. **Per new item, newest-first** (both platforms interleaved by
   `published`):
   a. Fetch metrics — `platform-instagram.md` §4 or `platform-youtube.md` §2
      (video details batch, ≤50 ids per call).
   b. Fetch one page of comments — `platform-instagram.md` §6 or
      `platform-youtube.md` §4.
   c. Fetch transcript — `references/transcription.md` (skip entirely for
      `image`/`carousel`; check the retry budget before re-attempting a prior
      `partial`).
   d. **Classify** `hook_type`/`hook_type_confidence` and
      `tone`/`tone_confidence`: compute the same candidate hook text
      `write_raw_post.py` would (transcript's first ~15 words, else the
      caption's first line ≤160 chars, else the title), then apply
      `${CLAUDE_PLUGIN_ROOT}/references/hook-taxonomy.md`'s decision table
      and `${CLAUDE_PLUGIN_ROOT}/references/tone-taxonomy.md`'s decision rule
      to it verbatim. Do **not** set `hook_line` in the payload —
      `write_raw_post.py` derives it identically; setting it here would just
      risk drift between the two computations.
   e. **Classify `cta_type`** (no dedicated taxonomy file — table below).
      Never set `pillar` — that is onboard/analyze synthesis, not ingest.
   f. **Render**: build the payload per
      `${CLAUDE_PLUGIN_ROOT}/references/raw-note-spec.md`'s "payload shape"
      and run:
      ```
      python3 ${CLAUDE_PLUGIN_ROOT}/scripts/write_raw_post.py --vault <vault_path> \
        --json '<payload>' --run-id <ingest_run_id>
      ```
      Write the note even when a step above errored (`ingest_status:
      partial`, `ingest_errors` populated) — never skip a row.
5. **Stories**: `platform-instagram.md` §5 (`ig_user_stories`, insights
   fetched immediately, no comments/transcript/classification step —
   stories carry no pillar/hook/tone attribution). Same render call as 4f.
6. **Weekly account snapshot** (only when this run is the scheduled weekly
   one — check `_state/client.json`'s content-intel-owned
   `last_account_snapshot_at.<platform>` field is absent or ≥7 days old; skip
   this step entirely otherwise, it is not a per-run action):
   - Instagram: `platform-instagram.md` §7. YouTube: `platform-youtube.md` §0
     (channel stats already fetched in step 2 — reuse it, no extra call).
   - Build the `cilib.ACCOUNT_KEYS`-shaped payload (per
     `${CLAUDE_PLUGIN_ROOT}/references/raw-note-spec.md`'s account-snapshot
     section) and write it via the exact `python3 -c` recipe at the end of
     `skills/ci-ingest/references/platform-youtube.md` (§6 — the same
     `cilib.write_note` primitive `write_raw_post.py` itself uses; no
     dedicated script exists for this note type).
   - Then update `client.json`'s `last_account_snapshot_at.<platform>` (same
     recipe as step 8's `last_ingest_at` update, different key).
7. **Refresh due posts** — `references/refresh-slots.md`, in full.
8. **Wrap-up** (always, every mode, every path including backfill/dry-run):
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/rollup.py --vault <vault_path>
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/validate_raw.py --vault <vault_path> --out
   ```
   If `validate_raw.py` reports `violation_count > 0`, include the
   violations in the summary (step 9) but do not block the handoff — a
   validation violation on freshly-written notes is a bug to report, not a
   reason to withhold notes that otherwise rendered.
   Update `_state/client.json.last_ingest_at`:
   ```
   python3 -c "
   import json, sys
   from pathlib import Path
   p = Path(sys.argv[1]) / '_state' / 'client.json'
   d = json.loads(p.read_text())
   d['last_ingest_at'] = sys.argv[2]
   p.write_text(json.dumps(d, indent=2))
   " '<vault_path>' '<now_iso>'
   ```
   Append one line to `_analytics/log.md` (create the file with a `# Log`
   header if absent):
   `- <iso timestamp> | <mode> | new=<N> refreshed=<N> stories=<N> calls=<N> deferred=<N> errors=<N> | run_id=<ingest_run_id>`

## Procedure — `refresh`

Steps 7 and 8 of `full` above, standalone: no discovery (steps 1–3), no
per-post transcript/classification (step 4b–4e), no stories (step 5), no
account snapshot (step 6). This is what the daily scheduled task invokes —
`references/refresh-slots.md` documents the whole thing.

## CTA classification (`cta_type`, `cta_written`, `cta_spoken`)

Scan caption and transcript text (independently — a post can have a written
CTA, a spoken one, both, or neither) for the first matching phrase, most
specific first:

| pattern (case-insensitive) | `cta_type` |
|---|---|
| "subscribe", "turn on notifications" | `subscribe` |
| "comment below", "let me know in the comments", "drop a ⟨emoji/word⟩", "tell me in the comments" | `comment` |
| "save this", "bookmark this" | `save` |
| "share this", "send this to", "tag someone" | `share` |
| "link in bio", "linktr.ee", "shop now", "swipe up" | `link` |
| "dm me", "message me", "send me a dm" | `dm` |
| "follow for", "follow along", "hit follow", "follow @" | `follow` |
| "watch part 2", "full video", "link to the next video" | `watch_next` |
| an imperative call to action exists but matches none of the above | `other` |
| no call to action found in either caption or transcript | `none` (default) |

`cta_written` = the literal matched substring from the caption (`null` if the
match was only in the transcript); `cta_spoken` = the literal matched
substring from the transcript (`null` if the match was only in the caption).
No confidence field exists for CTA in `cilib.MACHINE_KEYS` — do not invent one
in the payload.

## `--backfill`

See `${CLAUDE_PLUGIN_ROOT}/skills/ci-ingest/references/backfill-fanout.md` —
chunks the pending manifest into groups of 6, dispatches ≤4 concurrent
`agents/ci-raw-worker.md` invocations per wave, pauses on `429`.

## `--dry-run`

See `${CLAUDE_PLUGIN_ROOT}/skills/ci-ingest/references/dry-run.md` — every
Composio call becomes a `dryrun_fixture.py` call; zero
a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names) invocations for the whole run.

## Output format

Print, at the end of every mode/path, a summary block:

```
ci-ingest <mode> complete (run <ingest_run_id>)
  new posts: <N ig> instagram, <N yt> youtube
  stories: <N>
  refreshed: <N ig> instagram, <N yt> youtube (<N> at 30d final)
  transcripts: <N ok> ok, <N low_confidence>, <N missing>
  comments fetched: <N posts>, <N total>
  account snapshot: <written|skipped (not due)>
  deferred (rate limited): <N ig>, <N yt>
  partial (see ingest_errors): <content_id list, or "none">
  validate_raw: <clean|N violations — see _analytics/validate_raw.json>
  composio calls this run: <N> (month-to-date: <N>/<cap>)
```

Then, verbatim, per `${CLAUDE_PLUGIN_ROOT}/references/wiki-handoff.md`:

```
Run /wiki-ingest <vault_path>
```

## Failure handling

| condition | response |
|---|---|
| `401` on either platform | stop the whole run immediately; print "Composio auth expired — run `/mcp` to re-authorize, then re-run this skill." Do not retry, do not write partial notes for in-flight rows beyond what's already rendered. |
| `403` on a single metric/field | null that field, continue the row (composio-conventions.md scope-missing rule). |
| `429` | stop calling *that platform* for the rest of the run; remaining planned rows for it are `deferred` (full/refresh) or handled per `backfill-fanout.md` §5 (backfill); the other platform continues. |
| `400` unsupported metric | drop the offending metric name, retry the same group once without it (see `platform-instagram.md` §4). |
| expired `media_url` | refetch once (single-item get), retry the download once, else `ingest_status: partial`. |
| Deepgram/caption transcript failure | `references/transcription.md`'s retry-budget (max 2 attempts, tracked via `ingest_errors`). |
| `budget.py --reserve` refuses | stop before any Composio call; print the reason plus "Composio budget is nearly exhausted this cycle; wait for reset or raise composio_monthly_cap in content-intel.config.yaml." |
| `validate_raw.py` reports violations | report in the summary; do not withhold the handoff line. |
| staleness banner (guards.md step 5, exit 2) | print the banner; continue (this skill is the fix for staleness) — but this cannot happen on a fresh `full` run that itself just ingested, only on a `refresh`-only invocation with a very old prior full ingest. |

## References

| file | holds |
|---|---|
| `${CLAUDE_PLUGIN_ROOT}/references/guards.md` | Step-0 preamble every `ci-*` skill runs (dry-run flag, config, vault identity, capabilities gate, contract drift, staleness, budget reserve) |
| `${CLAUDE_PLUGIN_ROOT}/references/composio-conventions.md` | meta-tool usage, slug pinning shape, batching rules, error taxonomy, call counting |
| `${CLAUDE_PLUGIN_ROOT}/references/raw-note-spec.md` | exact frontmatter/body shape `write_raw_post.py`/`refresh_raw.py` render; the payload JSON shape |
| `${CLAUDE_PLUGIN_ROOT}/references/hook-taxonomy.md` | 14-value hook_type vocabulary + decision table + confidence rule |
| `${CLAUDE_PLUGIN_ROOT}/references/tone-taxonomy.md` | 8-value tone vocabulary + decision rule + confidence rule |
| `${CLAUDE_PLUGIN_ROOT}/references/wiki-handoff.md` | the exact handoff line, what `/wiki-ingest` does with these notes, `reconcile.py` (not run by `ci-ingest` — onboard's job) |
| `skills/ci-ingest/references/platform-instagram.md` | IG media/insights/comments/user-insights → payload field mapping, ms→s conversion, format mapping |
| `skills/ci-ingest/references/platform-youtube.md` | YT playlist/video-details/comment-threads → payload field mapping, ISO 8601 duration parsing, format mapping |
| `skills/ci-ingest/references/transcription.md` | YouTube captions (track selection, VTT parsing) and Instagram Deepgram procedures; retry budget |
| `skills/ci-ingest/references/refresh-slots.md` | `due_refresh.py`/`refresh_raw.py` procedure, 7d-vs-30d body behavior |
| `skills/ci-ingest/references/backfill-fanout.md` | `--backfill` chunking, wave dispatch, 429 pause |
| `skills/ci-ingest/references/dry-run.md` | `CI_DRY_RUN` substitution rule, fixture coverage, zero-call guarantee |

Next step is always the line this skill just printed:
**`Run /wiki-ingest <vault>`.**
