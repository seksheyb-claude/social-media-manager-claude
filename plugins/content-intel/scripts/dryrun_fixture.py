#!/usr/bin/env python3
"""Look up a canned Composio-shaped fixture response for a dry-run ingest.

  dryrun_fixture.py --tool SLUG --args JSON [--fixtures DIR]

Reads <fixtures>/manifest.json — a list of
{"tool": "<slug>", "match": {"<arg name>": "<substring>", ...}, "file": "<relative path>"}
entries, in priority order. The first entry whose `tool` equals --tool and
whose `match` substrings are all found in the (stringified) corresponding
--args values wins; an empty `match` matches any args for that tool. Prints
the JSON (or, for a .vtt fixture, the raw text) found at <fixtures>/<file>.
Exit 4 when no fixture matches (or the manifest is missing).

--fixtures defaults to <repo>/tests/fixtures/composio, so `/ci-ingest --dry-run`
can call this in place of mcp__composio__* tools with CI_DRY_RUN=1."""
import argparse
import json
import sys
from pathlib import Path

DEFAULT_FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "composio"


def find_fixture(fixtures_dir, tool, args):
    manifest_path = fixtures_dir / "manifest.json"
    if not manifest_path.exists():
        return None, f"no manifest at {manifest_path}"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return None, f"bad manifest JSON: {e}"
    for entry in manifest:
        if entry.get("tool") != tool:
            continue
        match = entry.get("match") or {}
        ok = True
        for k, sub in match.items():
            val = args.get(k)
            if val is None or str(sub) not in str(val):
                ok = False
                break
        if ok:
            return entry, None
    return None, f"no fixture matched tool={tool!r} args={args!r}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True)
    ap.add_argument("--args", default="{}")
    ap.add_argument("--fixtures")
    a = ap.parse_args()
    fixtures_dir = Path(a.fixtures).expanduser().resolve() if a.fixtures else DEFAULT_FIXTURES
    try:
        args = json.loads(a.args)
        if not isinstance(args, dict):
            args = {}
    except json.JSONDecodeError:
        args = {}

    entry, err = find_fixture(fixtures_dir, a.tool, args)
    if entry is None:
        print(json.dumps({"error": err}), file=sys.stderr)
        sys.exit(4)

    fpath = fixtures_dir / entry["file"]
    if not fpath.exists():
        print(json.dumps({"error": f"fixture file missing: {fpath}"}), file=sys.stderr)
        sys.exit(4)

    if fpath.suffix == ".vtt":
        print(fpath.read_text(encoding="utf-8"))
        return
    data = json.loads(fpath.read_text(encoding="utf-8"))
    print(json.dumps(data, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
