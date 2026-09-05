---
description: Initialize a new client workspace, vault, and Composio config.
argument-hint: none
---

Invoke the ci-init skill to scaffold a new social-media content vault and configure the workspace for a single client. This skill asks for client name, Instagram handle, YouTube handle, timezone, and goals; discovers the wiki-pipeline plugin; creates the vault directory structure with contract and templates; initializes qmd collection; and detects/pins Composio MCP. Run this once per client, then restart the session and proceed to /ci-doctor.

Any extra context the user passed: $ARGUMENTS
