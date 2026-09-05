# content-intel workspace — {{name}}

This directory is the Claude Code workspace for the social-media client
**{{name}}** (`{{slug}}`). Config: `./content-intel.config.yaml`.
Vault: `{{vault_path}}` (a wiki-pipeline vault; qmd collection `{{slug}}`).

- Use the `/ci-*` skills for everything: `/ci-status`, `/ci-doctor`,
  `/ci-ingest`, `/ci-onboard`, `/ci-analyze`, `/ci-calendar`, `/ci-ask`.
- content-intel writes only `_raw/`, `_analytics/`, `_state/client.json`,
  `_state/capabilities.json`, `CAPABILITIES.md` and `hot.md` in the vault.
  Atoms are written only by `/wiki-ingest {{vault_path}}`.
- Never publish, reply, or message on the client's behalf. A brief is not
  approval to post.
- If Composio tools are missing, tell the user to add the server and run
  `/mcp` to authenticate, then `/ci-doctor`.
