#!/usr/bin/env python3
"""Locate the wiki-pipeline plugin root (the directory holding scripts/wikilib.py
and .claude-plugin/plugin.json with name wiki-pipeline). Prints the path.

Search order: $WIKI_PIPELINE_ROOT, the workspace config, ~/.claude/plugins
(cache + marketplaces), Cowork's local-agent-mode plugin dirs, ~/IdeaProjects.
Exit 1 when not found."""
import json
import os
import sys
from pathlib import Path


def is_root(p):
    p = Path(p)
    pj = p / ".claude-plugin" / "plugin.json"
    if not (pj.exists() and (p / "scripts" / "wikilib.py").exists()):
        return False
    try:
        return json.loads(pj.read_text()).get("name") == "wiki-pipeline"
    except Exception:
        return False


def candidates():
    env = os.environ.get("WIKI_PIPELINE_ROOT")
    if env:
        yield Path(env).expanduser()
    home = Path.home()
    roots = [home / ".claude" / "plugins", home / "Library" / "Application Support" / "Claude",
             home / "IdeaProjects"]
    for r in roots:
        if not r.exists():
            continue
        for pj in r.rglob(".claude-plugin/plugin.json"):
            yield pj.parent.parent


def main():
    seen = set()
    hits = []
    for c in candidates():
        c = c.resolve()
        if c in seen:
            continue
        seen.add(c)
        if is_root(c):
            hits.append(c)
    if not hits:
        print("wiki-pipeline plugin not found. Install it (Cowork plugin or "
              "`/plugin install wiki-pipeline@<marketplace>`) or set WIKI_PIPELINE_ROOT.",
              file=sys.stderr)
        sys.exit(1)
    # newest by plugin.json mtime wins
    hits.sort(key=lambda p: (p / ".claude-plugin" / "plugin.json").stat().st_mtime, reverse=True)
    print(hits[0])


if __name__ == "__main__":
    main()
