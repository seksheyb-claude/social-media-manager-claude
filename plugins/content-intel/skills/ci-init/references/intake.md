# Intake questions and slug derivation

## Questions to ask, in order

Ask these in the chat, one at a time or as a short batch — never proceed to
scaffolding until every answer is in hand. **Never guess a handle.** If the
user says "same as before" or gives a partial answer, ask them to state the
full handle explicitly; a wrong handle silently points `ci-doctor`/`ci-ingest`
at the wrong Composio-connected account for the rest of the client's life.

1. **Client display name** — the human-readable name used in prose and vault
   titles (e.g. "Apoorva"). This becomes `{{name}}`.
2. **Instagram handle** — without or with a leading `@` (stripped either way).
   If the client has no Instagram presence, ask them to say so explicitly
   ("none") rather than leaving it blank — `init_vault.py --ig-handle` is
   required, so a client truly absent on IG still needs a placeholder handle
   the user confirms in words (e.g. `none`); do not invent one yourself.
3. **YouTube handle** — same rule: explicit value or explicit "none", never
   inferred from the Instagram handle or the display name.
4. **Timezone** — IANA form (e.g. `Asia/Kolkata`). Ask for it explicitly; do
   not default from locale or infer from handle/country guesses.
5. **Goals** — one or two sentences on what the client wants from
   content-intel (grow saves, find what to post next, understand audience,
   etc.). Free text; stored later in `_state/client.json`'s eventual brief
   step (`ci-onboard` Phase A), not written by `ci-init` itself — `ci-init`
   only needs it to sanity-check the vault is being built for the right
   purpose, so surface it back to the user in the confirmation but do not
   invent a schema field for it here.
6. **Vault location** — propose a default (below) and let the user confirm or
   override it. Never silently write into an existing, unrelated directory.

## Slug derivation

`client_slug` must satisfy `schema/config.schema.json`'s `client_slug`
pattern (also what `ci_config.py --validate` checks): `^[a-z0-9_-]+$`,
1-50 characters (lowercase alphanumeric, hyphens, or underscores).

Derive a candidate from the client display name:

1. Lowercase the name.
2. Replace any run of characters that are not `[a-z0-9]` with a single `-`.
3. Strip leading/trailing `-`.
4. Truncate to 50 characters (re-strip a trailing `-` left by truncation).
5. If the result does not start with `[a-z0-9]` (e.g. it was all
   punctuation), fall back and ask the user to supply a slug directly.

Example: `"Apoorva / alllove.in"` → lowercase `"apoorva / alllove.in"` →
punctuation runs collapsed → `"apoorva-alllove-in"`.

**Always show the derived slug to the user and let them override it before
scaffolding** — it becomes the qmd collection name, the governed-root
directory name, and a filename stopword for the life of the vault; changing
it later means re-scaffolding.

## Vault path default

Default: `~/Obsidian/<ClientNameNoSpaces>` where `<ClientNameNoSpaces>` is the
display name with internal whitespace removed (e.g. "Apoorva" stays
"Apoorva"; "Jane Doe" becomes "JaneDoe"). Show this default to the user and
let them override it. Expand `~` before passing `--vault` to `init_vault.py`
(the script itself also expands and resolves it, but confirm the literal path
back to the user in plain text, not `~`-shorthand, so there is no ambiguity
about which directory will be created).

## Confirmation before scaffolding

Before running `init_vault.py`, restate back to the user, in one block:

```
client_name:  <name>
client_slug:  <slug>
ig_handle:    <handle or "none">
yt_handle:    <handle or "none">
timezone:     <tz>
vault_path:   <resolved absolute path>
```

Only proceed once the user confirms this block (or edits and re-confirms).
This is a distinct, earlier confirmation from the contract-pinning approval
in the main procedure — get this one first, since it decides where anything
gets written at all.
