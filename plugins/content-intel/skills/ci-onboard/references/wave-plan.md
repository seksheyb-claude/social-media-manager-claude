# Wave plan — fan-out, barrier, slices

How ci-onboard schedules work across the three waves, what each agent is
handed, and what it may not do. Wave 1's mechanics belong to
`${CLAUDE_PLUGIN_ROOT}/skills/ci-ingest/references/backfill-fanout.md`; this
file states only what onboarding adds or overrides.

## Phase B — the manifest

`<vault>/_state/work/onboard-manifest.json` is a JSON list, newest first,
built from the two discovery calls (`ig_user_media`, `yt_playlist_items` —
one page each, every field the workers will need requested in that one call).
Skip any row whose `content_id` already has a raw note. One row:

```json
{
  "content_id": "ig-17895695668004550",
  "platform": "instagram",
  "native_id": "17895695668004550",
  "format": "reel",
  "published": "2026-08-20T14:03:00+00:00",
  "permalink": "https://instagram.com/reel/Cxxxxx/",
  "media_url": "https://…mp4",
  "caption": "…",
  "duration_sec": 42,
  "chunk": 3
}
```

`chunk` is assigned here, not by the workers: rows are dealt into chunks of 6
in published order so a chunk is metrically coherent and a lost chunk costs one
contiguous slice of history, not a scattered sample.

**Budget estimate.** `N * 4 + 20`: per post one insights call, one comments
call, up to one transcription call, one refetch allowance; plus discovery and
the weekly account snapshot. Reserve once, for the whole run, before Wave 1.

## Wave 1 — ci-raw-worker

- **Chunk size 6, concurrency 4** — from `backfill-fanout.md`, unchanged. At
  IG's ≈200 calls/hour this is the sustainable ceiling.
- Each worker is handed: its ≤6 manifest rows, the vault path, the pinned
  slugs and connected-account ids it needs from `_state/capabilities.json`,
  and the instruction to read `raw-note-spec.md`, `hook-taxonomy.md`,
  `tone-taxonomy.md` before writing anything.
- Each worker returns a **≤15-line manifest** — one line per row
  (`content_id | status | metrics_age | transcript_status | note path`) plus a
  final error line. Never the note bodies: the orchestrator reads notes from
  disk when it needs them, in Wave 3, for the 20 posts that matter.
- **Workers never assign `pillar`.** They write `pillar: null` and leave the
  `## Attribution (inferred)` line's pillar slot empty. Pillars do not exist
  until Wave 3 has seen the whole corpus; a per-chunk guess would invent 17
  pillars across 17 chunks.
- Workers write a note even on failure (`ingest_status: partial`,
  `ingest_errors` populated) so the corpus has no silent holes.

### The 429 cooldown (onboarding-only)

`composio-conventions.md` says a 429 defers the platform for the rest of the
run. Onboarding overrides that once, because a backfill is long enough for a
window to reset: on the first 429 for a platform, stop dispatching new chunks
for that platform, let in-flight workers finish, **wait 15 minutes**, then
resume the remaining chunks. This is a single scheduled pause, not a retry
loop. A second 429 for the same platform falls back to the standard rule —
defer the platform's remaining rows, report them as deferred, continue with
the other platform and with Wave 2/3 over whatever exists.

## Barrier

Nothing in Wave 2 or 3 starts until every dispatched chunk has returned or
been marked deferred. Then, in this order:

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/rollup.py --vault <vault>
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/validate_raw.py --vault <vault> --out
```

- `validate_raw.py` exit 0 → proceed.
- exit 1 → read the violations, re-dispatch the chunks that own the offending
  `content_id`s with the violation text attached, re-run both scripts. Two
  failed repairs on the same note → mark it deferred, exclude it from Wave 3's
  evidence base, and name it in the run summary. **Never hand-edit a raw
  note to satisfy the validator** — the note is a rendering of a payload, and
  an edit that the renderer would not produce breaks the next re-ingest.
- exit 3 (`files_checked == 0`) → Wave 1 produced nothing; stop and report.

The barrier is also where the run decides it is too thin to continue: fewer
than 12 posts with `ingest_status: ok` means pillar inference and personas are
not meaningful. Write the brief and the baseline note, skip pillars, hooks,
tones, personas and audience-insights, and say so plainly.

## Wave 2 — ci-comment-miner slices

**Precondition:** `sum(comments_fetched)` over `_analytics/rollup.json` ≥ 50.
Below that, skip the wave entirely — five miners over 30 comments produce five
confident-sounding notes about nothing.

**Slicing.** Order raw post paths by `published` descending; deal them
round-robin into `min(5, ceil(n_posts / 20))` slices. Round-robin rather than
contiguous, so each slice spans the whole history and no single miner sees
only one era of the account (a contiguous slice would make "the audience
changed in June" invisible to every miner and to their union).

Each miner is handed: its ~20 raw note paths, the slice number, the output
path `<vault>/_raw/analysis/<date>-audience-<n>.md`, and
`${CLAUDE_PLUGIN_ROOT}/references/raw-note-spec.md` for the analysis-note
shape. Frontmatter `analysis_kind: audience-slice`, `produced_by:
ci-comment-miner`.

**What a miner produces** — one `##` section per finding, `category:
audience-insight`, each carrying counts and `[[<slug>/posts/…]]` links to the
posts the finding came from:

- pain points, in the audience's own words, with a count of comments per point
- questions asked, grouped, with counts (these become content ideas later)
- objections and pushback
- a language bank: the audience's recurring phrasing, verbatim, with counts
- sentiment distribution across the slice
- recurring commenters as **roles** ("a returning viewer who asks logistics
  questions"), never as names or handles

**What a miner must not do:** name a commenter, infer a commenter's identity,
location, gender or age, propose personas (Wave 3 builds those from the union
of the slices), or state a number it did not count.

## Wave 3 — inline

No agents. The orchestrator does the synthesis itself at opus, because every
Wave-3 note depends on every other one — the pillars decide the exemplars the
hooks note cites, the voice guide quotes the posts the pillars named, and the
state-of-account note has to be consistent with all of them. Handing that to
parallel subagents would produce seven internally-consistent notes that
contradict each other. Zero Composio calls in this wave: everything it needs is
already on disk.

Recipes for the eight notes, the evidence rules, and the two write-back
snippets are in `synthesis-playbook.md`.
