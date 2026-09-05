# CHANGELOG

## [0.1.0] — Phase 1 (September 2026)

**Initial release: Generic multi-client social-media intelligence for Claude Code.**

### Features

#### Core workflow
- **`/ci-init`** — Bootstrap workspace + wiki-pipeline vault with pinned contract; set up qmd collection and workspace config
- **`/ci-doctor`** — Verify Composio capabilities (IG/YT/Deepgram); probe metrics, comments, transcripts; detect missing/degraded access
- **`/ci-ingest`** — Ingest posts and metrics from Instagram + YouTube; compute engagement ratios; classify hook/tone/CTA; transcribe via Deepgram; write raw notes
- **`/ci-onboard`** — One-time deep analysis: backfill N posts (parallel), mine comments (parallel), synthesize pillars/hooks/tones/voice/personas/audience-insights/baseline
- **`/ci-analyze`** — Weekly: compute stats (format×engagement, hook×save/share, tone×engagement, persona×content, outliers), run conditional deep-dives, tick attributions, write report + insights + recommendations
- **`/ci-calendar`** — Bi-weekly: data-grounded briefs (pillar, hook, tone, timing from online-activity, CTA, evidence)
- **`/ci-ask <question>`** — Query vault atoms via qmd; answers cite evidence links; 5 recipe types covered
- **`/ci-status`** — Print workspace config, capabilities, ledger counts, staleness, budget
- **`/ci-schedule`** — Print 5 scheduled-task prompts with workspace/vault placeholders

#### Architecture
- **Skills orchestrate; agents parallelize** — large tasks fan out (`ci-raw-worker`, `ci-comment-miner`, `ci-deep-dive`); intermediate output kept bulky in raw layer
- **Raw notes as source of truth** — every post carries identity, inferred classification (pillar/hook/tone), metrics, refresh schedule; metrics copied once and never re-derived except ratios at ingest
- **Attribution loop** — weekly reports include human checkbox blocks; confirmations flow back to raw frontmatter; 30-day final refresh re-authors atoms
- **Data flow: raw → atoms → queries** — content-intel produces raw notes, `/wiki-ingest` atomizes, `/wiki-query` + qmd answer questions
- **Refresh lifecycle** — 24h (frontmatter only), 7d (frontmatter + snapshot), 30d (body rewrite + re-atom)

#### Composio integration
- Instagram: user media, media insights, user insights, comments/replies (1 page/50 per post), stories, DMs (optional)
- YouTube: channel stats, uploads playlist, video details (50-id batches), captions list/download, comment threads
- Deepgram: transcribe Reel URLs
- ≈250 calls/month steady-state; ≈650/month onboarding; 20K free tier ≈ 50 clients

#### Vault contract
- 14 atom categories: account, post, story, snapshot, pillar, hook, tone, persona, audience-insight, insight, recommendation, brief, report, baseline, voice-guide, document
- 5 identity categories: account, pillar, hook, tone, persona (hubs for edges)
- Engagement hub: posts exemplify pillars, hooks, tones; audience-insights cross-link
- Decay rules: snapshots, insights, reports, briefs, recommendations decay fast (3mo) or slow (12mo)
- Frozen fields: pillar/hook/tone/metrics inferred until confirmed via weekly report checkbox
- Floor sections: note-format rules enforce required H2 sections per category

#### Scripts
- `derive_metrics.py` — THE only arithmetic for ratios (engagement_rate, hook_rate, retention_rate, conversion_rate, views_per_follower, engagement_index, etc.)
- `write_raw_post.py` — render raw post from JSON payload (frontmatter + fixed body sections)
- `refresh_raw.py` — update frontmatter (24h/7d) or rewrite body (30d final)
- `due_refresh.py` — list posts due for refresh windows
- `rollup.py` — walk `_raw/` → `_analytics/rollup.md` + rollup.json
- `baseline.py` — per-format medians/p75 over window
- `report_stats.py` — weekly JSON: format×metric, hook×metric, tone×metric, pillar mix, persona×content, hour/dow, outliers
- `reconcile.py` — post-promotion drift detection between raw metrics and atom frontmatter
- `validate_raw.py` — raw notes vs schema

### Testing
- **Script tests** (`pytest test_scripts.py`): derive_metrics (nulls, ms→s, reels), write_raw_post/refresh_raw (7d vs 30d), due_refresh windows, rollup, report_stats min-n, baseline, reconcile, budget, staleness
- **Contract test** — `init_vault.py` scaffold + `wikilib.load_contract` (no drift) + `validate_atom.py` on golden atoms (exit 0)
- **Dry-run golden** — `CI_DRY_RUN=1 /ci-ingest full --dry-run` → zero Composio calls, raw notes vs golden fixtures
- **Live verification** — `/ci-init` → `/ci-doctor` → `/ci-ingest full --limit 5` → `/wiki-ingest` → Obsidian qmd query → `/ci-onboard --posts 100` → `/ci-analyze` → `/ci-ask`

### Documentation
- `README.md` (root) — marketplace-level overview, setup, key commands, troubleshooting
- `plugins/content-intel/README.md` — skill table, agent table, architecture principles, budget, what it never does
- `plugins/content-intel/docs/ARCHITECTURE.md` — skills/agents, data flow, refresh lifecycle, attribution loop
- `plugins/content-intel/docs/EXTENSION-POINTS.md` — Phase 2 plans (competitors, market research, experiments, publishing)
- `plugins/content-intel/docs/SCHEDULED-TASKS.md` — 5 prompts verbatim for cron integration
- `plugins/content-intel/docs/BUDGET.md` — model + call costs per operation
- `plugins/content-intel/docs/QUERYING.md` — query recipes, examples, `/ci-ask` usage
- `references/guards.md` — Step-0 preamble (config, vault identity, capabilities, staleness, budget)
- `references/composio-conventions.md` — meta-tool use, slug pinning, error taxonomy, backoff, call counting
- `references/raw-note-spec.md` — exact raw post/account/analysis shapes + frontmatter fields
- `references/hook-taxonomy.md` + `tone-taxonomy.md` — closed vocabularies, decision tables, confidence rules
- `references/query-recipes.md` — 5 question types → qmd sub-queries + target categories
- `references/wiki-handoff.md` — `/wiki-ingest` flow, batch expectations, checkpoint notes

### Known limitations
1. **`/wiki-ingest` Checkpoint 1 is always human** — weekly automation pauses at the approval step; unattended operation would need `/wiki-ingest --auto` mode
2. **Post atoms are authored once** — superseded only at 30-day final refresh; 7-day metrics live in raw layer + insights, never in atoms until final refresh
3. **YouTube caption download forbidden on some videos** — fallback to yt-dlp deferred to Phase 2
4. **Composio multi-account binding unknown** — doctor detects; init can scaffold per-workspace entry if required
5. **Client open questions** live in `hot.md ## Open Questions`; refined in `/ci-onboard` or via `/ci-ask` captures

### Prerequisites
- wiki-pipeline plugin (Cowork v2.1.0+)
- qmd MCP (Tobi)
- Composio MCP (https://connect.composio.dev/mcp)
- Composio account with API key
- Deepgram account (optional, for Reel transcription)

### Installation
```bash
/plugin marketplace add seksheyb/socialMediaManagerClaude
/plugin install content-intel@sekshey-content-intel
```

Or for local development:
```bash
/plugin marketplace add /Users/sekshey/IdeaProjects/claudePlugins/socialMediaManagerClaude
/plugin install content-intel@sekshey-content-intel
```

### First client (5-command setup)
```bash
/ci-init                           # Workspace + vault
/ci-doctor                         # Verify capabilities
/ci-onboard --posts 100            # One-time backfill + synthesis
/wiki-ingest <vault_path>          # Atomize raw notes
/ci-ingest refresh                 # Start daily refresh
```

Then schedule:
- Daily 06:00: `/ci-ingest refresh`
- Weekly Mon 07:00: `/ci-ingest full` + `/wiki-ingest` + `/ci-analyze` + `/wiki-ingest`
- Bi-weekly: `/ci-calendar --days 14` + `/wiki-ingest`
- Quarterly: `/ci-doctor --quick`

---

## What's next (Phase 2, EXTENSION-POINTS.md)

- **Competitor research** (`_raw/competitors/<handle>/`) — competitor identity, posts, per-follower ratios
- **Market research** — audience benchmark surveys, cohort analysis
- **Experiments** — test/control post variants, hypothesis tracking
- **Monthly audit** — trend analysis over time via `/wiki-audit`
- **Publishing** — doctor-recorded tool shape, public media hosting, multi-platform scheduling
- **Inbox/DM triage** — priority routing, response templates
- **Cross-post comparison** — same content across platforms, performance deltas
- **Caption drafting** — AI-assisted creative within style guidelines

---

**See README.md and plugins/content-intel/README.md for full documentation.**
