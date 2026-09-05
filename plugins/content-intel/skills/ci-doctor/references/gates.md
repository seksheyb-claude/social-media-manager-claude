# Gate computation — finding → gate → effect

`_state/capabilities.json.gates` has exactly six keys: `ingest, onboard,
analyze, transcription, publish, inbox`, each `ok | degraded | blocked |
not_verified`. This table is the single source of truth for turning
`checklist.md`'s raw findings into those six values — do not improvise a
mapping inline in `SKILL.md`. Apply rows top-to-bottom; a later row can only
make a gate *worse* (ok → degraded → blocked), never better — if two rows
both touch `ingest`, the more severe wins. `not_verified` is reserved for
gates nothing this run attempted to check (never downgraded to it — a gate
starts at `not_verified` before any relevant row runs, and every row that
touches it moves it to ok/degraded/blocked; it only survives at
`not_verified` when the whole capability was skipped by design, e.g. DMs
with consent declined).

## Global stops (checked first — override everything below)

| finding | gates set | value | effect |
|---|---|---|---|
| Composio MCP unreachable (no a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names) tools this session) | `ingest, onboard, transcription, publish, inbox` | `blocked` | Every skill whose Step-0 checks one of these gates refuses at guards.md §3. `analyze` is **not** touched here — it has no Composio dependency (see its own row below). |
| Composio `401` on any call during this run | same five gates | `blocked` | Same as above; doctor stops immediately on the first 401 (composio-conventions.md error taxonomy) and writes whatever partial findings it already has. |
| Vault contract missing, invalid, or drifted (guards.md §4 reports drift, or `_state/contract.json` has no `fingerprint`) | **all six gates** | `blocked` | Every `ci-*` skill's own Step-0 §4 stops before reaching its body — this is the one finding that blocks `analyze` too, since §4 runs for every skill including `ci-analyze`. |

## Instagram

| finding | gates affected | value | effect |
|---|---|---|---|
| Row 13 identity mismatch (connected account ≠ configured handle) | `ingest, onboard, publish, inbox` | `blocked` | IG-side ingest/onboard cannot trust any data fetched from the wrong account; publish would post to the wrong account; DMs would read the wrong inbox. |
| Row 13 identity mismatch, but YouTube (rows 29–34) all pass | `transcription` | `degraded` | IG Reel transcripts (Deepgram) are unavailable this cycle, but YouTube captions still work — mixed coverage, not a full block. |
| Row 13 identity mismatch **and** YouTube also fails | `transcription` | `blocked` | Neither transcript source works. |
| Row 13 passes, rows 15/17 (`core` insights) both succeed | `ingest` | `ok` (unless downgraded by a later row) | Baseline IG metrics are trustworthy. |
| Rows 15–18 drop ≥1 metric after a 400 (see `metric-candidates.md`) | `ingest` | `degraded` (from `ok`) | The dropped metric(s) will be `null` in every raw note of that product type going forward — `ci-ingest` must annotate this per guards.md §3's degraded-annotation rule. |
| Row 20 (`comments_ok`) fails (403/other) | `ingest, onboard` | `degraded` | Raw notes will have `comments_fetched: 0`, `comment_rate: null`; `ci-onboard`'s Wave 2 comment-mining has nothing to mine. |
| Row 22 (`stories_ok`) fails, or no stories slug found at all | `ingest` | `degraded` | Only the stories sub-feature is affected — `ci-ingest`'s daily story capture is skipped this cycle; posts/reels ingest is unaffected. Do **not** blanket-block `ingest` for a stories-only failure. |
| Row 19 (`user_insights_ok`) fails | `onboard` | `degraded` | The weekly account-snapshot step (`ci-ingest`, feeding `ci-onboard`'s baseline wave) loses reach/accounts_engaged; baseline can still run on media-level metrics alone. |

## Transcription (Deepgram + YouTube captions)

| finding | gates affected | value | effect |
|---|---|---|---|
| Row 23 Deepgram `can_transcribe: true`, user rates transcript `good` or `usable` | `transcription` | `ok` | IG Reel transcription trusted at face value. |
| Row 23 succeeds but user rates the transcript `poor` | `transcription` | `degraded` | Deepgram is reachable but output quality is suspect — `ci-ingest`/`ci-onboard` should still transcribe (no better option exists) but downstream hook_line/voice-guide synthesis should treat Deepgram-sourced transcripts as lower-trust; record `user_reported.transcript_quality: "poor"` so `ci-onboard`'s voice-guide step can flag it. |
| Row 23 fails outright (error, or skipped because row 14 found a non-video `media_url`) | `transcription` | `degraded` if YouTube captions (rows 32–33) work, else `blocked` | Mixed vs. no transcript coverage, same logic as the IG-identity-mismatch row above. |
| Row 32 `captions_list_ok: true`, row 33 `captions_download_ok: false` (expected 403 on some videos, per plan item 3) | `transcription` | `degraded` (unless already `blocked` above) | Those specific videos get `transcript_source: none` at ingest — not every YouTube video will have a downloadable transcript; this is normal, not a broken integration. |
| Both Deepgram and YouTube captions fail | `transcription` | `blocked` | No transcript source at all — `ci-ingest`/`ci-onboard` will produce `transcript_status: missing` for every item; hook_line falls back to caption-derived text (per raw-note-spec.md's `hook_line_source` fallback chain). |

## Publish (Phase 2 — schema only, never called)

| finding | gates affected | value | effect |
|---|---|---|---|
| Row 6 discovery found a create+publish slug pair, row 26 schema names a media/container input | `publish` | `ok` | Recorded as "available for future use" — **not** call-verified; Phase 1 never calls it. |
| Row 6 discovery found only one of the two slugs, or row 26's schema is missing an obvious media-URL field | `publish` | `degraded` | Publishing will likely need a second Composio search/adjustment before Phase 2 work starts; not blocking anything today. |
| Row 6 discovery found no publish-shaped slug at all | `publish` | `blocked` | No path to Phase 2 publishing without re-checking Composio's IG toolkit later. |

## Inbox / DMs (optional, consent-gated)

| finding | gates affected | value | effect |
|---|---|---|---|
| User declines consent at row 27 | `inbox` | `not_verified` | No attempt was made, by the user's choice — not a failure. Re-run `/ci-doctor` (full) later if the user changes their mind. |
| Row 28 succeeds (consent given) | `inbox` | `ok` | Thread-count-only access confirmed; still no Phase-1 feature uses this. |
| Row 28 fails (403/401/other, consent was given) | `inbox` | `blocked` | Scope or permission problem on the connected account. |

## Analyze (vault-dependent, not Composio-dependent)

| finding | gates affected | value | effect |
|---|---|---|---|
| Row 35 (vault initialized) and row 36 (contract pinned) both pass, and neither Global Stop above fired | `analyze` | `ok` | `ci-analyze` never calls Composio — its only real dependency is a valid, un-drifted contract to eventually atomize into (checked by every skill's own guards.md §4, restated here for the record). |
| Row 35 or 36 fails, and the Global Stop above didn't already cover it (e.g. vault path exists but `_state/` is missing/corrupt in a way §4 didn't already catch) | `analyze` | `blocked` | `ci-analyze` would write analysis raw notes with nowhere valid to eventually promote them. |

## Not a gate at all

- **qmd availability** (row 38): recorded at `vault.qmd_available` and, if
  false, surfaced as a `warning`-severity `issues` entry — it affects
  `/ci-ask` and `/wiki-query`'s freshness, not any of the six gates, and
  never blocks a `ci-*` skill's Step-0.
- **`user_reported.composio_plan` / `deepgram_balance`**: informational only.
  A low reported Deepgram balance is worth a `warning` issue (e.g.
  `"Deepgram balance reported low (<10 min) — transcription may fail
  mid-run before the next /ci-doctor"`) but never changes a gate value by
  itself — only an actual failed call (row 23) does that.

## Worked example

Composio reachable; IG identity matches; rows 15/17 core insights pass; row
18 drops `follows` on one feed post after a 400-retry (rare permission-tier
gap); comments pass; stories pass; Deepgram transcribes and the user rates
it "usable"; YouTube rows 29–34 all pass; publish schema found and complete;
DM consent declined; vault contract pinned and un-drifted:

```json
{
  "ingest": "degraded",
  "onboard": "ok",
  "analyze": "ok",
  "transcription": "ok",
  "publish": "ok",
  "inbox": "not_verified"
}
```

(`ingest` is `degraded`, not `ok`, solely because of the one dropped
`follows` metric — everything else that touches `ingest` passed.)
