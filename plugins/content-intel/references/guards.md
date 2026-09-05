# Step-0 guards

Every `ci-*` skill (except the two exceptions noted below) runs this preamble
verbatim, in order, before doing any domain work. Stop means: print the exact
message shown, do not proceed to the skill's own steps, and return control to
the user. Never skip a step because a later step "looks fine" — run them in
order since each one narrows what the later steps are allowed to assume.

## 0. CI_DRY_RUN check (read once, applies to every later step)

Before anything else, determine `dry_run`: true when `content-intel.config.yaml`
has `dry_run: true` OR the environment variable `CI_DRY_RUN=1` is set (either
one is sufficient). Hold this value for the rest of the run. When `dry_run` is
true, the skill must never call an a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names) tool for the rest of its
execution — every place this preamble or the skill body would call Composio,
call `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/dryrun_fixture.py <same args>`
instead, which serves canned fixture JSON from `tests/fixtures/composio/` shaped
like the real tool's response. Steps 1–5 below still run for real (they are
filesystem-only) so the dry run still exercises the guard logic.

## 1. Workspace config

```
Read ./content-intel.config.yaml
```

If the file does not exist in the current directory or any parent (same
resolution as `cilib.find_config`): stop and print exactly:

```
This directory is not a content-intel workspace. Run /ci-init.
```

Otherwise load it (`cilib.load_config`) and keep `vault_path`, `client_slug`,
`qmd_collection`, and `dry_run` in hand for the rest of the run.

**Exception:** `ci-init` does not run this step (it creates the config) and
does not run step 2 (there is no vault yet).

## 2. Vault identity guard

```
Read <vault_path>/_state/client.json
```

Compare `client.json.client_slug` to `content-intel.config.yaml.client_slug`.
If the file is missing, stop and print:

```
<vault_path>/_state/client.json is missing. Run /ci-init to re-scaffold, or
check vault_path in content-intel.config.yaml.
```

If the two slugs differ, stop and print:

```
Workspace/vault mismatch: this workspace's config points at client_slug
"<config slug>" but the vault at <vault_path> belongs to client_slug
"<client.json slug>". Refusing to mix client data. Fix vault_path in
content-intel.config.yaml, or run /ci-init in the right directory.
```

This guard exists so a copy-pasted or symlinked config can never make one
client's skill run write into another client's vault.

## 3. Capabilities gate

```
Read <vault_path>/_state/capabilities.json
```

**Missing file:** only `ci-init` and `ci-doctor` may proceed past this point
(they are the two skills that can run before capabilities exist — `ci-init`
never even reaches this step, so in practice this applies to `ci-doctor`
running for the first time). Every other skill stops and prints:

```
No _state/capabilities.json found. Run /ci-doctor first.
```

**Present:** read the `gates` object (`{ingest, onboard, analyze,
transcription, publish, inbox}`, each `ok | degraded | blocked`) and look up
the gate(s) this skill depends on:

| skill | gate(s) checked |
|---|---|
| ci-ingest | ingest; transcription only if the run will transcribe |
| ci-onboard | onboard, transcription |
| ci-analyze | analyze |
| ci-calendar | none (reads only, no gate required) |
| ci-ask, ci-status, ci-schedule | none |

Apply the gate table:

- **blocked** — stop and print:

  ```
  Gate "<gate>" is blocked (see CAPABILITIES.md). Run /ci-doctor to re-check,
  or fix the underlying Composio/account issue it describes.
  ```

- **degraded** — continue, but annotate: append a line to the skill's own
  output/log noting which gate is degraded and what that means for the data
  produced this run (e.g. "transcription degraded: IG Reel transcripts will be
  `transcript_status: missing` this run"). Any raw or analysis note the run
  produces under a degraded gate keeps going through the normal note-writing
  path — degraded is not a stop, it's a caveat that must show up in the note's
  `## Ingest Notes` / caveats section and in the skill's final summary.
- **ok** — continue silently.

## 4. Contract drift check

Resolve the wiki-pipeline plugin root (from `content-intel.config.yaml
wiki_pipeline_root`, or re-run `find_wiki_pipeline.py` if absent) and run:

```
python3 -c "
import sys; sys.path.insert(0, '<wiki_pipeline_root>/scripts')
import wikilib
c = wikilib.load_contract('<vault_path>')
print('ok' if not c.get('drift') else 'drift')
"
```

(Use the actual `wikilib.load_contract` signature/return shape from that
plugin's `scripts/wikilib.py` — this is a one-liner import, not a new script.)
If it reports drift (the vault's compiled `_state/contract.json` fingerprint
no longer matches `CLAUDE.md` + `@contract/*.md`), stop and print:

```
The vault's contract has drifted from the compiled _state/contract.json.
Recompile it: run /wiki-ingest <vault_path> and choose the preflight/recompile
option before continuing.
```

Do not attempt to patch or re-pin the contract yourself — only the human-
reviewed `/wiki-ingest` preflight path may do that.

## 5. Staleness check

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/staleness.py --vault <vault_path>
```

Exit codes: `0` fresh, `2` stale (days since last ingest > `--max-days`), `3`
no ingest has ever run (no `client.json` value and no raw post carries
`ingested_at`). On exit `2` or `3`, print the banner the script emits
**verbatim** (it names the last successful ingest date and days elapsed, or
states no ingest has ever run) and set `stale_data: true` in the frontmatter
of any `_raw/analysis/` note this run writes (so the atom it becomes carries
the caveat). `ci-analyze` additionally refuses outright (per its own doc)
when staleness exceeds 21 days rather than merely annotating — that stronger
rule lives in `skills/ci-analyze/SKILL.md`, not here; this guard only ever
annotates or prints the banner, never refuses on its own (except that exit
`3` means no ingest data exists at all, so any skill that requires raw posts
must treat it as a hard stop rather than merely annotating).

## 6. Budget reservation (Composio-calling skills only)

Skills that will call a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names) this run (`ci-ingest`, `ci-onboard`,
`ci-doctor`) — skip this step entirely for `ci-analyze`, `ci-calendar`,
`ci-ask`, `ci-status`, `ci-schedule`, which never call Composio — reserve
budget before making the first call:

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/budget.py --reserve <estimate> --vault <vault_path>
```

`<estimate>` is the skill's own worst-case call count for this run (see
`composio-conventions.md` call-counting rules and each skill's own doc for how
to compute it, e.g. `ci-ingest full` ≈ posts × (insights + comments) calls).
`budget.py` refuses (non-zero exit, JSON `{"ok": false, "reason": "..."}`) at
90% of `budget.composio_monthly_cap`; on refusal, stop and print the reason
verbatim plus "Composio budget is nearly exhausted this cycle; wait for reset
or raise composio_monthly_cap in content-intel.config.yaml." On success, log
actual calls made via `budget.py --log-call` as the skill runs (see
`composio-conventions.md`).

When `dry_run` is true (step 0), still call `budget.py --reserve` (it is a
local script, not Composio) but no `--log-call` happens since no real Composio
calls are made — `dryrun_fixture.py` calls do not count against budget.

## Order summary

0 (dry-run flag) → 1 (config) → 2 (vault identity) → 3 (capabilities gate) →
4 (contract drift) → 5 (staleness) → 6 (budget, if applicable) → skill body.
A stop at any step means nothing after it runs, including no partial writes.
