# Templates — the three weekly analysis notes

All three are raw notes in `<vault>/_raw/analysis/`, written per
`../../references/raw-note-spec.md` §"Analysis note": one `##` section per
future atom, `category:` as the section's first line, no heading deeper than
`##`, bold labels (`**Evidence**`) that the atom author promotes to `##`
sections, tables copied verbatim from `report_stats.py`, every claim ending in
a provenance marker. Substitute `<week>` (`2026-W36`), `<slug>`, `<date>`.

## 1. `<week>-report.md`

```markdown
---
source_path: "analysis:<week>-report"
file_name: "<week>-report.md"
extracted_at: "<ISO datetime>"
analysis_date: "<date>"
analysis_kind: "weekly-report"
stale_data: false
produced_by: "ci-analyze"
---
# Weekly report — <week>

## Weekly report — <week>
category: report
stem: <week>-weekly
edges: derived_from → [[<slug>/baselines/<baseline date>]]; supports → [[<slug>/posts/<top post stem>]]

**Summary**: <one decision-ready sentence: what worked, what to do more of>. ^[inferred]

**What Happened**: <n> posts published (<formats>), <median engagement rate>
versus baseline; followers <delta> (<platform>). ^[extracted]

| format | n | comment_rate | engagement_rate | save_rate |
|---|---|---|---|---|
| … | … | … | … | … |

^[extracted]

**Hook Analysis**: <the strongest hook_type × saves/shares/follows statement,
in words, naming the hook type and the metric>. ^[extracted]

| hook_type | n | save_rate | share_rate | conversion_rate | engagement (7d proxy) |
|---|---|---|---|---|---|
| … | … | … | … | … | … |

^[extracted]

<one sentence of interpretation, hedged by n> ^[inferred]

**Drill-ins**: <comment-miner themes and/or the ci-deep-dive finding, each with
its post link; say plainly when a drill-in did not run and why>. ^[inferred]

**Pillar Mix**: <share per pillar this week, and which pillar is
over/under-served relative to what performs>. ^[extracted]

| pillar | n | share | median engagement_index |
|---|---|---|---|
| … | … | … | … |

^[extracted]

**Attribution To Confirm**: tick the lines whose pillar / hook / tone I guessed
right, edit the value first where I got it wrong. Next week's run reads these
ticks. ^[ambiguous]

- [ ] <content_id> | pillar=<Pillar> | hook=<hook_type> | tone=<tone> | "<hook line>"
- [ ] ALL

**Manual Entry**: YouTube Studio does not expose these through the API — open
Studio → Analytics → Content, and type the numbers into this table. I read them
back next week into `yt_impressions`, `yt_impressions_ctr`, `yt_avg_view_pct`,
`yt_subs_gained` (`yt_analytics_source: manual`). ^[ambiguous]

| video | content_id | impressions | ctr % | avg view % | subs gained |
|---|---|---|---|---|---|
| <title> | yt-<id> |  |  |  |  |

**Flags**: <n> transcripts low-confidence, <n> missing; data <n> days old;
<n> attribution lines pending, oldest <n> days; <invalid ticks from last week,
verbatim, with the closed value set>. ^[extracted]

**Actions**: ^[inferred]

1. <do this, specific enough to shoot: format + pillar + hook>
2. <…>
3. <…>
```

Rules: exactly three actions; `## Hook Analysis` before every other cut
because it is the section that changes what she shoots; `## Attribution To
Confirm` is the report atom's floor section (`contract/atoms.md`) — never omit
it, even in a zero-post week (carry the backlog). Omit any section the data
does not support rather than writing a placeholder — except Summary and
Attribution To Confirm, which are the floor.

## 2. `<week>-insights.md`

One section per finding, two to four per week. Skip a finding rather than
lower the bar (`analysis-playbook.md`, min-n).

```markdown
---
source_path: "analysis:<week>-insights"
file_name: "<week>-insights.md"
extracted_at: "<ISO datetime>"
analysis_date: "<date>"
analysis_kind: "weekly-insights"
stale_data: false
produced_by: "ci-analyze"
---
# Weekly insights — <week>

## Contrarian hooks earn 2.4× the save rate of how-to hooks (Sep 2026)
category: insight
stem: contrarian-hook-save-rate-sep-2026
edges: supports → [[<slug>/posts/ig-2026-08-30-morning-routine-slower]]; supports → [[<slug>/posts/ig-2026-09-01-rest-is-not-lazy]]; exemplifies → [[<slug>/hooks/contrarian]]

**Finding**: Over the trailing 30 days, reels opening with a contrarian hook
had a median save rate of 4.8% against 2.0% for how-to hooks. ^[extracted]

**Evidence**

| hook_type | n | save_rate (median) | share_rate (median) |
|---|---|---|---|
| contrarian | 6 | 4.8% | 1.9% |
| how_to | 7 | 2.0% | 0.8% |

^[extracted]

[[<slug>/posts/ig-2026-08-30-morning-routine-slower]],
[[<slug>/posts/ig-2026-09-01-rest-is-not-lazy]] ^[extracted]

**Caveats**: n=6 contrarian posts (min-n 3), one outlier at 9.1% pulls the
median up; two of the six carry low-confidence transcripts, so the hook label
itself is uncertain. ^[inferred]
```

The section title is the finding **with its period**, written the way she
would say it — that title is the atom title and the strongest qmd retrieval
surface (`analysis-playbook.md`, "titles").

## 3. `<week>-recommendations.md`

Two to four, each answering "what should I build next".

```markdown
---
source_path: "analysis:<week>-recommendations"
file_name: "<week>-recommendations.md"
extracted_at: "<ISO datetime>"
analysis_date: "<date>"
analysis_kind: "weekly-recommendations"
stale_data: false
produced_by: "ci-analyze"
---
# Weekly recommendations — <week>

## Open the next three reels with a contrarian hook
category: recommendation
stem: <week>-contrarian-hook-reels
edges: derived_from → [[<slug>/insights/<week>-contrarian-hook-save-rate-sep-2026]]; exemplifies → [[<slug>/hooks/contrarian]]

**Summary**: Lead the next three Mindset reels with a contrarian line instead
of a how-to promise. ^[inferred]

**Evidence**: contrarian hooks are saving at 4.8% against 2.0% for how-to over
the trailing 30 days (n=6 / n=7), and saves are the metric that precedes
follows on this account. ^[extracted]

**Expected result**: median save_rate on reels rises from 2.6% toward 4% over
three weeks; watch `save_rate` in next week's report. ^[inferred]

**Next step**: rewrite the first spoken line of the three reels already
scripted for this week; nothing else about them changes. ^[inferred]

**Status**: proposed
```

`## Status` is one word (`proposed` here; the client moves it to accepted /
rejected / testing / validated). `## Expected Result` must name exactly one
metric that a later `report_stats.py` run actually produces, so the
recommendation is falsifiable next week. Never recommend anything the evidence
in this week's stats cannot support — say "not enough data yet" instead.
