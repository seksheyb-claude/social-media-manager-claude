---
name: ci-calendar
description: Build a data-grounded content calendar of brief atoms (pillar, hook, tone, format, timing, CTA, evidence) for the next N days from existing pillar/hook/tone/insight/recommendation atoms, rollup data, and the account's online-activity times. Read-only against Composio; writes one _raw/analysis calendar note. Use on demand or on the bi-weekly schedule.
model: opus
---

Builds the next content calendar as a set of `brief` atoms-in-waiting: reads
what the client's pillars/hooks/tones/insights/recommendations atoms already
establish, the raw performance rollup, the latest account snapshot's
audience-activity hours, and open client questions, then writes one
`_raw/analysis/<date>-calendar.md` note with one dated, cited brief per slot.
It never calls Composio, never writes an atom directly, and never produces
the creative asset itself — the client (or her team) still shoots the
content; posting stays manual in Phase 1.

**Trigger**: `/ci-calendar [--days N]` on demand, or the bi-weekly scheduled-
task prompt in `docs/SCHEDULED-TASKS.md`.

## Step 0 — guards

Run `references/guards.md` verbatim, in order, before anything below. Per
its gate table, `ci-calendar` checks no `gates.*` entry (reads only) and
skips the budget-reservation step entirely (it never calls
a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names)) — but it still needs `_state/capabilities.json` to
exist (guard step 3's missing-file rule applies to every skill except
`ci-init`/`ci-doctor`) and still runs the staleness check (step 5): a stale
banner does not block `ci-calendar`, it only sets `stale_data: true` in the
note's frontmatter and gets mentioned in the note's Summary.

## Procedure

### 1. Resolve inputs

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/ci_config.py calendar.days
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/ci_config.py calendar.posts_per_week
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/ci_config.py timezone
```

`days` = the `--days N` CLI argument if given, else `calendar.days` from
config. `posts_per_week` always comes from config (not a flag — the plan
gives no per-run override; if the user wants a different cadence they edit
`content-intel.config.yaml`). Keep `timezone` for step 5.

### 2. Rebuild the rollup

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/rollup.py --vault <vault_path>
```

Read the resulting `_analytics/rollup.json` — this is the trailing-window
source for platform mix, format mix, and the pillar's recent posts, per
`references/scheduling-rules.md` §§1–4.

### 3. Read the atoms

Prefer qmd, scoped to the vault's own collection, over direct file reads —
qmd surfaces the current, non-superseded set without you having to reason
about supersession yourself:

```
mcp__qmd__query collections=["<qmd_collection>"]
  lex="pillar hook tone recommendation calendar"
  vec="what should the next post be about, in what format, tone, and when"
  intent="calendar brief construction: topic, format, timing"
```

Read the **full atom file** for every path qmd returns (never answer from a
snippet) across `pillars`, `hooks`, `tones`, `insights`, `recommendations` —
per `references/query-recipes.md` recipe 5. If qmd is unavailable (not on
PATH, no MCP tool), fall back to direct reads:

```
Read <vault_path>/<slug>/pillars/*.md
Read <vault_path>/<slug>/hooks/*.md
Read <vault_path>/<slug>/tones/*.md
Read <vault_path>/<slug>/insights/*.md
Read <vault_path>/<slug>/recommendations/*.md
```

Also read directly (never via qmd — it's a root file, not an atom):

```
Read <vault_path>/hot.md
```

Keep the "## Open Questions" section in hand — anything the client still
needs to weigh in on before scheduling around it gets a caveat line in the
calendar note's Summary, not a silent assumption.

### 4. Read the latest account snapshot

```
Read <vault_path>/_raw/account/*.md   (take the most recent by filename date, per platform)
```

Pull `online_peak_hours` and `online_peak_days` (see `cilib.ACCOUNT_KEYS`)
for each platform the calendar will schedule against. If `_raw/account/` is
empty, use the generic-default fallback in `references/scheduling-rules.md`
§6 and say so.

### 5. Build the slot list

Apply `references/scheduling-rules.md` in order — §1 slot count, §2
platform split, §3 pillar rotation, §4 format mix, §5 hook+tone, §6 timing,
§7 recency check, §8 CTA. Every rule there is arithmetic/lookup, not model
judgment; do not deviate from its rotation/timing order for convenience.

For §7's recency check, run one more qmd query per candidate topic before
locking it in:

```
mcp__qmd__query collections=["<qmd_collection>"]
  lex="<the exact candidate pillar/topic words>"
  vec="has this topic or angle been posted recently"
  intent="recency check before scheduling a repeat topic"
```

(direct fallback: `Read <vault_path>/<slug>/posts/*.md` filenames/titles from
the last 14 days, filtered to the candidate pillar.)

### 6. Write the calendar note

```
_raw/analysis/<YYYY-MM-DD>-calendar.md
```

Frontmatter: `analysis_date: <today, YYYY-MM-DD>`, `client_slug`, `days`,
`posts_per_week`, `platforms_scheduled` (list), `stale_data` (bool, from
step 0's staleness result), `generated_by: ci-calendar`.

Body: an opening `## Summary` (not a brief section — plain prose, one atom
of category `report`-free context: total slots, platform split, date range,
one line stating content-intel never creates the creative asset and this is
not approval to post, plus any `stale_data`/open-questions/no-snapshot
caveats), followed by one `## <Brief title>` section per slot exactly as
shaped in `references/brief-template.md` — `category: brief`, `stem:
b-<date>-<slug>`, `edges:` (`exemplifies` → pillar/hook/tone atoms,
`derived_from` → insight/recommendation atoms when one exists), then
`**Summary**`, `**Hook Angle**`, `**Format And Timing**`, `**CTA**`,
`**Why Now**`, `**Status**` (always `proposed`).

Use `cilib.write_note`-equivalent shape by hand (this note is authored
directly, not via a script — there is no `write_calendar.py`; the model
composes the markdown following `brief-template.md` exactly).

### 7. Handoff

Print, verbatim:

```
Run /wiki-ingest <vault_path>
```

Then the calendar itself (every slot's title, format+timing line, and Why
Now, so the client can review before shooting). End with:

```
This is a brief, not approval to post. She shoots the creative; posting stays manual.
```

## Output format

Terminal summary: slot count, date range, platform split, any caveats
(stale data, missing account snapshot, open questions still unanswered),
the note path, then the handoff line and the "not approval to post" line
above.

## Failure handling

- **No pillar atoms exist yet** (onboarding hasn't run / `pillars/` empty):
  stop before writing any slot and print `No pillar atoms found — run
  /ci-onboard first, then /wiki-ingest, before building a calendar.` Do not
  invent pillars from raw posts yourself.
- **qmd unavailable**: fall back to direct file reads per step 3; note in
  the calendar's Summary that qmd wasn't used this run so results may miss
  atoms qmd's index would otherwise surface.
- **No account snapshot**: use the generic-default timing fallback (§6) and
  say so per slot; do not block on it.
- **Fewer real hooks/insights than slots need**: it is fine for a slot's
  `edges:` to omit a `derived_from` line and for Why Now to say plainly that
  no insight/recommendation backs this particular choice yet — never
  fabricate a citation to fill the shape.

## References

| file | holds |
|---|---|
| `references/scheduling-rules.md` | slot-count, platform-split, pillar-rotation, format-mix, hook/tone, timing, recency-check and CTA arithmetic/lookup rules — the only place cadence and rotation logic lives |
| `references/brief-template.md` | the literal per-slot markdown block (category/stem/edges + Summary/Hook Angle/Format And Timing/CTA/Why Now/Status), plus the rules for filling it in without inventing citations |
| `${CLAUDE_PLUGIN_ROOT}/references/guards.md` | Step-0 preamble every skill runs (config/vault-identity/capabilities/contract-drift/staleness) |
| `${CLAUDE_PLUGIN_ROOT}/references/query-recipes.md` | recipe 5 ("build my calendar") — the qmd read pattern this skill follows |
| `${CLAUDE_PLUGIN_ROOT}/references/wiki-handoff.md` | what `/wiki-ingest` does with this note and why the handoff line is verbatim |
| `${CLAUDE_PLUGIN_ROOT}/references/hook-taxonomy.md`, `tone-taxonomy.md` | the 14 hook / 8 tone values and their patterns, used when writing each slot's Hook Angle line |
