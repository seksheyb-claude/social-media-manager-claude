# Architecture

content-intel's design separates concerns across three principle layers: **skills orchestrate**, **agents parallelize**, **data flows raw → atoms → queries**.

## Skills orchestrate; agents parallelize

### Orchestration (inline skills)

Most work happens in inline skills that call Composio, scripts, and the wiki-pipeline plugin. Inline means:
- No agent spawning; all work in one turn
- Bounded output; no intermediate bulkiness
- Strong error handling; skill can stop on Composio errors

**Orchestration skills:**
- **ci-init** — scaffold + render + validate + pin contract
- **ci-doctor** — probe + record capabilities + write gates
- **ci-ingest** — discover + fetch + classify + validate → list of N raw notes ready for `/wiki-ingest`
- **ci-onboard** (opus orchestrator) — fans out two wave operations via agents, then synthesizes (inline)
- **ci-analyze** — compute stats (inline), run conditional deep-dives (agents), write report + insights + recommendations
- **ci-calendar** — read atoms, qmd query, render briefs (inline)
- **ci-ask** — recipe selection + qmd query + answer synthesis (inline)

### Parallelization (agent workers)

When work fans out over independent items AND intermediate output is bulky (raw notes, comment analyses), spawn agents:

| Agent | Trigger | Input | Output | Contract |
|-------|---------|-------|--------|----------|
| `ci-raw-worker` | `ci-ingest` backfill, `ci-onboard` Wave 1 | manifest: ≤6 rows (content_id, platform, …) | ≤6 raw post notes (or notes with `ingest_status: partial` on error) | Mechanical: fetch → render; no synthesis |
| `ci-comment-miner` | `ci-onboard` Wave 2, `ci-analyze` A | ≤20 raw post paths | 1 `_raw/analysis/<date>-audience-<slice>.md` (pain points, questions, roles, sentiment, language bank) | Counts + evidence links only; no persona re-synthesis |
| `ci-deep-dive` | `ci-analyze` B (conditional) | 1 question + ≤8 raw/atom paths | ≤400-word finding: evidence quotes, `[[links]]`, confidence, falsifier | Read-only; no new metric computation |

Agents run concurrently (≤4 per skill) and report back. The orchestrator skill collates their outputs and continues.

---

## Data flow: raw → atoms → queries

### Layer 1: Raw notes (produced by content-intel)

**Location:** `_raw/instagram/`, `_raw/youtube/`, `_raw/account/`, `_raw/analysis/`, `_raw/documents/`

**Shape:** Markdown with YAML frontmatter. Every raw note carries:
- **Identity:** content_id, platform, format, published, handle, etc.
- **Inferred classification:** pillar, hook_type, tone (each with confidence ≤1.0)
- **Metrics:** canonical IG/YT names, nulls OK, ratios pre-derived, 7d/30d snapshots
- **Refresh schedule:** next_refresh_at, metrics_age (24h|7d|30d|final)
- **Body:** Profile, Caption, Transcript, Metrics table, Comments, Attribution (inferred), Ingest Notes

**Versioning:** Every raw note is timestamped (`extracted_at`, `metrics_age`). The source ledger (`_state/source-ledger.jsonl`) tracks file_path → sha (body only, frontmatter excluded) for change detection.

**Refresh rule:**
- **24h refresh:** Posts <24h old — fetch new insights, update frontmatter only (invisible to change detection)
- **7d refresh:** Posts <7d old — fetch new insights, snapshot metrics in body table, update frontmatter only
- **30d final refresh:** Posts 24–30d old — fetch final metrics, **rewrite `## Metrics` body completely** (body change detected) → `/wiki-ingest` treats as revision, supersedes the post atom in place, keeps edges
- **Beyond 30d:** No further refreshes; metrics are final

### Layer 2: Atoms (produced by /wiki-ingest)

**Location:** `<slug>/posts/`, `<slug>/pillars/`, etc. (governed root)

**Categories (14):**
- **Identity:** account, pillar, hook, tone, persona
- **Content:** post, story, snapshot
- **Analysis:** audience-insight, insight, recommendation, brief, report, baseline, voice-guide, document

**Edge types:** related_to, derived_from, exemplifies, supports, contradicts, supersedes

**Engagement hub:** Posts exemplify pillars (1–many); pillars, hooks, tones, audience-insights are cross-referenced via edges.

**Lifecycle:**
- **draft** — until first `/wiki-ingest` Checkpoint 1 approval; `inferred_heading` section carries unconfirmed classification + reasoning
- **verified** — after attribution confirmation (user ticks checkbox in report); `## Attribution` section contains only confirmed classifications

**Frontmatter inheritance:** Post atoms copy the raw note's frontmatter fields verbatim (content_id, platform, format, pillar, hook_type, tone, metrics, confidence, etc.). This ensures atoms remain queryable by derived metrics and retain the raw note's refresh state.

### Layer 3: Queries (via /wiki-query + qmd)

**Tools:**
- `mcp__qmd__query` — hybrid (lex + vec + hyde), scoped to collection (`<slug>`)
- `mcp__qmd__get`, `mcp__qmd__multi_get` — fetch full atoms by path
- `/ci-ask <question>` — recipe selection + qmd query + answer with citations

**Recipes (5 types, see references/query-recipes.md):**
1. Content-type × engagement: "Which content type gets more comments?" → posts by format, compare metrics
2. Audience × content: "What audience engages with educational content?" → audience-insight + post + pillar atoms
3. Tone × engagement: "Does contrarian hook work on Reels?" → hook + tone + post atoms
4. What next: "What should I build next?" → recommendation + insight atoms + baseline comparison
5. Calendar: "When should I post?" → brief atoms + account snapshots (online-activity hours)

Every answer cites sources with wikilinks (e.g., `[[<slug>/posts/ig-123…]]`).

---

## Refresh lifecycle and metrics staleness

### Refresh windows

Every post has a `next_refresh_at` timestamp. The `due_refresh.py` script lists posts due in each window:

```
Due 24h (posts <24h old, not yet refreshed):
  - ig-2026-09-05-123  (published 2026-09-05 14:22)
  - ig-2026-09-05-456

Due 7d (posts 24h–7d old, not yet 7d-refreshed):
  - ig-2026-09-03-789  (published 2026-09-03 10:00)

Due 30d (posts 24h–30d old, ready for final refresh):
  - ig-2026-08-29-012  (published 2026-08-29 09:00)
```

The 24h/7d/30d transition is derived automatically from `next_refresh_at` and
each post's `published` timestamp (see `skills/ci-ingest/references/refresh-slots.md`)
— there is no `--window` flag; the caller always invokes the same command:

```
refresh_raw.py --vault V --content-id ig-123 --metrics '{"views": ..., ...}' [--fetched-at ISO]
```

### Frontmatter-only refresh (24h, 7d)

When the post is due for its 24h or 7d bucket:
- Fetches latest insights from Composio
- Updates raw frontmatter fields: `views`, `likes`, `comments`, `saves`, `shares`, `engagement_rate`, etc.
- Does NOT change body (no H2 rewrite)
- Sets `metrics_age: 24h` or `metrics_age: 7d` (never regresses), updates `next_refresh_at`
- Body SHA unchanged → `/wiki-ingest` sees no change, skips re-atomization

### Body rewrite (30d final)

When the post is due for its 30d (final) bucket:
- Fetches final metrics from Composio
- Rewrites entire `## Metrics` table (columns: `metric | 24h | 7d | latest` — see `cilib.render_metrics_table`)
- Sets `metrics_age: 30d`, `metrics_final: true`, `next_refresh_at: null` (no further refreshes — there is no separate `"final"` metrics_age value; finality is tracked only by the `metrics_final` boolean)
- Body SHA changes → `/wiki-ingest` detects revision, re-atomizes the post atom (keeps edges, updates frontmatter)

### Metrics are never re-derived

Content-intel computes ratios ONCE at ingest (`derive_metrics.py`):
- `engagement_rate = (likes + comments + saves + shares) / views`
- `engagement_rate_reach = interactions / reach`
- `like_rate`, `comment_rate`, `save_rate`, `share_rate` (individual rates)
- `hook_rate = 1 - skip_rate` (Reels) or `yt_retention_30s` (YouTube)
- `retention_rate = min(1, avg_watch / duration)` (YouTube)
- `conversion_rate = follows / views` (null on Reels, null if follows unavailable)
- `views_per_follower`, `engagement_index` (vs baseline median)

These ratios are:
- **Stored in frontmatter at ingest time**
- **Copied into `## Metrics` table verbatim** (never recomputed)
- **Copied into the atom frontmatter verbatim** when atomized
- **Used in weekly reports** via `report_stats.py` (which reads raw notes, never atoms)

Weekly stats are always fresh from the raw layer. If metrics drift after atomization, `reconcile.py` flags the mismatch in `hot.md ## Flagged Contradictions`.

---

## Attribution loop: inferred → confirmed → verified

### Inferred (at ingest)

When a raw post note is first written:
- `pillar`, `hook_type`, `tone` are set by decision tables (closed vocabularies + confidence rules in `hook-taxonomy.md`, `tone-taxonomy.md`)
- Each has a `*_confidence ≤ 1.0` (e.g., `hook_type_confidence: 0.85`)
- `attribution: inferred`
- Raw frontmatter is frozen: these fields never change until atomization

### In the atom (draft)

`/wiki-ingest` reads the raw note and writes an atom (via contract rules):
- Frontmatter: `pillar`, `hook_type`, `tone`, `*_confidence` copied verbatim
- Body: `## Attribution (inferred)` section with the reasoning
- Edges: `exemplifies` → pillar, hook, tone atoms
- Lifecycle: `draft` (unconfirmed)

An `inferred_heading` forces `lifecycle: draft` until confirmation.

### Confirmation (weekly report)

`ci-analyze` writes a weekly report raw note with:

```markdown
## Attribution To Confirm

- [ ] ig-2026-09-01-123 | pillar=Mindset | hook=contrarian | tone=direct | "Your morning routine"
- [ ] ig-2026-09-02-456 | pillar=Habits | hook=story | tone=storytelling | "Day in my life"
…
- [ ] ALL
```

The user opens Obsidian, reviews each post in its context, and ticks the checkboxes:

```markdown
- [x] ig-2026-09-01-123 | pillar=Mindset | hook=contrarian | tone=direct | "Your morning routine"
- [ ] ig-2026-09-02-456 | pillar=Habits | hook=story | tone=storytelling | "Day in my life"
…
- [x] ALL
```

### Confirmed (flows back)

Before the next `/wiki-ingest`, the ticked lines are extracted and applied:
- The raw post note's frontmatter is updated: `attribution: confirmed`, the ticked classification is written into frontmatter
- The raw post note's body `## Attribution` section is rewritten from inferred reasoning to confirmed facts
- Body SHA changes → `/wiki-ingest` re-atomizes the post with confirmed data

In the atom:
- Frontmatter: `attribution: confirmed`
- Body: `## Attribution` (confirmed, no longer inferred)
- Lifecycle: `verified` (confirmed, no longer draft)

---

## Budget and call patterns

### Monthly call budget

Per client:

| Operation | Composio calls | Frequency |
|-----------|---|---|
| Full ingest (new posts) | ≈6–10 per post | weekly |
| Refresh (metrics only) | ≈2–3 per post | daily (24h, 7d, 30d) |
| Comments (1 page/50) | ≈1 per post | first ingest + 24h refresh |
| Transcribe (Deepgram URL) | ≈1 per Reel | first ingest |
| Account snapshot (weekly) | ≈3 | weekly |
| **Steady-state weekly** | ≈16 | (5–10 new posts + metric refreshes) |
| **Steady-state daily** | ≈5 | (refresh metrics on 1–2 posts) |
| **Monthly steady-state** | ≈250 | (weekly × 4 + daily × 20) |

Onboarding 100 posts:
- Backfill (10–15 calls per post, parallel) ≈ 1000–1500, batched in waves with 429-backoff
- Comments ≈ 50–100 (1 page per post)
- Transcripts ≈ 20–40 (Reels only)
- First account snapshot ≈ 3
- **Onboarding total** ≈ 300–400 calls (parallel agents reduce wall-clock time)

**Free tier (20K calls/month) ≈ 50 clients onboarding in parallel, or ≈ 80 steady-state clients.**

### Budget rules

- **all() list calls** — fetch all fields in one Composio call (user media insights, comments list, etc.)
- **YT 50-id batches** — YouTube video details, captions list; chunk large requests
- **No concurrent calls > 10** — backoff at 429 (defer 15 min, skip that platform for the day)
- **Freeze at 30d** — no refresh after final metrics are written; `metrics_final: true` → no further calls
- **1 comment page per post** — 50 comments max per post (one `comments_per_post` call)
- **No re-transcription** — Deepgram has a max-2 retry policy; failing transcripts are logged and retried at next ingest
- **One metrics snapshot per post per window** — 24h, 7d, 30d snapshots coexist in the `## Metrics` table; no overwriting

---

## Error handling and recovery

### Per-post error (ingest continues)

If one post fails during `/ci-ingest`, the raw note is still written with:
```yaml
ingest_status: partial
```

The manifest returned to the user lists:
- Success: 45 notes
- Partial: 3 notes (reasons: Deepgram timeout, transcript_source=none, …)
- Failed: 0 notes

The skill continues to the next post. Next scheduled run will retry.

### Platform error (platform deferred)

If Composio returns 429 (rate limit) for Instagram:
- Skip remaining IG posts for this run
- YouTube posts continue
- Print: "Instagram rate-limited; deferring. Try again at <time>."
- The skill completes YouTube posts and returns.

### Auth error (abort)

If Composio returns 401 (invalid token):
- Abort immediately; print: "Composio auth failed. Run /mcp auth to re-authorize."
- No partial notes written for that post

### Metrics expiry (no refresh)

If a post is >30 days old and metrics are final:
- `next_refresh_at: null`
- `due_refresh.py` omits it
- No further Composio calls for that post

---

## Testing the lifecycle

1. **Unit tests** (`pytest test_scripts.py`) cover:
   - `derive_metrics.py` (nulls, ms→s, reels conversion null, ratios)
   - `write_raw_post.py` (frontmatter rendering, body sections)
   - `refresh_raw.py` (7d frontmatter-only vs 30d body rewrite; body SHA changes)
   - `due_refresh.py` (windows: 24h, 7d, 30d; timestamps)
   - `report_stats.py` (min-n thresholds; format×metric, hook×metric)
   - `baseline.py` (medians, p75, format-class windows)
   - `reconcile.py` (drift detection: raw metrics vs atom frontmatter)

2. **Contract test:**
   ```bash
   python3 init_vault.py tests/scratch-vault <slug> …
   python3 -m pytest tests/test_scripts.py::test_contract
   ```
   Validates: contract compiles, golden atoms pass `validate_atom.py` + `gates.py`

3. **Dry-run golden:**
   ```bash
   CI_DRY_RUN=1 /ci-ingest full --dry-run
   python3 scripts/validate_raw.py
   diff _raw/ tests/golden/raw/
   ```
   Verifies: zero Composio calls, raw notes match fixtures

4. **Live onboarding (first client):**
   - `/ci-init` → `/ci-doctor` → `/ci-ingest full --limit 5` → open in Obsidian
   - Check: 5 raw post notes in `_raw/instagram/`
   - `/wiki-ingest <vault>` → Checkpoint 1 → approve
   - Check: 5 post atoms in `<slug>/posts/`, edges resolve
   - `/ci-ask "which format got most engagement?"` → answer cites atoms

---

## See also

- `references/raw-note-spec.md` — exact frontmatter schema
- `references/hook-taxonomy.md`, `tone-taxonomy.md` — decision tables + confidence rules
- `references/composio-conventions.md` — error handling, call patterns
- `references/wiki-handoff.md` — `/wiki-ingest` checkpoint flow
- `docs/BUDGET.md` — model costs per operation
- `docs/QUERYING.md` — 5 query recipes
