# Raw note spec

This is the exact shape every content-intel-produced raw note takes, as
rendered by `scripts/write_raw_post.py` (posts/stories) and by the account-
snapshot and analysis-note writers described below. Numbers are never
recomputed by a model — they come from `derive_metrics.derive` (already
computed before the note is rendered) or are copied verbatim from a Composio
response. If you are hand-authoring a payload for `write_raw_post.py`, read
this file and `cilib.py` (`MACHINE_KEYS`, `ACCOUNT_KEYS`) alongside it — the
key lists there are the single source of truth; this file explains what each
group means and how the body renders around them.

## Post / story raw notes (`_raw/instagram/<content_id>.md`, `_raw/youtube/<content_id>.md`)

### Frontmatter header (wiki-pipeline raw-note contract, not content-intel's)

| key | type | nullable | meaning |
|---|---|---|---|
| `source_path` | str | no | `"<platform>:<native id>"`, e.g. `instagram:17895695668004550` — the wiki-pipeline change-detection key and the atom's future `sources` value. |
| `file_name` | str | no | `"<content_id>.md"`. |
| `extracted_at` | str (ISO datetime) | no | when this note was last (re-)rendered — updates on every re-ingest, unlike `ingested_at` below. |
| `ci_schema_version` | int | no | `cilib.CI_SCHEMA_VERSION`, for forward migrations. |

### Machine keys (`cilib.MACHINE_KEYS`, in this order; every key present, `null` when unknown)

**Identity**

| key | type | nullable | meaning |
|---|---|---|---|
| `content_id` | str | no | `ig-<id>` or `yt-<id>`; also the filename stem. |
| `owner` | str | no | `"client"` (default) or a role string; never a named third party. |
| `account_handle` | str | yes | the posting account's handle. |
| `account_id` | str | yes | platform account id. |
| `platform` | `instagram\|youtube` | no | |
| `format` | `reel\|image\|carousel\|story\|video\|short` | no | |
| `format_class` | `short_video\|long_video\|static\|ephemeral` | yes | derived via `cilib.FORMAT_CLASS[format]`. |
| `format_inferred` | bool | no (default false) | true when `format` was guessed rather than reported directly. |
| `title` | str | no | falls back to caption's first line (≤60 chars) or `content_id`. |
| `permalink` | str | yes | |
| `media_url` | str | yes | may expire; see composio-conventions error taxonomy for refetch. |
| `thumbnail_url` | str | yes | |
| `published` | str (ISO datetime) | yes | |
| `published_dow` | `mon..sun` | yes | derived from `published` + workspace timezone. |
| `published_hour_local` | int 0–23 | yes | derived alongside `published_dow`. |
| `expires_at` | str (ISO datetime) | yes | stories only: `published + 24h`. |
| `duration_sec` | number | yes | video/reel/short duration. |
| `carousel_slides` | int | yes | carousel slide count. |
| `brief_id` | str | yes | links back to the `ci-calendar` brief this post fulfilled, if any. |
| `ingested_at` | str (ISO datetime) | no | set once, on first ingest; preserved across re-ingests. |
| `ingest_run_id` | str | no | which ingest run wrote/last touched this note. |
| `ingest_status` | `ok\|partial\|deferred` | no (default `ok`) | `partial` when some fetch step errored; the note still gets written. |
| `ingest_errors` | list[str] | no (default `[]`) | error messages behind a `partial`/`deferred` status. |

**Inferred attributes**

| key | type | nullable | meaning |
|---|---|---|---|
| `pillar` | str | yes | content pillar slug/name; set by onboard/analyze synthesis, not by `write_raw_post.py` itself. |
| `hook_type` | one of 14 values (`hook-taxonomy.md`) | yes | |
| `hook_type_confidence` | float 0–1 | yes | |
| `tone` | one of 8 values (`tone-taxonomy.md`) | yes | |
| `tone_confidence` | float 0–1 | yes | |
| `attribution` | `inferred\|confirmed` | no (default `inferred`) | flips to `confirmed` when the client ticks it via a report's `## Attribution To Confirm`. |
| `attribution_confirmed_at` | str (ISO datetime) | yes | set when `attribution` flips to `confirmed`. |
| `inferred_pillar` / `inferred_hook_type` / `inferred_tone` | same domains as above | yes | **frozen at first inference** — `write_raw_post.py` copies the existing note's frozen value forward on every re-ingest and never overwrites it, even after confirmation changes `pillar`/`hook_type`/`tone` above. This preserves what the model originally guessed for later accuracy review. |
| `topics` | list[str] | no (default `[]`) | |
| `hook_line` | str | yes | first ~15 words of transcript, else caption's first line (≤160 chars), else `title`. |
| `hook_line_source` | `transcript\|caption\|title\|none` | no | |
| `hook_words` | int | yes | word count of `hook_line`. |
| `caption_words` | int | no | word count of the caption. |
| `hashtags` | list[str] | no (default `[]`) | lowercased, `#` stripped; auto-extracted from caption if not supplied. |
| `hashtag_count` | int | no | `len(hashtags)`. |
| `mentions_count` | int | no | count of `@mentions` in caption. |
| `cta_type` | one of 10 values (`cilib.CTA_TYPES`) | no (default `none`) | |
| `cta_written` | str | yes | the literal written CTA text, if any. |
| `cta_spoken` | str | yes | the literal spoken CTA text, if any. |
| `language` | str | yes | BCP-47-ish language code/name. |

**Transcript status**

| key | type | nullable | meaning |
|---|---|---|---|
| `transcript_source` | `youtube_captions_manual\|youtube_captions_asr\|deepgram\|manual\|none\|not_applicable` | no | `not_applicable` for `image`/`carousel` formats regardless of what was passed in. |
| `transcript_confidence` | float 0–1 | yes | defaults by source when not supplied: `youtube_captions_manual` 0.98, `youtube_captions_asr` 0.75, `manual` 1.0; else `null`. |
| `transcript_status` | `ok\|low_confidence\|missing\|not_applicable` | no | `ok` needs confidence ≥ 0.80 (manual-caption sources with no confidence given also count as `ok`); `missing` when source is `none`/absent. |
| `transcript_words` | int | yes | word count of transcript text, `null` when there is no transcript. |

**Raw metrics** (canonical names; `null` = not available for this platform/product type/gate; IG watch-time already converted ms→s before this key is set)

`views, reach, likes, comments, saves, shares, replies, total_interactions,
follows, profile_visits, profile_activity, link_clicks, story_taps_forward,
story_taps_back, story_exits, story_swipes_forward, avg_watch_time_sec,
total_watch_time_sec, skip_rate, followers_at_ingest, yt_impressions,
yt_impressions_ctr, yt_avg_view_pct, yt_retention_30s, yt_subs_gained,
yt_analytics_source, yt_analytics_at`

`yt_analytics_source` is `manual|api|none` (`none` by default for YouTube,
`null` for Instagram — YT Analytics is manual-entry-only in Phase 1, no
Analytics API access).

**Freshness**

| key | type | nullable | meaning |
|---|---|---|---|
| `metrics_age` | `none\|24h\|7d\|30d` | no | computed from `age = metrics_fetched_at − published`: <18h → `none`, <6d → `24h`, <28d → `7d`, else `30d`. Stories with metrics present are forced to `24h`. Never regresses on re-ingest — the max of the computed age and the previous stored age wins. |
| `metrics_fetched_at` | str (ISO datetime) | yes | `null` when no metric fields are present at all. |
| `metrics_final` | bool | no | true once `metrics_age == "30d"` or `format == "story"`. |
| `next_refresh_at` | str (ISO datetime) | yes | `published + 1d` at `none`, `+7d` at `24h`, `+30d` at `7d`; `null` once final or for stories. |
| `views_24h`, `reach_24h`, `interactions_24h`, `views_7d`, `reach_7d`, `interactions_7d` | number | yes | **snapshot columns, never overwritten once set** — captured the first time the note is rendered/refreshed at that age bucket; later refreshes at a later age leave these alone. |

**Derived** (all from `derive_metrics.derive`, using `_analytics/baseline.json` when present; see that script for formulas)

`interactions, engagement_rate, engagement_rate_reach, like_rate,
comment_rate, save_rate, share_rate, hook_rate, retention_rate,
conversion_rate, profile_visit_rate, link_click_rate, story_exit_rate,
reply_rate, views_per_follower, interactions_per_follower, views_share_24h,
engagement_index, views_index, baseline_version`

`conversion_rate` (`follows/views`) is `null` for Reels (IG Reels insights
carry no `follows`). `engagement_index`/`views_index` are `null` until a
baseline exists for the post's `format_class`.

**Comments**

| key | type | nullable | meaning |
|---|---|---|---|
| `comments_fetched` | int | no | count of comments in the payload's `text.comments`, or an explicit override. |
| `comments_fetched_at` | str (ISO datetime) | yes | `null` when no comments were fetched. |
| `comments_truncated` | bool | no (default false) | true when more comments exist than were fetched (one page only, per composio-conventions batching rule). |
| `comment_sentiment` | str | yes | set by onboard/analyze synthesis, not by `write_raw_post.py`. |
| `comment_themes` | list[str] | no (default `[]`) | ditto. |
| `comment_questions_count` | int | yes | auto-counted (comments containing `?`) when not supplied. |

## Body sections (fixed H2s, in order; `cilib.BODY_SECTIONS`)

1. **`# <title>`** — H1, the only heading above `##` level.
2. **`## Profile`** — one prose sentence from `cilib.render_profile`: platform
   + format + published date, then pillar/hook/tone/CTA if attributed, then a
   "Performance at `<metrics_age>`" clause with headline ratios
   (`views, engagement_rate, comment_rate, save_rate, hook_rate,
   engagement_index`, whichever are non-null), then a transcript-status note
   if `missing`/`low_confidence`. Ends `^[extracted]`. This sentence exists so
   qmd's lexical/vector retrieval matches on words, not just frontmatter.
3. **`## Caption`** — verbatim caption text, or `(no caption)`.
4. **`## Transcript`** — verbatim transcript text (append ` ^[ambiguous]` when
   `transcript_status == low_confidence`); `(static post — caption is the
   content)` when `not_applicable`; `(no transcript — transcript_source:
   <source>)` otherwise.
5. **`## Metrics`** — `cilib.render_metrics_table`: a `| metric | 24h | 7d |
   latest |` table — `views`/`reach`/`interactions` get all three columns from
   the snapshot keys plus current value; every other present count metric,
   duration/watch-time/skip-rate fields, then a blank separator row, then
   every present rate (as `%`), then `views_per_follower` /
   `interactions_per_follower` / `engagement_index` / `views_index`, then
   `metrics_age`, `metrics_fetched_at`, `baseline_version`. Ends
   ` ^[extracted]`. This table is copied **verbatim** into the future post
   atom's `## Performance` section — never re-derive it there.
6. **`## Comments`** — up to 20 comments sorted by likes desc, one bullet each:
   `- (<likes> likes) [(owner) ]<text>` with `@mentions` scrubbed to `@user`
   and whitespace collapsed; `(no comments fetched)` when empty. No usernames
   beyond the literal `(owner)` marker.
7. **`## Attribution (inferred)`** (heading becomes **`## Attribution`** once
   `attribution == confirmed`) — one line: `pillar: <p> · hook_type: <h>
   (confidence <c>) · tone: <t> (confidence <c>) · cta_type: <cta>`, marked
   `^[inferred]` while inferred / `^[extracted]` once confirmed; an optional
   reasoning paragraph from `text.attribution_reasoning` with the same marker.
8. **`## Ingest Notes`** — free text from `text.ingest_notes`, or, when absent,
   `ingest_status: <status>; errors: <errors or "none">`.

## Refresh rules

- **7-day refresh** (`refresh_raw.py` at `metrics_age` transition to `7d`):
  updates **frontmatter only** — raw metric keys, derived keys, freshness
  keys. The body (including `## Metrics`) is untouched, so `body_sha256`
  (wiki-pipeline's change-detection hash, computed over the body with
  frontmatter excluded) does not change — the promoted post atom is **not**
  re-authored by this refresh; 7-day numbers live only in the raw note's
  frontmatter and in `_analytics/rollup.json`/rollup-derived reports, never in
  the atom, until final.
- **30-day final refresh**: rewrites the `## Metrics` section body with final
  numbers and sets `metrics_final: true`. This **does** change `body_sha256`,
  so `/wiki-ingest` sees a body change and supersedes the promoted post atom
  in place with the final `## Performance` table (per `CLAUDE.md` §6, "a
  30-day metrics refresh... supersedes the atom in place... log under Source
  Revisions").
- **Attribution confirmation**: updates raw frontmatter (`attribution:
  confirmed`, `attribution_confirmed_at`) and rewrites the `## Attribution
  (inferred)` section to `## Attribution` — also a body change, also a
  supersede-in-place per §6, not a new atom and not a `contradicts` edge.

## Story variant

Same frontmatter/body shape as posts, with these differences: `format:
story`; `expires_at = published + 24h` set at write time if absent; metrics
are captured once, `metrics_final: true` immediately (no 7d/30d refresh
cycle — `next_refresh_at: null`); `metrics_age` forced to `24h` the moment any
metric is present; transcript sections still render (`not_applicable` unless a
story includes spoken content); the future atom category is `story`, not
`post` (`contract/sources/posts.md` — "story when the raw frontmatter says
`format: story`").

## Account snapshot (`_raw/account/<YYYY-MM-DD>-<platform>.md`)

Not produced by `write_raw_post.py` — one raw note per weekly per-platform
snapshot, written directly by `ci-ingest`'s weekly account-snapshot step using
the same `cilib.write_note`/frontmatter conventions. Frontmatter is
`cilib.ACCOUNT_KEYS`, every key present, `null` when unavailable:

| key | type | nullable | meaning |
|---|---|---|---|
| `snapshot_id` | str | no | e.g. `<platform>-<date>`. |
| `platform` | `instagram\|youtube` | no | |
| `account_handle` | str | yes | |
| `account_id` | str | yes | |
| `snapshot_date` | str (date) | no | ISO date this snapshot represents. |
| `period_days` | int | no | window the snapshot covers (typically 7). |
| `followers` | int | yes | |
| `net_follows` | int | yes | follows minus unfollows over the period. |
| `reach` | int | yes | |
| `views` | int | yes | |
| `accounts_engaged` | int | yes | |
| `total_interactions` | int | yes | |
| `profile_links_taps` | int | yes | |
| `online_peak_hours` | list[int] | yes | hours (0–23, local tz) where followers are most online. |
| `online_peak_days` | list[str] | yes | `mon..sun` values. |
| `video_count` | int | yes | published videos/reels in the period. |
| `demographics_ok` | bool | no (default false) | true only when the account clears the ≥100-follower demographics threshold. |
| `top_countries` | list[str] | yes | |
| `top_cities` | list[str] | yes | |
| `age_buckets` | dict | yes | age-range → share. |
| `gender_split` | dict | yes | gender → share. |
| `engaged_rate` | float | yes | `accounts_engaged / reach` or platform-reported equivalent. |
| `follower_growth_rate` | float | yes | `net_follows / followers` over the period. |
| `ingested_at` | str (ISO datetime) | no | |
| `ingest_run_id` | str | no | |

Body sections mirror the post shape's spirit but per `contract/sources/account.md`:
`## Summary` (follower count + week-over-week change), `## Audience`
(demographics table verbatim), `## Best Times` (peak hours/days table
verbatim), and metrics folded into those or an added `## Metrics` block as the
ingest step renders it — the account-atom rule copies this note's frontmatter
block unchanged into the `snapshot` atom and treats `## Audience`/`## Best
Times` as the source for the account atom's own `## Snapshots` roll-up.

## Analysis note shape (`_raw/analysis/<YYYY-MM-DD>-<slug>.md`)

Written by `ci-onboard`, `ci-analyze`, `ci-calendar` (and the `ci-comment-
miner`/`ci-deep-dive` agents). These notes are **already atom-shaped**: one
atom per `##` section (per `contract/sources/analysis.md`).

**Frontmatter** (fixed shape, always exactly these keys):

```yaml
source_path: "analysis:<basename>"
file_name: "<basename>.md"
extracted_at: "<ISO datetime>"
analysis_date: "<ISO date>"
analysis_kind: "<onboard-brief|onboard-baseline|onboard-pillars|onboard-hooks|onboard-tones|onboard-voice-guide|onboard-personas|onboard-audience-insights|onboard-state-of-account|weekly-report|weekly-insights|weekly-recommendations|calendar|audience-slice>"
stale_data: false   # set true when Step-0 staleness (guards.md) hit exit 2 this run
produced_by: "<skill or agent name, e.g. ci-analyze, ci-comment-miner>"
```

**Body**: `# <H1 title for the note as a whole>`, then one `## <atom title>`
section per atom the note contributes. Each section's first non-blank lines,
in order:

1. `category: <cat>` — one of the atom categories in `CLAUDE.md`'s table
   (pillar, hook, tone, persona, audience-insight, insight, recommendation,
   brief, report, baseline, voice-guide, account). Required, first line.
2. `stem: <kebab>` — optional; fixes the atom's filename stem when the
   default normalized-title slug would collide or needs to match an existing
   identity atom exactly (e.g. `stem: contrarian` for the hook-type atom).
3. `edges: <type> → [[<slug>/…]]; <type> → [[<slug>/…]]; …` — optional,
   semicolon-separated; each `type` is one of the contract's `edge_types`
   (`related_to, derived_from, exemplifies, supports, contradicts,
   supersedes`); default edge type when this line is omitted but the section
   still contains bare `[[<slug>/…]]` links in prose is `supports` for post
   links, `derived_from` for insight/baseline links, `exemplifies` for
   pillar/hook/tone links (per `contract/sources/analysis.md`).

Then the atom's content as bold-labelled paragraphs and/or tables — the
author promotes each bold label (`**Definition**`, `**Evidence**`, `**Next
step**`, `**Expected result**`, etc.) to that atom category's own `##`
sections at promotion time; within the raw note they stay as bold paragraph
labels, not `###`/`##` headings (the analysis note itself must have no
heading deeper than `##`, since every `##` is a section boundary the pipeline
splits on). Tables are copied verbatim from script output — never rounded or
re-derived by the note's author. Every claim carries a provenance marker
(`^[extracted]` for numbers/tables straight from a script; `^[inferred]` for
interpretive synthesis; `^[ambiguous]` for anything the author flags as
uncertain) — provenance weights must sum to 1 per the contract's
`provenance_keys`.

A `report`-category section's attribution-confirmation block is written as a
literal checkbox list so the client can tick it in the promoted atom:

```
- [ ] ig-123456 | pillar=Mindset | hook=contrarian | tone=direct | "Your morning routine is making you slower"
- [ ] ALL
```

### Example analysis note (excerpt)

```markdown
---
source_path: "analysis:2026-09-05-insights"
file_name: "2026-09-05-insights.md"
extracted_at: "2026-09-05T09:12:00+00:00"
analysis_date: "2026-09-05"
analysis_kind: "weekly-insights"
stale_data: false
produced_by: "ci-analyze"
---
# Weekly insights — 2026-W36

## Carousels earn 2.1× the comment rate of Reels (Aug 2026)
category: insight
stem: carousel-comment-rate-aug-2026
edges: supports → [[alllove/posts/ig-17895695668004550]]; supports → [[alllove/posts/ig-17895695668004551]]; derived_from → [[alllove/baselines/2026-08]]

**Finding**: Across the trailing 30 days, carousel posts averaged a 4.8%
comment rate versus 2.3% for Reels in the same window. ^[extracted]

**Evidence**

| format | n | comment_rate (median) |
|---|---|---|
| carousel | 11 | 4.8% |
| reel | 14 | 2.3% |

^[extracted]

**Caveats**: n=11 carousels is above the min-n=3 floor but still small; one
outlier carousel (`ig-...551`, comment_rate 11%) pulls the median up.
^[inferred]
```

## `write_raw_post.py` JSON payload shape

Input is any subset of `cilib.MACHINE_KEYS` (unknown keys are ignored;
missing keys default to `null` or the computed default described above) plus
a `text` object:

```json
{
  "text": {
    "caption": "string or null",
    "transcript": "string or null",
    "comments": [
      {"text": "string", "likes": 12, "owner": false}
    ],
    "attribution_reasoning": "string or null",
    "ingest_notes": "string or null"
  }
}
```

### Example payload

```json
{
  "content_id": "ig-17895695668004550",
  "owner": "client",
  "account_handle": "alllove.in",
  "platform": "instagram",
  "format": "reel",
  "title": null,
  "permalink": "https://instagram.com/reel/Cxxxxx/",
  "published": "2026-08-20T14:03:00+00:00",
  "duration_sec": 42,
  "views": 18400,
  "reach": 15200,
  "likes": 930,
  "comments": 61,
  "saves": 210,
  "shares": 44,
  "total_interactions": 1245,
  "avg_watch_time_sec": 21.4,
  "skip_rate": 0.31,
  "metrics_fetched_at": "2026-08-21T09:00:00+00:00",
  "pillar": "Mindset",
  "hook_type": "contrarian",
  "hook_type_confidence": 0.9,
  "tone": "direct",
  "tone_confidence": 0.8,
  "cta_type": "comment",
  "transcript_source": "deepgram",
  "transcript_confidence": 0.87,
  "text": {
    "caption": "Your morning routine is making you slower. Here's why. #mindset #routine",
    "transcript": "Your morning routine is making you slower. Here's why...",
    "comments": [
      {"text": "This called me out lol", "likes": 41, "owner": false},
      {"text": "Thank you for saying this!", "likes": 9, "owner": false}
    ],
    "attribution_reasoning": "Opens by negating a common belief about morning routines, then delivers the claim in short imperative sentences.",
    "ingest_notes": null
  }
}
```

Running `python3 scripts/write_raw_post.py --json '<payload above>'` renders
`_raw/instagram/ig-17895695668004550.md` and prints
`{"path": "...", "content_id": "ig-17895695668004550", "metrics_age": "24h",
"transcript_status": "ok", "engagement_rate": 0.0812...}`.
