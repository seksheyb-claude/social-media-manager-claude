---
name: ci-analyze
description: Weekly content analysis for one content-intel client. Applies last week's ticked attribution confirmations to the raw notes, computes the week's stats with report_stats.py, runs up to two conditional deep-dives, and writes the week's report, insights and recommendations analysis notes for /wiki-ingest. Reads only local files — zero Composio calls.
model: opus
---

# ci-analyze

Turn one week of already-ingested raw notes into three `_raw/analysis/` notes a
human can act on: a **report** (what happened, hook correlation, what she must
tick and type in), **insights** (dated findings, one atom each) and
**recommendations** (what to build next). Every number comes from
`report_stats.py`; the model writes prose, never arithmetic. The skill also
closes last week's loop by applying the attribution checkboxes the client
ticked in the previous weekly report atom. It never calls Composio, never
writes into the governed root, and ends by handing off to `/wiki-ingest`.

**Trigger:** `/ci-analyze [--week YYYY-Www]`, the Monday scheduled task, or a
user asking for the weekly content report / "how did last week do".

Throughout: `<P>` = `${CLAUDE_PLUGIN_ROOT}/scripts`, `<vault>` =
`content-intel.config.yaml.vault_path`, `<slug>` = `client_slug`.

## Step 0 — guards

Run `references/guards.md` steps 0–5 verbatim. Gate checked: **analyze**.
**Skip step 6 (budget): this skill makes zero Composio calls** — if you ever
find yourself about to call an a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names) tool, that is a bug; stop.

Two ci-analyze-specific rules on top of the shared staleness step:

```
python3 <P>/staleness.py --vault <vault> --max-days 21
```

- exit 2 here (>21 days): **refuse**. Print the banner verbatim, then
  "Refusing to analyze data older than 21 days — run /ci-ingest full first."
  and stop.
- exit 2 only at `--max-days 10` (the shared step): continue, print the
  banner, and set `stale_data: true` in the frontmatter of all three notes
  this run writes.

## Step 1 — resolve the target week

```
python3 -c "
import sys,datetime as dt; sys.path.insert(0,'<P>'); import cilib
n=cilib.now_dt().date(); off=7 if n.weekday()<=1 else 0
print(cilib.iso_week(cilib.parse_dt((n-dt.timedelta(days=off)).isoformat())))
"
```

A Monday/Tuesday run reports the completed previous week; any other day
reports the current week. `--week YYYY-Www` from `$ARGUMENTS` overrides.

## Step 2 — apply last week's confirmations

Find the newest promoted weekly report atom:

```
ls -1 <vault>/<slug>/reports/*-weekly.md 2>/dev/null | sort | tail -1
```

If none exists, fall back to the newest `<vault>/_raw/analysis/*-report.md`
(the report was written but not yet atomized) and say so in the summary. If
neither exists, skip to Step 3 — this is the first analysis run.

Read that file, then run the **APPLY SNIPPET** from
`references/confirmation-format.md` verbatim as `python3 -c "…"` with
arguments `<vault> <slug> <report_path> <this_week>`. It parses the
`## Attribution To Confirm` block, validates every `pillar=` against the
vault's pillar atoms, `hook=` against `cilib.HOOK_TYPES` and `tone=` against
`cilib.TONES`, honours the `- [x] ALL` box, writes `pillar` / `hook_type` /
`tone` / `attribution: confirmed` / `attribution_confirmed_at` into the raw
frontmatter, and rewrites `## Attribution (inferred)` to `## Attribution` with
`^[extracted]` markers. That body change is intended: `/wiki-ingest` sees it
and supersedes the post atom in place as `lifecycle: verified`.

Then confirm the edited notes still validate:

```
python3 <P>/validate_raw.py --vault <vault>
```

Report the snippet's `invalid` / `unknown_content_ids` rows in Step 6's
`## Flags` — never silently drop a tick the client made.

## Step 3 — compute the week's numbers

```
python3 <P>/report_stats.py --vault <vault> --week <week> --min-n 3
```

Writes `<vault>/_analytics/stats/<week>.json` and prints the same JSON. This
is the **only** source of numbers for the three notes; copy tables from it
verbatim (`references/analysis-playbook.md` says which key feeds which
section, and how to read `low_confidence` / `n`). If `posts_in_period` is 0,
write only the report note (with `## What Happened` saying no posts published
and `## Attribution To Confirm` carrying the still-pending backlog) and skip
insights/recommendations.

## Step 4 — deep-dive conditions (at most two, both optional)

```
python3 -c "
import sys,json; sys.path.insert(0,'<P>'); import cilib
s=json.load(open('<vault>/_analytics/stats/<week>.json'))
st,en=cilib.parse_dt(s['period']['start']),cilib.parse_dt(s['period']['end'])
rows=[r for r in cilib.load_raw_posts('<vault>') if r.get('published') and st<=cilib.parse_dt(r['published'])<en]
tot=sum(int(r.get('comments') or 0) for r in rows)
top=(s['top_bottom']['top_engagement_index'] or [None])[0]
by={r['content_id']:r for r in rows}
o=by.get(top['content_id']) if top else None
cilib.jprint({'comments_total':tot,'run_comment_miner':tot>=30,'outlier':top,
 'outlier_transcript':(o or {}).get('transcript_status'),
 'run_deep_dive':bool(o and o.get('transcript_status')=='ok'),
 'period_paths':[r['_rel'] for r in rows]})
"
```

- **A — `run_comment_miner: true`** (the week's posts hold ≥30 comments):
  Task tool, `subagent_type: ci-comment-miner`, prompt = the `period_paths`
  list plus "slice: <week>; write
  `_raw/analysis/<week>-audience.md`, analysis_kind `audience-slice`". One
  worker only (this is a week, not an onboarding backfill).
- **B — `run_deep_dive: true`** (the top engagement-index outlier has an `ok`
  transcript): Task tool, `subagent_type: ci-deep-dive`, prompt = one question
  ("why did `<content_id>` outperform its format baseline this week?") plus the
  outlier's raw path and ≤7 comparable raw paths from `period_paths`. It is
  read-only; fold its ≤400-word answer into `## Drill-Ins` and cite it.

Neither condition met → skip both, note it in `## Flags`. Never run a
deep-dive to "get more material" when the condition is false.

## Step 5 — write the three analysis notes

Follow `references/report-template.md` for exact frontmatter and section
skeletons, and `references/analysis-playbook.md` for min-n, confidence labels,
title phrasing and voice. All three go in `<vault>/_raw/analysis/`, one `##`
section per future atom, no heading deeper than `##`, every claim ending
`^[extracted]` / `^[inferred]` / `^[ambiguous]`.

1. `<week>-report.md` — `analysis_kind: weekly-report`, one `category: report`
   section titled `Weekly report — <week>`, sections in this order: Summary,
   What Happened, **Hook Analysis** (the `hook_type` × save/share/conversion
   correlation, stated before any other cut), Drill-Ins, Pillar Mix,
   Attribution To Confirm, Manual Entry, Flags, Actions (exactly three).
2. `<week>-insights.md` — `analysis_kind: weekly-insights`, one
   `category: insight` section per finding, section title = the finding with
   its period in it, `**Finding**` / `**Evidence**` (table + `[[<slug>/posts/…]]`
   links) / `**Caveats**` naming n.
3. `<week>-recommendations.md` — `analysis_kind: weekly-recommendations`, one
   `category: recommendation` section per recommendation, each with
   `**Evidence**` (linking an insight section or post atoms),
   `**Expected result**` naming one metric, `**Next step**`, `**Status**:
   proposed`.

Generate next week's checkbox block per `references/confirmation-format.md`
(every post still `attribution != confirmed`, newest first, plus the `- [ ] ALL`
box) into `## Attribution To Confirm`.

## Step 6 — flags, state, handoff

`## Flags` must carry, each with its number from Step 3's JSON:
`data_quality.transcript_low_confidence` and `transcript_missing`,
`staleness_days`, the confirmation queue:

```
python3 -c "
import sys; sys.path.insert(0,'<P>'); import cilib
rows=[r for r in cilib.load_raw_posts('<vault>') if (r.get('attribution') or 'inferred')!='confirmed']
now=cilib.now_dt(); ages=sorted((now-cilib.parse_dt(r['published'])).days for r in rows if r.get('published'))
cilib.jprint({'pending':len(rows),'oldest_days':ages[-1] if ages else None,
 'median_days':ages[len(ages)//2] if ages else None})
"
```

plus any invalid/unknown confirmation rows from Step 2 and any degraded gate
from Step 0. Then stamp state:

```
python3 -c "
import json,sys,pathlib; sys.path.insert(0,'<P>'); import cilib
p=pathlib.Path('<vault>/_state/client.json'); d=json.loads(p.read_text())
d['last_analyze_at']=cilib.now_iso(); p.write_text(json.dumps(d,indent=1)+chr(10))
print(d['last_analyze_at'])
"
```

## Output format

Print, in this order: the week id and post count; one-line TL;DR; the hook
finding in one sentence; the three actions; the count of attribution lines
awaiting a tick; any flags. Then, verbatim (`references/wiki-handoff.md`):

```
Run /wiki-ingest <vault>
```

and the exact next step: "Then open `<slug>/reports/<week>-weekly.md` in
Obsidian, tick the attribution lines and fill in the YouTube numbers under
Manual Entry — next week's `/ci-analyze` reads your ticks."

## Failure handling

| situation | do |
|---|---|
| guard stop (config, identity, gate blocked, drift) | print that step's exact message, write nothing |
| staleness >21d | refuse per Step 0; no notes written |
| `report_stats.py` non-zero / no raw posts | print stderr, stop; suggest `/ci-ingest full` |
| no previous report atom | skip Step 2, say "first analysis run — nothing to confirm yet" |
| a ticked line fails validation | leave that raw note untouched, list it under `## Flags` with the invalid value, continue |
| subagent fails or times out | continue without it; `## Drill-Ins` says the deep-dive did not run and why |
| `posts_in_period == 0` | report note only, per Step 3 |
| `validate_raw.py` violations after Step 2 | stop before writing notes; print violations (a confirmation corrupted a raw note) |

## References

| file | holds |
|---|---|
| `references/analysis-playbook.md` | min-n 3, the 7d-snapshot rule, confidence labels, which stats key feeds which section, how to title findings so qmd retrieves them, the client/operator voice split |
| `references/report-template.md` | exact frontmatter + section skeletons for the report, insights and recommendations notes |
| `references/confirmation-format.md` | the checkbox grammar, validation rules, the APPLY SNIPPET, and how to generate next week's block |
| `../../references/guards.md` | Step-0 preamble (config, vault identity, gates, contract drift, staleness) |
| `../../references/raw-note-spec.md` | analysis-note frontmatter/body contract and the raw post frontmatter keys this skill edits |
| `../../references/wiki-handoff.md` | the literal `/wiki-ingest` handoff text and the qmd refresh commands |
| `../../references/hook-taxonomy.md`, `tone-taxonomy.md` | the closed 14 hook / 8 tone value sets confirmations are validated against |
