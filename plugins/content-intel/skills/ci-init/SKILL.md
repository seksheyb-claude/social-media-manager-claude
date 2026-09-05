---
name: ci-init
description: Bootstrap a new content-intel client workspace — intake a client's name/handles/timezone/goals, scaffold a wiki-pipeline vault via init_vault.py with a human-approved pinned contract, set up the qmd collection, and render the workspace's content-intel.config.yaml/CLAUDE.md/.claude/settings.json. Run once per new client, before any other /ci-* skill.
model: sonnet
---

Bootstraps one content-intel client workspace: a fresh directory becomes a
Claude Code workspace pointed at a brand-new wiki-pipeline vault, with its
contract drafted, shown, and explicitly approved before it is pinned, plus a
qmd collection and the three workspace files every other `/ci-*` skill's
guards (`references/guards.md`) depend on. This is the one skill allowed to
run with no config and no vault yet — every other skill refuses until this
one has completed successfully.

**Trigger:** the `/ci-init` command, or the user asking to set up
content-intel / onboard a new client / point this directory at a new vault.

## Step 0 — guards (exception)

`references/guards.md` names `ci-init` as an explicit exception: it does not
run Step 1 (workspace config — there is no config yet, `ci-init` creates it)
or Step 2 (vault identity — there is no vault yet). Do not read
`content-intel.config.yaml` or any vault file before Step 1 below. The only
guard-like check `ci-init` performs is its own refuse-unless-`--reconfigure`
rule (Step 1 below), which is specific to this skill, not the shared preamble.

## Procedure

1. **Refuse-if-configured check.** Check whether `./content-intel.config.yaml`
   exists in the current directory. If it exists and `$ARGUMENTS` does not
   contain `--reconfigure`, stop and print the exact message in
   `references/workspace-files.md` ("Refuse-unless---reconfigure rule"),
   naming the existing `client_slug`. Otherwise continue (a `--reconfigure`
   run re-does every step below, including intake).

2. **Intake.** Ask the questions in `references/intake.md` in order — client
   name, Instagram handle, YouTube handle, timezone, goals, vault location —
   **never guessing a handle or timezone**. Derive `client_slug` per that
   file's algorithm, show the derived slug and the default vault path, and
   let the user override either. Restate the full confirmation block from
   `references/intake.md` and get explicit confirmation before scaffolding
   anything.

3. **Locate wiki-pipeline.**
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/find_wiki_pipeline.py
   ```
   On exit 1 (not found), stop and print the script's own stderr message
   verbatim (it already names the install options and `WIKI_PIPELINE_ROOT`).
   On success, keep the printed path as `wiki_pipeline_root`.

4. **Draft the vault and contract, unpinned.**
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/init_vault.py \
     --vault <vault_path> --slug <slug> --name "<name>" \
     --ig-handle <ig_handle> --yt-handle <yt_handle> \
     --timezone <timezone> --wiki-root <wiki_pipeline_root> --no-pin
   ```
   This scaffolds the vault tree, renders `CLAUDE.md` + `contract/**`,
   `hot.md`, `CAPABILITIES.md`, `_state/` (client.json, extract-pairs.json,
   capabilities scaffold), and writes `_state/contract.json` with
   `"fingerprint": null` (drafted, not pinned — `--no-pin` is what keeps it
   unpinned). Read the JSON result; if `contract_files_missing` is non-empty,
   stop and show it to the user — the contract references a file the
   template tree didn't produce, which is a template bug, not something to
   patch by hand.

5. **Show the draft for approval.** Read and show the user, together:
   - `<vault_path>/_state/contract.json` (the drafted manifest — note
     `"fingerprint": null`), and
   - the rendered contract tables it compiles from: `<vault_path>/CLAUDE.md`,
     `<vault_path>/contract/note-format.md`, `enforcement.md`, `hazards.md`,
     `atoms.md`, and `contract/sources/*.md`.

   Ask explicitly: does this contract look right for this client (categories,
   floors, section names, identity categories, edge types)? This is a
   distinct approval from the intake confirmation in Step 2 — do not skip it
   because Step 2 was already confirmed. Do not proceed to Step 6 without an
   explicit yes; if the user asks for changes, edit the affected
   `contract/*.md` file(s) directly (never `_state/contract.json` by hand),
   then re-run Step 4 with `--force --no-pin` to re-render and re-draft
   before asking again.

6. **Pin the contract.** Once approved, re-run the same command WITHOUT
   `--no-pin`, adding `--force` (required because `_state/contract.json`
   already exists from Step 4 and `init_vault.py` only re-renders an existing
   file under `--force`; re-rendering identical template content is a no-op
   everywhere except the contract, which now gets its fingerprint computed
   and written):
   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/init_vault.py \
     --vault <vault_path> --slug <slug> --name "<name>" \
     --ig-handle <ig_handle> --yt-handle <yt_handle> \
     --timezone <timezone> --wiki-root <wiki_pipeline_root> --force
   ```
   Confirm the result JSON shows `"contract_pinned": true` and
   `"contract_files_missing": []`. If `contract_pinned` is `false`, stop and
   show the result to the user — `wikilib.contract_source_fingerprint` failed
   to compute a fingerprint, which is a wiki-pipeline-side problem to
   diagnose before continuing (do not retry blindly).

7. **qmd setup.** Follow `references/workspace-files.md` ("qmd setup"): if
   `qmd` is on PATH, run `qmd collection add <vault_path> --name <slug>`,
   `qmd update`, `qmd embed -c <slug>` in order; otherwise print the install
   block from that file verbatim. Either way this is non-blocking — note the
   outcome for the final summary.

8. **Render workspace files.** Per `references/workspace-files.md`, render
   `templates/content-intel.config.template.yaml` → `./content-intel.config.yaml`,
   `templates/CLAUDE.workspace.md` → `./CLAUDE.md`, and
   `templates/settings.workspace.template.json` → `./.claude/settings.json`
   (creating `./.claude/` first if absent), substituting every `{{...}}`
   placeholder listed in that file's table — `{{plugin_root}}` becomes the
   literal string `${CLAUDE_PLUGIN_ROOT}`, never a resolved path.

9. **Detect Composio.** Per `references/workspace-files.md` ("Detecting
   Composio"): if no a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names) tool is available this session,
   print the `claude mcp add --transport http composio
   https://connect.composio.dev/mcp` line followed by "Then run /mcp to
   authenticate." verbatim. Skip this block if Composio tools are already
   present.

10. **Final summary.** Print a short summary: vault path, client_slug, which
    files were created (from the `init_vault.py` result's `created`/`skipped`
    lists) vs. already existed, contract pinned yes/no, qmd status, Composio
    status. End every run — success or not — with the exact next step:
    ```
    Restart Claude Code in this directory, then run /ci-doctor.
    ```

## Output format

A short prose/bullet summary (not JSON) covering: client_slug, vault_path,
contract_pinned, qmd status, Composio status, and the three workspace files
written. Always end with the literal line from Step 10.

## Failure handling

- Any `init_vault.py` or `find_wiki_pipeline.py` non-zero exit: show the
  script's own message verbatim, do not retry with different arguments on
  your own judgment, ask the user how to proceed.
- User declines the contract at Step 5: stop there. Do not pin, do not render
  workspace files, do not print the `/ci-doctor` next step — nothing after an
  unapproved contract is safe to build on. Tell the user the vault was
  scaffolded (unpinned) and ask what to change.
- Config already exists without `--reconfigure`: stop at Step 1, print the
  message, do nothing else — no partial writes.

## References

| file | holds |
|---|---|
| `references/intake.md` | exact intake questions, slug-derivation algorithm, vault-path default, the pre-scaffold confirmation block |
| `references/workspace-files.md` | template→destination→placeholder table for the three workspace files, the refuse-unless-`--reconfigure` message, Composio detection, qmd install/setup commands |
| `../../references/guards.md` | Step-0 preamble every other skill runs (ci-init's exception is noted at Step 0 above) |
