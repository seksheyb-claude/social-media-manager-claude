# Rendering workspace files

`ci-init` writes three files into the **current working directory** (the
Claude Code workspace, not the vault): `./content-intel.config.yaml`,
`./CLAUDE.md`, `./.claude/settings.json`. Each is rendered from a template in
`${CLAUDE_PLUGIN_ROOT}/templates/` by literal `{{placeholder}}` substitution —
the same style `init_vault.py` uses for vault templates, but these three are
never touched by `init_vault.py` itself, so `ci-init` renders them directly
(Read the template, do a string-replace pass, Write the result).

## Template → destination → placeholders

| template | destination | placeholders present |
|---|---|---|
| `templates/content-intel.config.template.yaml` | `./content-intel.config.yaml` | `{{slug}}`, `{{name}}`, `{{vault_path}}`, `{{timezone}}`, `{{wiki_pipeline_root}}`, `{{ig_handle}}`, `{{yt_handle}}` |
| `templates/CLAUDE.workspace.md` | `./CLAUDE.md` | `{{name}}`, `{{slug}}`, `{{vault_path}}` |
| `templates/settings.workspace.template.json` | `./.claude/settings.json` | `{{vault_path}}`, `{{plugin_root}}`, `{{wiki_pipeline_root}}` |

## Substitution values

- `{{slug}}` — the confirmed `client_slug` from the intake step.
- `{{name}}` — the confirmed `client_name` (quoted as-is in YAML; the template
  already carries the surrounding quotes where needed — do not add extra
  quoting).
- `{{vault_path}}` — the resolved absolute vault path (no `~`).
- `{{timezone}}` — the confirmed IANA timezone.
- `{{wiki_pipeline_root}}` — the absolute path `find_wiki_pipeline.py` printed.
- `{{ig_handle}}` / `{{yt_handle}}` — handles with any leading `@` stripped
  (same normalization `init_vault.py` applies), or the literal string `none`
  if the client has no presence on that platform.
- `{{plugin_root}}` — the **literal string** `${CLAUDE_PLUGIN_ROOT}`, written
  verbatim into `settings.json` (do not resolve it to an actual filesystem
  path — Claude Code expands `${CLAUDE_PLUGIN_ROOT}` itself when it reads
  permissions entries, so substituting a concrete path here would break the
  moment the plugin is reinstalled elsewhere).

Every other line in these three templates is already literal (e.g.
`ig_user_id: null`, the `deny` list in `settings.json`) — copy those bytes
through unchanged; do not invent additional placeholders.

## Directory creation

`./.claude/settings.json` needs `./.claude/` created first if the workspace
has no `.claude/` directory yet — create the parent directory, then write the
file. Do not touch any other file already present under `./.claude/` (e.g. an
existing `settings.local.json`).

## Refuse-unless---reconfigure rule

Before rendering anything, check whether `./content-intel.config.yaml`
already exists in the current directory (not a parent — this check is
directory-exact, unlike `cilib.find_config`'s upward search, because
`ci-init` is specifically about *this* workspace). If it exists and the
user's invocation did not include `--reconfigure` in `$ARGUMENTS`, stop and
print:

```
./content-intel.config.yaml already exists — this directory is already a
content-intel workspace for client_slug "<existing slug>". Re-run with
/ci-init --reconfigure to overwrite it, or open a different directory for a
new client.
```

Read the existing file's `client_slug` first so the message names it. With
`--reconfigure` present, proceed through the full procedure again (re-running
intake) and overwrite all three workspace files; `init_vault.py` itself is
still idempotent and additive (never overwrites vault content unless
`--force`), so a reconfigure of the workspace files does not by itself
touch an existing vault's `_raw/`, `_state/contract.json`, or governed root —
only re-run `init_vault.py` with `--force` if the user explicitly wants the
vault's contract/templates re-scaffolded too.

## Detecting Composio

Check whether any tool named a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names) is available in the current
session's tool list (or resolvable via `ToolSearch` with a query like
`"composio"`). If none is found — the `.mcp.json` server isn't registered
for this session, or it is registered but not yet authenticated — print,
verbatim, both lines:

```
claude mcp add --transport http composio https://connect.composio.dev/mcp
```

followed by:

```
Then run /mcp to authenticate.
```

This is a print-only step: `ci-init` never attempts to add or authenticate
the MCP server itself. If a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names) tools ARE already present,
skip this block entirely — do not print the add command redundantly.

## qmd setup

Check `command -v qmd` (or equivalent: attempt to run `qmd --version`; a
nonzero exit / "command not found" means qmd is not on PATH).

**If `qmd` is on PATH**, run in order:

```
qmd collection add <vault_path> --name <slug>
qmd update
qmd embed -c <slug>
```

**If `qmd` is NOT on PATH**, do not attempt any `qmd` command. Print, verbatim
(substituting the real vault path and slug):

```
qmd is not installed. Install it, then run:
  npm install -g @tobilu/qmd
  qmd collection add <vault_path> --name <slug>
  qmd update
  qmd embed -c <slug>
Also install the qmd MCP plugin so /wiki-query and /ci-ask can reach it:
  claude plugin marketplace add tobi/qmd
  claude plugin install qmd@qmd
```

Either way, the resulting `qmd_collection` value written into
`content-intel.config.yaml` is always `<slug>` (matches
`_state/extract-pairs.json.qmd_collection`, which `init_vault.py` already
wrote) — `ci-init` does not need to wait for qmd to actually be installed
before finishing; missing qmd is a caveat for the final summary, not a stop.

## Host differences (Claude Code vs Cowork)

- **Claude Code**: `.claude/settings.json` is honoured; Composio comes from the
  plugin's `.mcp.json` and is authenticated once with `/mcp`. Approve the
  connector's tool prompts the first time `ci-doctor` runs if the allow-list
  does not match your prefix.
- **Cowork**: `.claude/settings.json` is ignored (Cowork has its own folder
  permissions). Composio is a claude.ai connector, so its tools carry a
  connector-uuid prefix; nothing else changes. The client folder you pick in
  Cowork is the workspace: keep `content-intel.config.yaml` and `CLAUDE.md`
  at its root.
