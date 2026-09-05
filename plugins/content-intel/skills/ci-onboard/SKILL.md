---
name: ci-onboard
description: One-time deep onboarding for a content-intel client — asks the six intake questions, backfills the last N posts through parallel ci-raw-worker agents, mines comments with ci-comment-miner, then synthesizes pillars, hooks, tones, voice, personas, audience insights, the baseline and a plain-language state-of-account brief as analysis raw notes ready for /wiki-ingest. Use when the vault has never been onboarded (client.json onboarded is false) or the user runs /ci-onboard.
model: opus
---

# ci-onboard

Turns a fresh content-intel vault into a working strategy vault. It backfills
the client's last N posts into raw notes, mines their comments, computes the
performance baseline with scripts, and then — inline, at opus — derives what
the account actually *is*: its pillars, the hook types and tones it really
uses, the client's voice, its audience personas, and a state-of-account brief
the client can read without a data background. Every output is a raw note
under `_raw/analysis/`; ci-onboard never writes the governed root. Runs once
per client; re-running requires `--force`.

**Trigger:** the `/ci-onboard` command, or a scheduled one-time task prompt.
Arguments: `--posts <N>` (default 100), `--force` (re-run on an already-
onboarded vault), `--dry-run` (honoured via Step 0's `CI_DRY_RUN` path).

## Step 0 — guards

Run `${CLAUDE_PLUGIN_ROOT}/references/guards.md` verbatim, in order, before
anything else. For this skill the gates checked in guard step 3 are **onboard**
and **transcription**; guard step 6 (budget reserve) applies and is expanded in
Phase B below. A stop at any guard step means nothing in this file runs.

## Preconditions (after the guards, before Phase A)

1. `gates.onboard == "ok"` — `degraded` proceeds with the caveat recorded in
   every note this run writes; `blocked` already stopped in guard step 3.
2. Capabilities freshness: read `_state/capabilities.json.verified_at`. If it
   is older than 7 days (or null), stop and print:

   ```
   Capabilities were last verified <date> (<n> days ago). Onboarding depends on
   pinned Composio slugs that may have changed. Run /ci-doctor, then re-run
   /ci-onboard.
   ```

3. Read `<vault>/_state/client.json`. If `onboarded` is `true` and `--force`
   was not passed, stop and print:

   ```
   This vault was already onboarded on <client.json.onboarded_at>. Re-running
   rewrites the onboarding analysis notes. Pass --force if that is what you
   want; for a weekly update run /ci-analyze instead.
   ```

   With `--force`, continue and say in the final summary which existing
   `_raw/analysis/<date>-*.md` files were overwritten.

## Phase A — client brief (inline, no Composio)

Ask the six questions in `references/intake-brief.md` **one message, six
numbered questions**, and wait. Never answer them on the client's behalf and
never guess a handle, an offer or a goal — an unanswered question becomes an
Open Question, not an assumption. Then:

- Merge the answers into `<vault>/_state/client.json` under the keys named in
  `intake-brief.md` (`goals`, `offer`, `audience_stated`, `no_go_topics`,
  `success_metric`, `posting_capacity`, `brief_captured_at`). Preserve every
  existing key; write with `json.dumps(..., indent=1)`.
- Write `<vault>/_raw/analysis/<today>-client-brief.md` — one analysis note
  with exactly one `## <Account title>` section, `category: account`, per the
  layout in `references/intake-brief.md`. `analysis_kind: onboard-brief`.

## Phase B — manifest and budget

1. Build the backfill manifest: the client's newest `--posts N` items across
   both platforms that do **not** already have a raw note. Discovery is one
   Composio list call per platform page (pinned slugs `ig_user_media`,
   `yt_playlist_items`; every field the workers will need in that one call —
   see `references/composio-conventions.md` batching rules). Write it to
   `<vault>/_state/work/onboard-manifest.json` as a list of rows shaped per
   `references/wave-plan.md`.
2. Reserve budget for the whole run (discovery + per-post insights, comments
   and transcription + the account snapshot):

   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/budget.py --reserve $((N * 4 + 20)) --vault <vault>
   ```

   On refusal print its `reason` verbatim and stop — do not start Wave 1 with a
   partial reservation.
3. Print the plan (N posts, chunk count, estimated calls) and start Wave 1
   without asking for confirmation; the reservation is the gate.

## Wave 1 — raw notes via ci-raw-worker

Fan out exactly as `${CLAUDE_PLUGIN_ROOT}/skills/ci-ingest/references/backfill-fanout.md`
specifies — that file owns chunk size (6 manifest rows), concurrency (4
workers), the ≤15-line manifest each worker returns, the `ingest_status:
partial` rule, and the 429 handling. ci-onboard adds only what
`references/wave-plan.md` states: the 15-minute cooldown on a 429 before
resuming the remaining chunks, and the requirement that a worker never
synthesizes pillars (Wave 3 owns pillar assignment).

## Barrier

Do not start Wave 2 until every Wave-1 chunk has returned. Then:

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/rollup.py --vault <vault>
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/validate_raw.py --vault <vault> --out
```

`validate_raw.py` exit 1 means violations: fix them by re-running the affected
worker chunk (never by hand-editing a raw note), then re-run both scripts. Exit
3 (`files_checked == 0`) means Wave 1 wrote nothing — stop and report.

## Wave 2 — audience slices via ci-comment-miner

Run only when the vault's raw notes carry ≥ 50 fetched comments in total (sum
`comments_fetched` from `_analytics/rollup.json`); below that, skip Wave 2, say
so, and let Wave 3 derive audience material from captions and the client brief
alone with `^[ambiguous]` markers. Otherwise split the raw post paths into ≤ 5
slices of ~20 notes (slicing rule in `references/wave-plan.md`) and dispatch one
`ci-comment-miner` per slice, in parallel, each writing
`<vault>/_raw/analysis/<today>-audience-<n>.md` (`analysis_kind:
audience-slice`). Miners count and quote; they never name a commenter and never
propose personas — Wave 3 does that from their counts.

## Wave 3 — synthesis (inline, opus, zero Composio calls)

Read `references/synthesis-playbook.md` in full first: it carries the evidence
rules (every claim cites `content_id`s, numbers only from scripts, pillars
inferred from what was posted rather than imposed, voice read from top captions
*and* transcripts), the analysis-note format, and the expected-atom-stem rule
that makes the `[[…]]` links in these notes resolve after promotion.

1. Baseline first — the later notes cite its numbers:

   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/baseline.py --vault <vault> --window all --write
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/baseline.py --vault <vault> --window all --md
   ```

   Wave 1 wrote its notes before any baseline existed, so every
   `engagement_index` / `views_index` / `baseline_version` is still null. Run
   the "Index backfill" snippet in `references/synthesis-playbook.md` to
   re-derive those keys from `_analytics/baseline.json` and re-render each
   note's `## Metrics` and `## Profile`, then:

   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/rollup.py --vault <vault>
   ```

2. Read `_analytics/rollup.json`, `_analytics/baseline.json`, the trailing-30d
   stats (`report_stats.py --vault <vault> --window-days 30 --out -`), the
   Wave-2 audience notes, and the full raw notes of the top 10 and bottom 10
   posts by `engagement_index`. That is the whole evidence base.
3. Compute the expected atom stem for every post once, with the snippet in
   `references/synthesis-playbook.md` ("Expected stems"), and keep the mapping
   in hand — every `[[<slug>/posts/…]]` link written below uses it verbatim.
4. Write these analysis notes to `<vault>/_raw/analysis/`, in this order,
   following the per-note recipes in `synthesis-playbook.md`:

   | file | analysis_kind | sections |
   |---|---|---|
   | `<date>-baseline.md` | onboard-baseline | one `## Baseline <date>`, `category: baseline` |
   | `<date>-pillars.md` | onboard-pillars | 3–5 `## <Pillar>`, `category: pillar` |
   | `<date>-hooks.md` | onboard-hooks | 14 `## <Hook>`, `category: hook` |
   | `<date>-tones.md` | onboard-tones | 8 `## <Tone>`, `category: tone` |
   | `<date>-voice-guide.md` | onboard-voice-guide | one `## Voice guide`, `category: voice-guide` |
   | `<date>-personas.md` | onboard-personas | 2–4 `## <Persona>`, `category: persona` |
   | `<date>-audience-insights.md` | onboard-audience-insights | one `##` per durable claim, `category: audience-insight` |
   | `<date>-state-of-account.md` | onboard-state-of-account | one `## State of the account — <date>`, `category: report` |

5. Re-review every rollup row whose `hook_type_confidence` or
   `tone_confidence` is < 0.7 against the taxonomies
   (`${CLAUDE_PLUGIN_ROOT}/references/hook-taxonomy.md`, `tone-taxonomy.md`)
   using the full raw note. Where the re-review changes a value, correct it in
   the raw frontmatter with the write-back snippet below (it carries
   `hook_type`/`tone` too); where it stays uncertain, leave it and list it in
   the state-of-account note's Open Questions.
6. Append every Open Question from the state-of-account note to
   `<vault>/hot.md` under `## Open Questions` as `- [ ] ` checkbox lines,
   append-only, never rewriting existing lines.

## Pillar write-back

Pillars only exist after Wave 3, so each raw post note must be given its
pillar and have its `## Profile` and `## Attribution (inferred)` sections
re-rendered. Write the assignment map to
`<vault>/_analytics/pillar-assign.json` (`{"<content_id>": "<Pillar>"}`, one
entry per post — a post with no pillar is omitted, not guessed), then run the
"Pillar write-back" snippet in `references/synthesis-playbook.md`. The body
change is **intended**: it is what makes `/wiki-ingest` author each post atom
with its pillar edge on the first pass. Finish with
`rollup.py` and `validate_raw.py --out` again.

## Finish

1. Set `onboarded: true` and `onboarded_at: <now ISO>` in
   `<vault>/_state/client.json` (preserve all other keys).
2. Print the state-of-account TL;DR (3–6 plain sentences), the pillar list with
   post counts, and the Open Questions as a numbered list.
3. Print the handoff, with the batch count computed as
   `ceil((raw post notes written + analysis notes written) / 40)`:

   ```
   Run /wiki-ingest <vault>
   ```

   followed by: `Expect ~<batches> batches of ≤40 notes, 2 checkpoints each
   (Checkpoint 1 is always human).`
4. Print the post-promotion step the user runs after the last batch promotes:

   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/reconcile.py --vault <vault>
   ```

   then `qmd update && qmd embed -c <qmd_collection>` per
   `${CLAUDE_PLUGIN_ROOT}/references/wiki-handoff.md`.
5. State the exact next step as the final line: `Next: run /wiki-ingest
   <vault>, approve each batch, then run reconcile.py as printed above, then
   ask a first question with /ci-ask.`

## Failure handling

| condition | response |
|---|---|
| a guard or precondition stops | print its message verbatim, write nothing |
| `budget.py --reserve` refuses | print `reason`, stop before Wave 1 |
| 429 on a platform in Wave 1 | pause 15 min once, resume remaining chunks; a second 429 defers that platform's remaining rows and the run continues with what exists |
| 401 anywhere | stop the whole run: "Composio auth expired — run `/mcp` to re-authorize, then re-run this skill." |
| a worker chunk returns nothing | re-dispatch that chunk once; still nothing → mark its rows deferred and continue |
| `validate_raw.py` exit 1 | re-run the offending chunk, never hand-edit; exit 3 → stop and report |
| Wave 2 comments < 50 | skip Wave 2, mark audience material `^[ambiguous]`, add an Open Question |
| fewer than 12 usable posts after Wave 1 | write the brief and baseline notes only, skip pillars/personas, and say the account needs more history before pillar inference is meaningful |
| staleness guard hit exit 2 | `stale_data: true` in every analysis note's frontmatter this run |

## References

| file | holds |
|---|---|
| `references/intake-brief.md` | the six intake questions, what each is for, the `client.json` keys they fill, and the exact `<date>-client-brief.md` layout |
| `references/wave-plan.md` | manifest row shape, chunking/concurrency, the barrier, comment-slice rule, the 429 cooldown, and what each agent may and may not do |
| `references/synthesis-playbook.md` | evidence rules, the expected-stem rule and snippet, the pillar write-back snippet, and a per-note recipe for all eight Wave-3 notes |
| `${CLAUDE_PLUGIN_ROOT}/references/guards.md` | the Step-0 preamble |
| `${CLAUDE_PLUGIN_ROOT}/references/raw-note-spec.md` | raw post and analysis-note shapes |
| `${CLAUDE_PLUGIN_ROOT}/references/composio-conventions.md` | slugs, batching, error taxonomy, call counting |
| `${CLAUDE_PLUGIN_ROOT}/references/wiki-handoff.md` | handoff text, batch expectations, reconcile, qmd refresh |
| `${CLAUDE_PLUGIN_ROOT}/references/hook-taxonomy.md`, `tone-taxonomy.md` | the closed 14/8 vocabularies and their decision tables |
| `${CLAUDE_PLUGIN_ROOT}/skills/ci-ingest/references/backfill-fanout.md` | the Wave-1 fan-out contract, reused unchanged |
