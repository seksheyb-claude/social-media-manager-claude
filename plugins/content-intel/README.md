# content-intel plugin

**Generic AI social-media strategist for Claude Code.** One client = one workspace = one wiki-pipeline vault. Ingests Instagram + YouTube → computes strategy-relevant metrics, classifications, and insights → hands off to `/wiki-ingest` for atomization and `/wiki-query` for analysis.

## Skills (per model)

| Skill | Model | Purpose |
|-------|-------|---------|
| `/ci-init` | sonnet | Bootstrap workspace + vault, one-time per client |
| `/ci-doctor` | sonnet | Verify Composio capabilities, ≈8–25 calls |
| `/ci-ingest` | sonnet | Fetch posts, metrics, transcripts, classify hook/tone/pillar |
| `/ci-onboard` | opus | One-time: backfill posts, mine comments, synthesize pillars/hooks/tones/insights |
| `/ci-analyze` | opus | Weekly: compute stats, derive insights/recommendations, confirm attributions |
| `/ci-calendar` | opus | Data-grounded briefs for next N days |
| `/ci-ask` | sonnet | Query vault atoms; answers cite evidence |

## Agents (parallel workers)

| Agent | Model | Effort | Contract |
|-------|-------|--------|----------|
| `ci-raw-worker` | haiku | low | ≤6 manifest rows → raw notes; mechanical Composio calls + render |
| `ci-comment-miner` | sonnet | medium | ~20 raw post slices → audience-insight synthesis |
| `ci-deep-dive` | sonnet | medium | One question + ≤8 paths → finding + evidence + confidence |

## Commands (read-only utilities)

- `/ci-status` — print workspace config, capabilities, staleness, budget, ledger
- `/ci-schedule` — print 5 scheduled-task prompts with placeholders for cron integration

## Architecture principles

### Skills orchestrate; agents parallelize

Large backfills and comment-analysis fan out to agents; everything else is inline. Agents never synthesize — they render mechanical outputs.

### Raw notes are the source of truth

Every raw post note carries:
- **Frontmatter:** identity, inferred classification (pillar/hook/tone), metrics, refresh schedule
- **Body:** Profile, Caption, Transcript, Metrics table, Comments, Attribution (inferred), Ingest Notes

Metrics are copied once at ingest and never re-derived (except ratios at ingest time). The 7-day refresh updates frontmatter only; the 30-day final refresh rewrites the body (triggers re-atomization via `/wiki-ingest`).

### Attribution flows back after confirmation

Weekly reports include `## Attribution To Confirm` checkbox blocks. When a user ticks a box, the confirmation flows back to the raw note's frontmatter + `## Attribution` section (body change → re-authored atom). Before the next `/wiki-ingest`, `reconcile.py` checks for drift between raw metrics and atom frontmatter.

### Numbers are computed only once, in scripts

Ratios (`engagement_rate = interactions / views`, `hook_rate`, `retention_rate`, `conversion_rate`, `views_per_follower`, `engagement_index`, etc.) are derived at ingest by `derive_metrics.py` and copied into raw frontmatter. Weekly stats are computed fresh from the raw layer by `report_stats.py` (never from atoms). No re-derivation.

### Data flow: raw → atoms → qmd queries

1. **Raw layer** (`_raw/instagram/`, `_raw/youtube/`, `_raw/account/`, `_raw/analysis/`) — produced by content-intel, validated, versioned in source ledger
2. **Atom layer** (`<slug>/posts/`, `<slug>/pillars/`, etc.) — produced by `/wiki-ingest` from raw notes, pinned by contract, queryable
3. **Query layer** (`/wiki-query`, `/ci-ask`) — qmd hybrid search over atoms; answers cite sources

### Refresh lifecycle

- **24-hour refresh:** Fetch latest metrics for posts <24h old, update frontmatter only (no body change)
- **7-day refresh:** Fetch latest metrics for posts <7d old, update frontmatter + snapshot in metrics table, update frontmatter only
- **30-day final refresh:** Fetch metrics for posts 24–30d old, rewrite entire `## Metrics` section (body change → triggers re-atom), set `metrics_final: true`

Refresh schedule is per-post and stored in raw frontmatter (`next_refresh_at`). A post younger than 24h is never refreshed.

### Attribution loop

```
Raw post (inferred)
  ↓ [raw frontmatter: pillar, hook_type, tone, confidence]
  ↓ /wiki-ingest (Checkpoint 1: review + approve)
Atom (draft, until confirmed)
  ↓ [edges: exemplifies→pillar, hook, tone]
  ↓ Weekly report checkbox: [✓] pillar | hook | tone | title
  ↓ User ticks → ticked block moved to raw frontmatter
  ↓ Raw note updated (body change, attribution: confirmed)
  ↓ /wiki-ingest (Checkpoint 1: review changes)
Atom re-authored (lifecycle: verified)
```

## Vault contract

The vault's contract (templates/vault/CLAUDE.md + contract/*.md) specifies:

**Note families:**
- Posts (Instagram reels, images, carousels; YouTube videos, shorts)
- Stories (Instagram stories)
- Snapshots (weekly account demographics)
- Analysis (synthesis notes from content-intel agents)
- Documents (client-provided brand guides, etc.)

**Atom categories:**
- Identity: account, pillar, hook, tone, persona
- Content: post, story, snapshot
- Analysis: audience-insight, insight, recommendation, brief, report, baseline, voice-guide
- Other: document

**Engagement hub:** Posts `exemplify` pillars (the hub category). Hooks, tones, and audience-insights also connect via edges.

**Decay rules:** Snapshots, insights, reports, briefs, recommendations decay fast (3 months) or slow (12 months); decay clocks reset when `valid_as_of` is updated.

**Frozen fields:** In raw notes, pillar/hook_type/tone/metrics are frozen at first ingest and marked `inferred` until confirmed. 30-day refresh rewrites metrics; confirmations re-author the raw note.

## Budget

**Composio calls per client/month:**
- Onboarding (N=100 posts): ≈300–400 calls
- Steady-state weekly: ≈16 calls (discover + insights + refresh)
- Daily refresh: ≈5 calls
- Monthly total: ≈250 (steady) + ≈400 (onboarding month) = ≈650/month

**Free tier:** 20K calls/month ≈ 50 clients onboarding in parallel, or ≈80 steady-state clients.

**Rules:**
- All list fields in one call (user media, media insights, comments, etc.)
- YouTube 50-id batches for details
- No concurrent Composio calls > 10
- Freeze metrics at 30 days (no further refreshes)
- One comment page per post (50 comments)
- Never re-transcribe (max 2 attempts)
- Deepgram balance checked at `/ci-doctor`

## What content-intel never does

1. **Does not write atoms.** Only raw notes. Atomization is `/wiki-ingest`'s job. This keeps the contract and atom validation separate from content-intel's logic.

2. **Does not publish or send DMs.** Posting is manual; calendar briefs are drafting aids only. Phase 2 will add optional publishing via a doctor-recorded tool shape.

3. **Does not re-derive or recalculate metrics.** Engagement ratios are computed once at ingest via `derive_metrics.py`, then copied verbatim. Weekly stats are fresh from the raw layer, never from atoms.

4. **Does not auto-confirm attributions.** Weekly reports include human checkbox blocks. The user ticks `[✓]` next to each confirmation; ticked lines flow back to raw frontmatter. Auto-confirmation would risk silently pinning bad inferences.

5. **Does not infer client intent beyond the intake.** Goals and open questions are captured once at `/ci-init` (brief questions) and `/ci-onboard` (six synthesis questions). Refined goals live in `hot.md ## Open Questions` or as user captures via `/ci-ask`.

6. **Does not backfill forever.** `--backfill` cap is in config (`backfill_posts: 100`); beyond that, daily refresh keeps metrics fresh. Monthly audit via `/wiki-audit` is a Phase 2 tool.

## Handoff to `/wiki-ingest`

After `/ci-ingest` or `/ci-onboard`, the skill prints:

```
N raw notes ready. Run:
  /wiki-ingest <vault_path>
```

`/wiki-ingest` will:
1. Load the raw notes from `_raw/`
2. Apply the contract (templates/vault/contract/*.md)
3. Atomize each raw note per category rules
4. Check edges, resolve wiki-links, validate frontmatter
5. Checkpoint 1: "Atomize N notes into M atoms? Review: [link] [link] ..."
   → User clicks link, reviews in Obsidian, approves or requests changes
6. Atomize into `<slug>/` governed root
7. Checkpoint 2: "Promote M atoms? Approve [link] [link] ..."
   → Auto-approve if no flags and user already approved Checkpoint 1
8. Write atoms, update source ledger, refresh qmd index

After promotion, `reconcile.py` checks for drift between raw metrics and atom frontmatter; flags appear in `hot.md ## Flagged Contradictions`.

## Testing

Run tests in the plugin directory:

```bash
cd plugins/content-intel
python3 -m pytest tests/test_scripts.py -q
```

Tests cover:
- Script logic: derive_metrics (nulls, ms→s, reels), write_raw_post, refresh_raw, rollup, baseline, budget, staleness
- Contract: `init_vault.py` → validate via wikilib.load_contract and wiki-pipeline's validate_atom.py + gates.py
- Dry-run golden: CI_DRY_RUN=1 `/ci-ingest full --dry-run` → no Composio calls, raw notes match golden fixtures

## Layout

```
plugins/content-intel/
  .claude-plugin/plugin.json
  .mcp.json                                    {"mcpServers":{"composio":{...}}}
  README.md  CHANGELOG.md
  references/
    guards.md                                  Step-0 preamble for every skill
    composio-conventions.md                    Meta-tool use, slug pinning, error handling
    raw-note-spec.md                           Exact raw note shapes + frontmatter fields
    hook-taxonomy.md  tone-taxonomy.md         Closed vocabularies, decision tables, confidence rules
    query-recipes.md                           5 question types → qmd lex/vec sub-queries + atoms
    wiki-handoff.md                            /wiki-ingest flow + batch expectations
  skills/
    ci-init/SKILL.md + references/
    ci-doctor/SKILL.md + references/
    ci-ingest/SKILL.md + references/
    ci-onboard/SKILL.md + references/
    ci-analyze/SKILL.md + references/
    ci-calendar/SKILL.md + references/
  agents/
    ci-raw-worker.md                           Parallel: fetch + render raw notes
    ci-comment-miner.md                        Parallel: analyze comments
    ci-deep-dive.md                            Conditional: investigate outliers
  commands/
    ci-init.md ci-doctor.md ci-ingest.md
    ci-onboard.md ci-analyze.md ci-calendar.md
    ci-ask.md ci-status.md ci-schedule.md
  templates/
    vault/                                      Wiki-pipeline vault scaffolding
      CLAUDE.md                                 Contract root (rendered with {{slug}})
      contract/note-format.md, enforcement.md, hazards.md
      contract/sources/instagram.md, youtube.md, account.md, analysis.md, documents.md
      contract/atoms/<category>.md              Atom rules (14 categories)
      hot.md  CAPABILITIES.md
      _raw/{instagram,youtube,account,analysis,documents}/.gitkeep
    vault.hot.md  CAPABILITIES.md
    contract.manifest.template.json            Compiled manifest template
    content-intel.config.template.yaml
    CLAUDE.workspace.md
    settings.workspace.template.json
  schema/
    raw-post.schema.json                       Validation for raw posts
    raw-account.schema.json                    Validation for raw accounts
    capabilities.schema.json
    config.schema.json
  scripts/
    find_wiki_pipeline.py
    init_vault.py                              Scaffold vault, render contract, pin via wikilib
    ci_config.py
    derive_metrics.py                          THE only arithmetic for ratios
    write_raw_post.py                          Render raw post from JSON payload
    refresh_raw.py                             Update raw frontmatter/body per refresh window
    due_refresh.py                             List posts due for 24h/7d/30d refresh
    rollup.py                                  Walk _raw → _analytics/rollup.md + rollup.json
    baseline.py                                Compute per-format medians/p75
    report_stats.py                            Weekly stats: format×metric, hook×metric, tone×metric
    reconcile.py                               Post-promotion: drift detection
    validate_raw.py                            Raw notes vs schema
    budget.py  staleness.py  dryrun_fixture.py
  tests/
    test_scripts.py                            Pytest suite
    fixtures/composio/                         Canned Composio responses
    golden/raw/  golden/atoms/                 Expected script outputs
    scratch-vault/  scratch-workspace/         Temp directories for tests
  docs/
    ARCHITECTURE.md                            Data flow, refresh lifecycle, attribution loop
    EXTENSION-POINTS.md                        Phase 2: competitors, experiments, publishing
    SCHEDULED-TASKS.md                         5 prompts for cron
    BUDGET.md                                  Model costs per operation
    QUERYING.md                                Query recipes + examples
```

## Conventions

- **Python 3.12+**, PyYAML available; no other third-party dependencies
- **Scripts** take `--vault` (or resolve from `./content-intel.config.yaml` via `cilib.vault_from_args`) and print JSON to stdout
- **Skill frontmatter:** `name`, `description`, `model` (haiku|sonnet|opus)
- **Agent frontmatter:** `name`, `description`, `model`, `effort` (low|medium|high), `tools` (inline comma-separated list)
- **Command files:** frontmatter `description` + argument hint; body ends with "Any extra context the user passed: $ARGUMENTS"
- **Skill prefix:** `ci-`
- **Workspace cwd:** where `content-intel.config.yaml` lives (e.g., a client's project directory)
- **Vault cwd:** `vault_path` in config; absolute path to the Obsidian vault
- **Plugin paths in prose:** `${CLAUDE_PLUGIN_ROOT}` expands to the plugin directory

## See also

- [Root README](../../README.md) — marketplace-level overview, setup, troubleshooting
- `docs/ARCHITECTURE.md` — skills-orchestrate/agents-execute pattern, data flow, refresh lifecycle
- `docs/EXTENSION-POINTS.md` — Phase 2 competitor research, market research, publish
- `docs/SCHEDULED-TASKS.md` — verbatim prompts for cloud agents / cron
- `docs/BUDGET.md` — model + call costs per operation
- `docs/QUERYING.md` — how to ask questions, recipe map, examples
- `references/guards.md` — Step-0 preamble (vault identity, capabilities, staleness, budget)
- `references/raw-note-spec.md` — raw post/account/analysis note shapes + frontmatter fields
- `references/hook-taxonomy.md` + `tone-taxonomy.md` — closed vocabularies, confidence rules
