# content-intel

**A generic, multi-client AI social-media strategist for Claude Code.** Every client gets one workspace, one Obsidian vault (via wiki-pipeline), and a complete analysis pipeline: ingest from Instagram + YouTube → compute engagement metrics → classify content pillars/hooks/tones → answer strategy questions.

## What it does

`content-intel` turns raw social-media data into actionable intelligence. For each client:

- **Ingests** posts, stories, and metrics from Instagram (API) and YouTube (Data API v3) via Composio
- **Transcribes** video/Reels via Deepgram
- **Computes** engagement ratios, baseline medians, format/hook/tone correlations
- **Classifies** each post's pillar, hook type, tone, and CTA via closed decision tables
- **Synthesizes** pillars, hooks, tones, voice guidelines, personas, and audience insights
- **Answers** strategy questions: "which content type gets more comments?", "what should I build next?", "when should I post?"
- **Hands off** to `/wiki-ingest` for atomization and to `/wiki-query` + qmd for questions

Every output is a markdown note with frontmatter and sourced evidence — queryable as atoms in Obsidian.

## Prerequisites

Before installing content-intel, have these ready:

1. **wiki-pipeline plugin** (Cowork v2.1.0+)  
   The vault atomization pipeline. Install: `/plugin marketplace add cowork && /plugin install wiki-pipeline@wiki-pipeline`

2. **qmd MCP** (for querying atoms in the vault)  
   Hybrid search over markdown collections. Install: `/plugin marketplace add tobi/qmd && /plugin install qmd@qmd`

3. **Composio MCP**  
   Social-media API wrapper. Register the HTTP server: `claude mcp add --transport http composio https://connect.composio.dev/mcp`, then OAuth in `/mcp auth`

4. **Composio account** with API key (free tier ≥100 calls/month per client)

5. **Deepgram account** (optional, for Reel transcription; free tier ≥$2 of transcription)

## Installation

### Via the marketplace (once repo is published)

```bash
/plugin marketplace add seksheyb-claude/social-media-manager-claude
/plugin install content-intel@sekshey-content-intel
```

### Local development (testing this repo)

```bash
/plugin marketplace add /path/to/social-media-manager-claude
/plugin install content-intel@sekshey-content-intel
```

## Setup (5 commands per client)

Open a new directory for each client workspace, then:

```bash
# 1. Bootstrap the workspace and vault
/ci-init

# 2. Verify all Composio capabilities are live
/ci-doctor

# 3. (One-time) Backfill and analyze all available posts
/ci-onboard --posts 100

# 4. Atomize the raw notes via wiki-pipeline
/wiki-ingest <vault_path>

# 5. Start the weekly rhythm
/ci-ingest refresh        # Daily 06:00
/ci-analyze               # Weekly Mon 07:00
/ci-calendar --days 14    # Bi-weekly
```

See `/ci-status` to check config and capabilities at any time.


## Running in Cowork (Claude desktop) vs Claude Code

content-intel is a folder-scoped plugin: the client folder you open IS the
workspace, and everything it needs is inside that folder or the vault. It runs
in both hosts; the only difference is how Composio is connected.

| | Claude Code (CLI / desktop Code tab) | Cowork |
|---|---|---|
| Install plugin | `/plugin marketplace add seksheyb-claude/social-media-manager-claude` then `/plugin install content-intel@sekshey-content-intel` | Add this repo as a plugin marketplace in Cowork's plugin manager and install `content-intel` |
| Composio | shipped `.mcp.json` server; authenticate once with `/mcp` | add **Composio** as a claude.ai connector (Settings → Connectors); tools then appear with a connector prefix, which `ci-doctor` detects |
| Workspace | open the client folder in the terminal | pick the client folder as the Cowork project folder |
| Permissions | `.claude/settings.json` written by `/ci-init` | Cowork's own folder permissions; grant access to the client folder AND the vault folder `~/Obsidian/<Client>` |
| Scheduling | `/ci-schedule` prints prompts for scheduled tasks | same prompts pasted into Cowork scheduled tasks, each with the client folder selected |

Also needed in both: the `wiki-pipeline` plugin (Cowork already has it; Claude
Code finds the Cowork copy automatically) and `qmd` on the PATH.

**claude.ai Projects (the web chat)** cannot run this plugin: it has no
filesystem, no plugins and no scheduled tasks. Use it, if at all, only to chat
over exported reports.

## Layout

```
workspace_dir/
  content-intel.config.yaml          Client config: handles, vault path, timezone, budget
  .claude/settings.json              Composio + wiki-pipeline access grants
  CLAUDE.md                          Workspace-level instructions
  ~/Obsidian/<ClientName>/           Wiki-pipeline vault (atomized posts, insights, etc.)
```

## Key commands

| Command | Purpose |
|---------|---------|
| `/ci-init` | One-time: bootstrap workspace + vault |
| `/ci-doctor` | Verify Composio capabilities; run quarterly |
| `/ci-ingest full` | Weekly: discover new posts and refresh metrics |
| `/ci-ingest refresh` | Daily: update metrics only |
| `/ci-onboard` | One-time: deep analysis of first N posts |
| `/ci-analyze` | Weekly: stats, insights, recommendations, open questions |
| `/ci-calendar` | Bi-weekly: data-grounded content calendar |
| `/ci-ask <question>` | Anytime: query atoms via qmd; answers cite evidence |
| `/ci-status` | Anytime: config, capabilities, ledger, staleness |
| `/ci-schedule` | Print the 5 scheduled-task prompts with placeholders |

## Vault conventions

Inside the vault (`~/Obsidian/<ClientName>/`):

- **`_raw/instagram/`**, **`_raw/youtube/`** — raw posts (content-intel producer)
- **`_raw/account/`** — weekly account snapshots and demographics
- **`_raw/analysis/`** — synthesis notes: pillars, hooks, tones, insights, recommendations, calendar, baselines
- **`<slug>/posts/`**, **`<slug>/stories/`** — atomized posts and stories (wiki-pipeline output)
- **`<slug>/pillars/`**, **`<slug>/hooks/`**, **`<slug>/tones/`** — identity categories
- **`<slug>/audience-insights/`**, **`<slug>/insights/`**, **`<slug>/recommendations/`** — analysis atoms
- **`<slug>/briefs/`**, **`<slug>/reports/`** — calendar briefs and weekly reports
- **`_analytics/`** — machine outputs (rollup, stats, baseline) — never atoms
- **`hot.md`** — flagged contradictions, open questions, source revisions

## Architecture in brief

Skills orchestrate; agents parallelize independent work:

1. **ci-init** (sonnet) — scaffold vault + contract
2. **ci-doctor** (sonnet) — probe Composio capabilities + gates
3. **ci-ingest** (sonnet) — fetch posts, metrics, transcripts, classify → raw notes
4. **ci-raw-worker** (haiku) ← parallel agent, ≤6 posts per agent
5. **ci-onboard** (opus) — backfill + comment mining + synthesis
6. **ci-comment-miner** (sonnet) ← parallel agent for audience slices
7. **ci-deep-dive** (sonnet) ← conditional, for outlier analysis
8. **ci-analyze** (opus) — weekly stats, insights, recommendations
9. **ci-calendar** (opus) — data-grounded briefs
10. **ci-ask** (sonnet) — qmd queries with citations

Every raw note is timestamped and never overwritten; metrics refresh on a 24h/7d/30d schedule. The 30-day final refresh rewrites the raw note's body (triggers re-atomization). Weekly atoms (insights, recommendations, reports) are appended to the vault each Monday.

## What content-intel never does

- **Does not write atoms itself** — only raw notes; `/wiki-ingest` is the atomization step
- **Does not publish** — posting stays manual in Phase 1 (calendar briefs are drafting aids)
- **Does not re-derive metrics** — numbers are copied verbatim from Composio; ratios computed once at ingest
- **Does not auto-confirm attribution** — weekly reports have human checkbox blocks; ticked confirmations flow back to raw notes
- **Does not infer client intent** — questions and goals are captured once in `/ci-init` and refined in `/ci-onboard`; open questions live in `hot.md`

## Configuration

The workspace config (created by `/ci-init`):

```yaml
client_slug: acme_inc
client_name: Acme Inc.
vault_path: ~/Obsidian/Acme
timezone: America/Los_Angeles
wiki_pipeline_root: ~/.claude/plugins/...

platforms:
  instagram:
    handle: @acmeinc
    ig_user_id: 123456789
  youtube:
    handle: AcmeInc
    channel_id: UCxxxxx

ingest:
  backfill_posts: 100
  comments_per_post: 50
  weekly_limit: 40
  refresh_slots_h: [24, 168, 720]  # 1d, 7d, 30d
  transcription:
    ig_reels: deepgram
    yt: captions

analyze:
  weekday: 1  # Monday
  deep_dive_workers: 2

calendar:
  days: 14
  posts_per_week: 5

budget:
  composio_monthly_cap: 20000
  soft_cap_per_run: 1500

dry_run: false
```

## Budget and limits

- **Composio calls per client/month:** ≈250 (steady-state) + ≈400 (onboarding) → 20K free tier ≈ 50 clients
- **Composio budget rules:** all list fields in one call, YT 50-id batches, freeze metrics at 30 days, one comment page per post, never re-transcribe, no concurrent calls >10
- **Models used:** Haiku (raw-worker), Sonnet (ingest/init/doctor/ask/comment-miner/deep-dive), Opus (onboard/analyze/calendar)
- **Refresh schedule:** 24h (frontmatter only), 7d (metrics snapshot), 30d (final rewrite + re-atom)

## Querying

Ask questions via `/ci-ask <question>` or `/wiki-query`. Examples:

- "Which content type gets more comments?" → finds post atoms, compares formats
- "What audience engages with educational content?" → audience-insight atoms + persona atoms
- "What should I build next?" → recommendation atoms + recent insights
- "When should I post?" → brief atoms + online-activity data from account snapshots
- "Does contrarian hook work on Reels?" → hook atoms + post atoms with that hook

Answers cite evidence atoms with links. See `docs/QUERYING.md` for the recipe map.

## Scheduled tasks (5 prompts)

The plugin prints these via `/ci-schedule` with workspace/vault substituted:

1. **One-time (after setup):** Run `/ci-doctor --quick`, then `/ci-onboard --posts 100`
2. **Daily 06:00:** Run `/ci-ingest refresh`
3. **Weekly Mon 07:00:** Run `/ci-ingest full`, then `/wiki-ingest`, then `/ci-analyze`, then `/wiki-ingest` again
4. **Bi-weekly:** Run `/ci-calendar --days 14`, then `/wiki-ingest`
5. **Quarterly:** Run `/ci-doctor --quick` and report changed gates

Note: `/wiki-ingest` has human checkpoints; the weekly automation pauses at Checkpoint 1.

## Further reading

- `plugins/content-intel/README.md` — skill table, architecture principles, atom rules
- `plugins/content-intel/docs/ARCHITECTURE.md` — data flow, refresh lifecycle, attribution loop
- `plugins/content-intel/docs/EXTENSION-POINTS.md` — Phase 2 (competitor research, drafting, publish)
- `plugins/content-intel/docs/SCHEDULED-TASKS.md` — full prompts for cron integration
- `plugins/content-intel/docs/BUDGET.md` — model costs per operation
- `plugins/content-intel/docs/QUERYING.md` — query recipes and examples

## Troubleshooting

**"This directory is not a content-intel workspace"**  
→ Run `/ci-init` to set up the workspace config

**"Vault identity mismatch"**  
→ The vault's `_state/client.json` was created for a different slug; re-run `/ci-init` or run `/ci-init` in a different directory

**"Gate failed: ingest"**  
→ Composio capabilities are missing; run `/ci-doctor` to probe and record what's available

**"Metrics are stale"**  
→ Last ingest was >10 days ago; run `/ci-ingest full` or schedule the daily `/ci-ingest refresh`

**Deepgram transcript came back poor**  
→ The raw note's `transcript_status: low_confidence`; the next scheduled run will re-try (max 2 attempts)

## License

MIT. See LICENSE in the repository.

## Contact

For bugs, features, or questions: [open an issue](https://github.com/seksheyb-claude/social-media-manager-claude/issues)
