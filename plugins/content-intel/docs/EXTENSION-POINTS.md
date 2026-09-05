# Extension points (Phase 2 reserved)

Phase 1 completes the core pipeline: ingest → classify → synthesize → atomize → query. Phase 2 adds research, experimentation, and publishing capabilities. This document reserves folder structure and config keys for Phase 2 features; they are **read-only in Phase 1** (no atoms written to reserved categories).

## Competitor research (`_raw/competitors/`)

**Status:** Reserved in Phase 1 (no atoms produced yet)

**Structure:**
```
_raw/competitors/
  <handle>/
    overview.md                  Competitor identity: name, handles, profile URL, follower count, posting cadence
    posts/
      <content_id>.md           Posts per competitor (same shape as own posts, but owner=competitor)
      <content_id>.md
    _analysis/
      <date>-overview.md        Comparative snapshot: follower delta, engagement vs own, format mix, tone distribution
      <date>-insights.md        Competitor-specific insights (what works for them, gaps vs own)
```

**Contract (Phase 2):**
- Category `competitor` (identity) — one atom per competitor handle
- Post atoms with `owner: competitor` field
- Edges: post → competitor (via owner), competitor → market-segment (inferred)
- Ratio atoms: per-follower engagement, reach variance, format distribution

**Config keys reserved:**
```yaml
platforms:
  competitors:
    - handle: @competitor1
      platform: instagram
      # phase 2: auto-discover or manual entry
```

**Queries Phase 2:**
- "What's @competitor1's most-engaged format?" → competitor posts by format
- "How does their audience compare to ours?" → competitor → audience-insight → our audience-insight
- "Are we losing ground in any segment?" → follower delta, engagement index vs baseline

## Market research (`_raw/market/`)

**Status:** Reserved in Phase 1

**Structure:**
```
_raw/market/
  surveys/
    <date>-cohort-survey.md    Audience research: demographics, preferences, pain points (structured)
  trends/
    <date>-segment-trends.md   Category trends, seasonal patterns, emerging hooks (external research)
  benchmarks/
    <date>-industry-baseline.md Engagement norms for industry, format, audience size
```

**Contract (Phase 2):**
- Analysis atoms: audience-research, trend, benchmark (with decay: fast)
- Links: own insight atoms → market benchmark (supports/contradicts/related_to)

## Experiments (`_raw/experiments/`)

**Status:** Reserved in Phase 1

**Structure:**
```
_raw/experiments/
  <experiment_id>/
    hypothesis.md              What we're testing (H0, H1)
    test_plan.md               Design: sample size, duration, success criteria
    posts/
      control/
        <id>.md               Reference post(s)
      variant/
        <id>.md               Variant post(s)
    results.md                 A/B results: control metrics vs variant metrics, p-value, winner, learnings
```

**Contract (Phase 2):**
- Experiment atom: hypothesis, sample size, duration, winner
- Edges: variant post → experiment (via test_group), post → control/variant
- Atom lifecycle: proposed → running → concluded

**Config keys reserved:**
```yaml
analyze:
  experiments:
    auto_detect: true  # Phase 2: auto-group posts with test_group frontmatter
    min_sample: 3
    significance: 0.05
```

## Publishing (`_raw/publish/`)

**Status:** Reserved in Phase 1; doctor records tool shape in Phase 2

**Structure:**
```
_raw/publish/
  drafts/
    <brief_id>-creative.md     User's actual creative (image/video file URL, caption, CTA)
    <brief_id>-publish-log.md  Publish metadata: platforms, scheduled time, expected audience
  queue/
    <date>-<platform>-<id>.md  Scheduled posts (queued for batch publish, manual or cron)
  published/
    <date>-<platform>-<id>.md  Published records: confirmation, actual metrics vs predicted
```

**Contract (Phase 2):**
- Publish atom: brief_id, platforms, scheduled_at, status (draft|scheduled|published), actual_metrics vs predicted_metrics
- Edges: publish → brief (cites), publish → post (supersedes/related_to)

**Doctor (Phase 2):**
- Probe IG Publish API (container model, needs public media URL)
- Record TikTok API shape (if connected)
- YouTube upload capability (API limitation: upload only to business/verified channels)
- Record tool schema in `CAPABILITIES.md`

**Constraints (Phase 1 philosophy):**
- Content-intel never auto-publishes; all publishing is explicit user action
- Calendar briefs are drafting aids, not auto-post instructions
- Publish atoms record after-the-fact (confirmation flow: schedule → post → record → metrics)

## Inbox/triage (`_raw/inbox/`)

**Status:** Reserved in Phase 1

**Structure:**
```
_raw/inbox/
  dms/
    <handle>/
      <thread_id>.md          DM thread with priority tag, response template
  mentions/
    <date>-mentions.md        Daily mention summary: trending questions, sentiment, priority flags
  comments/
    <date>-high-priority.md   Flagged comments: specific questions, complaints, collaborations
```

**Contract (Phase 2):**
- Inbox atom: thread_id, sender, message, priority (critical|high|normal|low), suggested_response
- Edges: inbox → post (if comment), inbox → person (if DM, never named, role-based)

## Cross-post analysis (`_raw/crosspost/`)

**Status:** Reserved in Phase 1

**Structure:**
```
_raw/crosspost/
  <concept_id>/
    original.md              The original platform + post metadata
    variants/
      youtube-short.md       Same concept, YouTube format
      tiktok-reels.md        Hypothetical: same concept, TikTok format (Phase 2)
    comparison.md            Side-by-side metrics: engagement per format, audience differences
```

**Contract (Phase 2):**
- Crosspost atom: concept, platforms covered, format performance deltas
- Edges: crosspost → post (all variants), post → post (variant_of)

## Monthly audit (via /wiki-audit)

**Status:** Phase 1 uses wiki-pipeline `/wiki-audit` as manual tool; Phase 2 integrates

**Contract (Phase 2):**
- Audit atom: date, audit_type (metrics_drift|attribution_skew|outdated_baseline|missing_sources), flagged_items, resolution
- Runs monthly or on-demand; stores results in `_analytics/audits/`

## Caption drafting (`_raw/drafts/`)

**Status:** Reserved in Phase 1

**Structure:**
```
_raw/drafts/
  <brief_id>-options.md      AI-generated captions (3–5 options) + scoring
  <brief_id>-approved.md     User-selected caption + hand edits
```

**Contract (Phase 2):**
- Draft atom: brief_id, option count, selected_option, edits_made
- No Composio calls; uses Claude API directly with style guidelines from voice-guide atom

**Constraints:**
- Never auto-post a draft; always user-approve
- Voice-guide atom is loaded and verified before generation
- Generated options include confidence notes (e.g., "This uses the 'contrarian' tone you favor on Reels")

## Config keys reserved for Phase 2

```yaml
# Competitor research
platforms:
  competitors:
    - handle: string
      platform: string  # instagram|youtube|tiktok
      # phase 2: auto_sync: true/false

# Experiments
analyze:
  experiments:
    enabled: true
    auto_detect: true
    min_sample: 3
    significance: 0.05

# Publishing & scheduling
publishing:
  enabled: false
  queue_method: manual|cron  # Phase 2
  public_media_host: url     # where to store published media (needed for IG Publish API)
  crosspost_to: [instagram, tiktok, youtube]  # Phase 2

# Inbox
inbox:
  enabled: false
  monitor_dms: true
  dms_response_templates: path_to_templates.md

# Drafting
drafting:
  enabled: false
  caption_options: 5
  auto_style_check: true

# Budget
budget:
  phase_2_calls_per_month: 5000  # competitive research, publishing, caption drafting
```

## Folder structure reserved

```
_raw/
  competitors/          (reserved)
  market/              (reserved)
  experiments/         (reserved)
  publish/             (reserved)
  inbox/               (reserved)
  drafts/              (reserved)
  crosspost/           (reserved)
_analytics/
  audits/              (reserved)
  experiments/         (reserved)
  crosspost/           (reserved)
<slug>/
  accounts/            (existing: account atoms only; reserved for competitor identities in Phase 2)
  competitors/         (reserved)
  experiments/         (reserved)
  publishes/           (reserved)
  audits/              (reserved)
```

## What Phase 2 will never do

1. **Auto-publish** — scheduling and publishing stay manual
2. **Auto-spend budget** — publish cost is explicit and approved per action
3. **DM without approval** — inbox is read-only; responses are drafts for user approval
4. **Modify existing atoms** — Phase 2 only appends new categories; it does not rewrite post atoms
5. **Collect personal data from comments** — commenters are roles (e.g., "founder", "student"), never names

## Timeline

Phase 2 is unscheduled. The reserved config keys and folder structure allow Phase 1 users to plan without breaking changes when Phase 2 features ship.
