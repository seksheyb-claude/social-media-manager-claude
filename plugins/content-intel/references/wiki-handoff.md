# Handoff to wiki-pipeline

content-intel produces raw notes and machine-computed numbers; it never writes
atoms and never touches the governed root or `_state/source-ledger.jsonl` —
that is wiki-pipeline's job, always through a human-reviewed `/wiki-ingest`
run. This file is what a `ci-*` skill prints and expects at the boundary.

## When to hand off

A skill hands off the moment it has finished writing raw notes (or analysis
raw notes) and has nothing further to compute:

- `ci-ingest full`/`refresh` — after `rollup.py` + `validate_raw.py` succeed.
- `ci-onboard` — after Wave 3 writes all onboarding analysis notes and sets
  `onboarded: true`.
- `ci-analyze` — after writing the week's report/insights/recommendations
  notes.
- `ci-calendar` — after writing the calendar note.

## Exact instruction text

Print, verbatim (substitute the real vault path):

```
Run /wiki-ingest <vault>
```

Never phrase this differently ("you should ingest now", "time to atomize") —
the literal command form is what a human or a scheduled-task prompt greps for
to know a handoff happened.

## What to expect from `/wiki-ingest`

- Batches of **≤40 raw notes** at a time — a large onboarding run (N=100
  posts plus several analysis notes) spans multiple batches; do not expect one
  `/wiki-ingest` invocation to clear everything in a single pass. Re-run it
  (same command) until it reports nothing left to atomize.
- **Checkpoint 1 is always human** — the pipeline stops after drafting atoms
  from a batch and shows them for approval; there is no `--auto` for this
  checkpoint in the current wiki-pipeline version, so a fully unattended
  scheduled run cannot get past it unattended (see `docs/SCHEDULED-TASKS.md`
  and plan item 1 — the weekly scheduled task stops here for one approval).
- **Checkpoint 2 auto-promotes** when the gates (`gates.py`: no unresolved
  edges vault-wide, no identity collisions) pass and nothing was flagged at
  Checkpoint 1 — no second human pause in the common case.
- Expect roughly 3–4 batches of ≤40 with 2 checkpoints each for a fresh
  `ci-onboard --posts 100` run (100 post notes + ~7 analysis notes ≈ 107 raw
  notes ÷ 40).

## How families map to contract sections

`/wiki-ingest` reads `_state/contract.json`'s `source_families`, which points
each `_raw/*` directory at the contract excerpt that governs it:

| raw family | contract section (excerpt_sections) | atom rule file |
|---|---|---|
| `_raw/instagram/`, `_raw/youtube/` | "Post rules" | `contract/sources/posts.md` |
| `_raw/account/` | "Account snapshot rules" | `contract/sources/account.md` |
| `_raw/analysis/` | "Analysis note rules" | `contract/sources/analysis.md` |
| `_raw/documents/` | "Document hazards" | `contract/sources/documents.md` |

Every raw note's directory tells the pipeline which excerpt to read; a note
placed in the wrong `_raw/*` directory is read under the wrong rules, so
content-intel scripts (`write_raw_post.py`, `refresh_raw.py`, and every
`_raw/analysis/*` writer in `ci-onboard`/`ci-analyze`/`ci-calendar`) must
always write to the directory the plan's raw-note-spec assigns — never a
sibling directory "because the content is similar."

## Running reconcile.py after promotion

After Checkpoint 2 promotes a batch of **post/story** raw notes into atoms,
run:

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/reconcile.py --vault <vault>
```

This diffs each newly-promoted post/story atom's frontmatter metrics and
attribution against the current raw-note truth, and re-derives the
`exemplifies` edges to pillar/hook/tone atoms. Any drift it finds (an atom
that promoted before a 30-day refresh landed, or an attribution the client
confirmed after promotion) is written to `hot.md` under "Flagged
Contradictions" / "Source Revisions" — never silently patched into the atom.
`ci-onboard` runs this once after its Wave-1 batches finish promoting;
`ci-analyze`/`ci-calendar` runs do not need it unless their own doc says so
(their raw notes are analysis notes, which supersede rather than drift).

## Using /wiki-audit and /wiki-doctor

- `/wiki-audit` — read-only vault health check (orphan atoms, dead wikilinks,
  stale-but-not-flagged decay, gate violations). Use it between scheduled
  ingests when something looks off, or monthly in place of a dedicated
  content-intel audit skill (Phase 1 has none — see
  `docs/EXTENSION-POINTS.md`).
- `/wiki-doctor` — wiki-pipeline's own environment/health check (not to be
  confused with content-intel's `ci-doctor`, which checks Composio
  capabilities). Run it if `/wiki-ingest` itself errors in a way that looks
  like a wiki-pipeline installation problem rather than a contract or data
  problem.

## qmd refresh

After a `/wiki-ingest` run promotes atoms (new ones, or atoms updated/
superseded in place), the qmd index must be refreshed before `/wiki-query` or
`ci-ask` can see the change:

```
qmd update
qmd embed -c <collection>
```

`<collection>` is `content-intel.config.yaml.qmd_collection`, the same value
stored in the vault's `_state/extract-pairs.json.qmd_collection`. Run both
commands in sequence (`update` re-scans changed files; `embed` re-computes
embeddings for the named collection only — running `embed` without a fresh
`update` re-embeds stale content). If `qmd` is not on PATH, this is a setup
gap from `/ci-init`, not something a skill should silently skip — surface it
in the skill's summary output so the user knows queries may be answering from
a stale index.

## The rule

content-intel **never** writes:

- anything under the vault's governed root (`<slug>/accounts/`, `posts/`,
  `stories/`, `snapshots/`, `pillars/`, `hooks/`, `tones/`, `personas/`,
  `audience-insights/`, `insights/`, `recommendations/`, `briefs/`, `reports/`,
  `baselines/`, `voice/`, `documents/`) — that is `promote_batch.py`'s job
  alone, invoked only through `/wiki-ingest`.
- `_state/source-ledger.jsonl` — wiki-pipeline's change-detection ledger;
  content-intel scripts read raw notes but never touch this file.

Every content-intel skill's write surface is `_raw/*`, `_analytics/*`,
`_state/client.json` / `capabilities.json` (its own state, not the ledger),
`hot.md` (append-only, "Open Questions" section), and workspace files
(`content-intel.config.yaml`, `CLAUDE.md`, `.claude/settings.json`) at
`ci-init` time only.
