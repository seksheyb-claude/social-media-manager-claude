# Budget: Models and Composio costs

content-intel uses three Claude models (Haiku, Sonnet, Opus) and Composio for API calls. This document lists costs per operation.

## Model usage

### Haiku (fast, cheap; agents only)

| Operation | Tokens (in) | Tokens (out) | Use |
|-----------|---|---|---|
| `ci-raw-worker` (≤6 posts) | ≈2K | ≈1.5K | Parallel agent: fetch Composio data, render raw note. Mechanical, no reasoning. ≈4 concurrent per backfill. |

**Cost:** $0.80/M input, $0.40/M output tokens.  
**Per agent:** ≈$0.003 per run (2–6 posts)

### Sonnet (balanced; skills + agents)

| Operation | Tokens (in) | Tokens (out) | Use |
|-----------|---|---|---|
| `/ci-init` | ≈5K | ≈2K | Intake questions, contract rendering, workspace setup. One-time. |
| `/ci-doctor` | ≈8K | ≈3K | Probe Composio capabilities; record in CAPABILITIES.md. Every ~90 days. |
| `/ci-ingest` | ≈15K | ≈5K | Discover posts, fetch metrics, classify hook/tone, write raw notes. Weekly or daily. |
| `/ci-ask <question>` | ≈4K | ≈2K | Recipe selection, qmd query, answer synthesis. On-demand. |
| `ci-comment-miner` (≤20 posts) | ≈6K | ≈2K | Analyze comments, extract themes/questions/sentiment. Parallel agent. |
| `ci-deep-dive` (≤8 items) | ≈4K | ≈1.5K | Investigate outlier (with evidence, confidence, falsifier). Conditional agent. |

**Cost:** $3/M input, $0.60/M output tokens.  
**Per operation:** ≈$0.05–$0.20 depending on scale

### Opus (heavyweight reasoning; orchestrators)

| Operation | Tokens (in) | Tokens (out) | Use |
|-----------|---|---|---|
| `/ci-onboard` | ≈20K | ≈10K | One-time: orchestrate backfill + comment mining + synthesis (pillars, hooks, tones, voice, personas, baseline). |
| `/ci-analyze` | ≈18K | ≈8K | Weekly: compute stats, run conditional deep-dives, write report + insights + recommendations. |
| `/ci-calendar` | ≈12K | ≈6K | Bi-weekly: read atoms, qmd query, synthesize 14 briefs (one per day/slot). |

**Cost:** $15/M input, $2/M output tokens.  
**Per operation:** ≈$0.50–$0.80

## Monthly model costs (steady-state)

**Daily refresh (Sonnet):**
- `/ci-ingest refresh` ≈ 5 ops/month × 0.10/op = **$0.50/month**

**Weekly operations:**
- `/ci-ingest full` (Sonnet) ≈ $0.20/week × 4 = **$0.80/month**
- `/ci-analyze` (Opus) ≈ $0.70/week × 4 = **$2.80/month**
- `/ci-calendar` (Opus) ≈ $0.60/bi-week × 2 = **$1.20/month**
- `/ci-ask` (Sonnet, 2 calls/week) ≈ $0.10/call × 8 = **$0.80/month**

**Quarterly:**
- `/ci-doctor --quick` (Sonnet) ≈ $0.15 × 1 = **$0.15/month amortized**

**Steady-state total:** ≈ **$6.25/month per client**

### Onboarding surge (first month)

- `/ci-onboard --posts 100` (Opus) = **$0.70** (runs once)
- `ci-raw-worker` backfill (Haiku) ≈ 17 agents × $0.003 = **$0.05**
- `ci-comment-miner` (Sonnet, if comments ≥50) ≈ **$0.15**

**Onboarding month:** ≈ **$7.15** (one-time spike, then ≈$6.25/month)

## Composio costs

### Call patterns

| Operation | Calls/run | Frequency | Notes |
|-----------|---|---|---|
| `/ci-ingest full` (5 new posts) | ≈40–50 | weekly | 8–10 per post: insights, comments, transcript, then refresh older posts |
| `/ci-ingest refresh` (2–3 posts) | ≈5–10 | daily | 24h/7d/30d frontmatter or body rewrites |
| `/ci-onboard --posts 100` | ≈300–400 | once | Backfill first N posts; high parallelism reduces wall-clock |
| `/ci-doctor` | ≈25 (full) or ≈8 (`--quick`) | ~quarterly | Probe every capability; record in CAPABILITIES.md |
| Account snapshot | ≈3 | weekly | User insights, follower demographics, online hours |

### Monthly budget per client

**Steady-state:**
- Weekly full ingest: ≈40 calls
- Daily refresh: ≈5 calls/day × 20 days = 100 calls
- Weekly account snapshot: ≈3 calls
- Quarterly doctor: ≈8 calls / 3 months ≈ 3 calls/month
- **Total:** ≈ 146 calls/month steady-state

**Onboarding month:**
- Backfill 100 posts (Wave 1): ≈1000–1500 calls (parallel, 429-backoff)
- Comments (Wave 2, if triggered): ≈50–100 calls
- Snapshots + refreshes: ≈50 calls
- **Total:** ≈ 1100–1650 calls onboarding month

**Free tier:** 20,000 calls/month → **~50 clients onboarding in parallel, or ~135 steady-state clients**

### Call limits (configured in `content-intel.config.yaml`)

```yaml
budget:
  composio_monthly_cap: 20000      # Default free tier
  soft_cap_per_run: 1500           # Refuse if this run would exceed 90% of monthly
  
ingest:
  backfill_posts: 100              # Max posts to backfill per /ci-onboard
  comments_per_post: 50            # Max comments fetched per post (1 page)
  weekly_limit: 40                 # Max new posts per /ci-ingest full run
  refresh_slots_h: [24, 168, 720]  # 1d, 7d, 30d refresh windows
  transcription:
    ig_reels: deepgram             # Use Deepgram for Reel transcription
    yt: captions                   # Use YouTube API captions (free; some videos forbidden)
```

### Budget checks (Step-0 guards)

Before any Composio-heavy operation (see `references/guards.md` §6):

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/budget.py --vault <vault_path> --reserve <estimated_calls>
```

Always prints one JSON object:

```json
{"month": "2026-09", "mtd_calls": 812, "cap": 20000, "remaining": 19188, "ok": true}
```

`ok: false` (exit 1) — with a `reason` field added — when `mtd_calls +
--reserve` would exceed 90% of `cap`; otherwise `ok: true` (exit 0). There is
no separate WARN tier; a caller either proceeds (`ok: true`) or stops
(`ok: false`).

---

## Cost summary (first client, first year)

| Item | Cost | Notes |
|---|---|---|
| Claude models (onboarding month 1) | $7.15 | One-time surge |
| Claude models (months 2–12) | $6.25 × 11 | Steady-state |
| Composio (onboarding month 1) | $0 (free tier) | 1100 calls on 20K free tier |
| Composio (months 2–12) | $0 (free tier) | 146 calls/month on 20K free tier |
| Deepgram transcription | $0–20 | Only if >200 Reels; free tier ≈$1/hour audio |
| Obsidian (vault only) | varies | Obsidian.md free or $10/month for sync |
| **Total (12 months)** | **≈$75** | Mostly Claude API; Composio + Deepgram free tier sufficient |

---

## Cost optimization

### For dense operations

If you have ≥10 clients onboarding simultaneously, Composio costs approach the paid tier threshold. Options:

1. **Stagger onboarding** — spread over weeks to stay within free tier
2. **Paid Composio tier** — $99–299/month for higher call limits
3. **Customize backfill** — reduce `backfill_posts` from 100 to 50 per client

### For transcript-heavy usage

Deepgram free tier ≈$2 USD/month of audio. If you're transcribing ≥20 Reels/week:
- ≈20 Reels × 1 min avg = ≈20 min/week = ≈1.3 hrs/month ≈ $2–3/month (free tier)
- To upgrade: $0.29/min (flexible; no minimum)

### For vault sync

If using Obsidian Sync ($10/month):
- Encrypted sync across devices
- Shared vaults (Phase 2: multiple users per client)
- Otherwise: git + rsync sufficient (free)

---

## See also

- `references/guards.md` — how budget.py + staleness.py gate every skill
- `docs/SCHEDULED-TASKS.md` — alert examples ("near budget cap", "stale data")
- [Claude API pricing](https://www.anthropic.com/pricing/claude) — current rates
- [Composio pricing](https://www.composio.dev/pricing) — API call costs
