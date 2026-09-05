# Analysis playbook

How to turn `report_stats.py` JSON into claims that survive contact with next
week's data. The model never computes a number here — it decides which numbers
are allowed to become a sentence, and in whose voice.

## Which stats key feeds which section

| stats key | goes to |
|---|---|
| `posts_in_period`, `format_table.period`, `follower_delta` | report `**What happened**` |
| `hook_type_table` (+ `hook_type_conversion_included`) | report `**Hook analysis**` — first cut, always |
| `format_table.trailing_30d`, `format_class_vs_baseline` | insights (format findings) |
| `tone_table` | insights (tone findings), report drill-ins |
| `pillar_mix` | report `**Pillar mix**`, recommendations (what is under-served) |
| `persona_comment_theme_x_format` | report drill-ins, audience insights |
| `hour_table` / `dow_table` | recommendations (timing), `/ci-calendar` |
| `top_bottom` | report drill-ins, the deep-dive outlier choice |
| `data_quality`, `staleness_days`, `attribution_pending` | report `**Flags**` |

## min-n 3

A cell with `n < 3` (the script sets `low_confidence: true`, `--min-n 3`) may
never become a claim on its own. Options, in order of preference: widen the
window (`format_table.trailing_30d` instead of `period`), aggregate values
(all "list-shaped" hooks together), or say nothing. A cell with n=3–5 becomes
a claim only with its n in the same sentence and "early signal" wording. Never
average two low-n cells to manufacture a bigger one, and never rank a table
whose top two cells are both `low_confidence` — report the tie instead.

Ratios: a rate over fewer than ~200 views is noise regardless of n; if the
posts behind a cell are all small, say so in `**Caveats**`.

## The 7-day snapshot rule

Posts are compared at the same age or not at all. `views_7d` / `reach_7d` /
`interactions_7d` are frozen 7-day snapshots and are the only fair basis for
week-over-week comparison; `views`/`engagement_rate` are "latest", so a
three-day-old post and a three-week-old post are not comparable on them.

- `hook_type_table.engagement_proxy` already applies this: it uses
  `interactions_7d / views_7d` where the snapshot exists and falls back to
  `engagement_rate` otherwise. Say "7-day engagement" when quoting it.
- A post published inside the current week has no 7-day snapshot yet. Exclude
  it from trend claims; it may still appear in `**What happened**` as a raw
  count with its `metrics_age` stated.
- `engagement_index` is already baseline-normalised per `format_class`, so it
  is the safest single number for "did this over- or under-perform".
- The 30-day final numbers land later and supersede the atom; never restate a
  young post's numbers as final.

## Confidence labels

Use these words, and let the provenance marker match:

| label | conditions | marker |
|---|---|---|
| confirmed | n ≥ 3, 7-day snapshots present, attribution `confirmed`, no low-confidence transcripts in the cell | `^[extracted]` |
| likely | n ≥ 3 but attribution still inferred, or one contributing transcript low-confidence | `^[inferred]` |
| early signal | n = 3–5, or the window is the current week only | `^[inferred]` |
| not enough data | n < 3, or every value in the cell is null | `^[ambiguous]`, and say what would settle it |

An inferred `hook_type`/`tone` is a *guess about the cause*, so any hook or
tone finding built on unconfirmed posts is at best "likely" — this is exactly
why the report asks for ticks, and why the pending-confirmation queue age is a
flag, not a footnote.

## Titles, and how qmd retrieval actually works

Insight and recommendation titles are the retrieval surface: `/ci-ask` and
`/wiki-query` match lexically and by embedding on the atom title and first
sentence. So the title must contain the words the client would type.

- Name the **format** (carousel, reel, short, long video), the **hook type**
  and the **tone** in taxonomy words, plus the **metric** and the **period**:
  "Carousels earn 2.1× the comment rate of Reels (Aug 2026)".
- Repeat those same words in the first sentence of `**Finding**` — do not
  open with "This week we saw…".
- No pronouns, no "interesting", no internal ids in the title.
- One claim per section. Two claims = two atoms.
- Recommendation titles are imperative and specific: "Open the next three
  reels with a contrarian hook", not "Improve hooks".

## Voice

**For the client (report summary, actions, recommendations, manual-entry
instructions):** warm, plain, decision-ready. Short sentences. Name the thing
she should do and the reason in the same breath. No jargon she did not use
herself — "saves" not "save-rate deltas", "how many people followed after
watching" not "conversion funnel". Percentages rounded in prose (the table
keeps the exact value). Never scold a low week; state it and move to the
action. Never invent a cause she did not mention.

**For the operator (evidence, caveats, flags, drill-ins):** dense. n, window,
which metric, which posts, what would falsify the claim. Every number links to
its post atom. State the null result when there is one — "tone shows no
separation this week (n=2 per cell)" is a useful line.

Both voices live in the same note; the section decides which one applies.

## Choosing the three actions

Exactly three, each traceable to a table in this same report, each shootable
this week (a format + a pillar + a hook angle), each naming the metric it
should move. Prefer one "do more of what worked", one "fix the weakest
recurring thing", one "test the open question". Do not repeat last week's
action verbatim; if it was not tried, say so instead and keep it as one of the
three.

## What never happens here

Recomputing, re-rounding or "cleaning up" a script number; ranking on a metric
the platform did not return (`null` is not zero — `conversion_rate` is dropped
entirely for reels); comparing across platforms on absolute counts;
attributing a change to something outside the data (an algorithm change, a
holiday) without marking it `^[ambiguous]`; and any Composio call.
