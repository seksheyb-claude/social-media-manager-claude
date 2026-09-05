#!/usr/bin/env python3
"""Idempotent scaffold of a wiki-pipeline vault for one content-intel client.

Copies templates/vault/** into --vault (rendering {{slug}}, {{name}},
{{ig_handle}}, {{yt_handle}}, {{yt_handle_token}}, {{date}} in every .md file;
.gitkeep markers become real directories, never files), creates the governed
root's category folders (from templates/contract.manifest.template.json) plus
_analytics/ and the phase-2-reserved competitors/ and market/ READMEs, scaffolds
_state via wikilib.ensure_state_scaffold, writes extract-pairs.json and
client.json if absent, and compiles + pins _state/contract.json from the
manifest template. Never overwrites an existing file unless --force. Prints a
JSON summary. wikilib comes from --wiki-root or is located the way
find_wiki_pipeline.py locates it."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cilib  # noqa: E402

SCRIPT_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = SCRIPT_DIR.parent
TEMPLATE_VAULT = PLUGIN_ROOT / "templates" / "vault"
MANIFEST_TEMPLATE = PLUGIN_ROOT / "templates" / "contract.manifest.template.json"

PLACEHOLDER_KEYS = ("slug", "name", "ig_handle", "yt_handle", "yt_handle_token", "date")


def resolve_wiki_root(args):
    """--wiki-root, else the same search find_wiki_pipeline.py performs."""
    if args.wiki_root:
        root = Path(args.wiki_root).expanduser().resolve()
        if not (root / "scripts" / "wikilib.py").exists():
            sys.exit(f"--wiki-root has no scripts/wikilib.py: {root}")
        return root
    sys.path.insert(0, str(SCRIPT_DIR))
    import find_wiki_pipeline as fwp  # noqa: E402
    seen, hits = set(), []
    for c in fwp.candidates():
        c = c.resolve()
        if c in seen:
            continue
        seen.add(c)
        if fwp.is_root(c):
            hits.append(c)
    if not hits:
        sys.exit("wiki-pipeline plugin not found. Pass --wiki-root or set "
                  "WIKI_PIPELINE_ROOT.")
    hits.sort(key=lambda p: (p / ".claude-plugin" / "plugin.json").stat().st_mtime,
               reverse=True)
    return hits[0]


def build_placeholders(args):
    ig = args.ig_handle.lstrip("@")
    yt = args.yt_handle.lstrip("@")
    return {
        "{{slug}}": args.slug,
        "{{name}}": args.name,
        "{{ig_handle}}": ig,
        "{{yt_handle}}": yt,
        "{{yt_handle_token}}": yt.lower(),
        "{{date}}": cilib.today(),
    }


def render(text, placeholders):
    for k, v in placeholders.items():
        text = text.replace(k, v)
    return text


class Scaffolder:
    """Tracks created/skipped paths (vault-relative, forward-slash) while
    honouring the never-overwrite-unless---force rule."""

    def __init__(self, vault, force):
        self.vault = vault
        self.force = force
        self.created = []
        self.skipped = []

    def write_file(self, rel, content):
        dst = self.vault / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists() and not self.force:
            self.skipped.append(rel)
            return False
        dst.write_text(content, encoding="utf-8")
        self.created.append(rel)
        return True

    def ensure_dir(self, rel):
        dst = self.vault / rel
        existed = dst.exists()
        dst.mkdir(parents=True, exist_ok=True)
        (self.created if not existed else self.skipped).append(rel + "/")


def copy_vault_templates(scaf, placeholders):
    for src in sorted(TEMPLATE_VAULT.rglob("*")):
        if src.is_dir():
            continue
        rel = src.relative_to(TEMPLATE_VAULT)
        if src.name == ".gitkeep":
            scaf.ensure_dir(str(rel.parent))
            continue
        text = src.read_text(encoding="utf-8")
        if src.suffix == ".md":
            text = render(text, placeholders)
        scaf.write_file(str(rel), text)


def build_category_and_reserved_dirs(scaf, manifest):
    governed_root = manifest["governed_root"]
    for _cat, plural in manifest["categories"].items():
        scaf.ensure_dir(f"{governed_root}/{plural}")
    scaf.ensure_dir("_analytics")
    scaf.write_file("competitors/README.md",
                     "# Competitors\n\nReserved for phase 2. Not part of the "
                     "governed root; content-intel does not populate this "
                     "yet.\n")
    scaf.write_file("market/README.md",
                     "# Market\n\nReserved for phase 2. Not part of the "
                     "governed root; content-intel does not populate this "
                     "yet.\n")


def write_state_scaffold(scaf, W):
    existed = (scaf.vault / "_state").exists()
    W.ensure_state_scaffold(scaf.vault)
    (scaf.created if not existed else scaf.skipped).append("_state/")


def write_extract_pairs(scaf, slug):
    path = scaf.vault / "_state" / "extract-pairs.json"
    if path.exists():
        scaf.skipped.append("_state/extract-pairs.json")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(
        {"legacy": [], "sync": [], "qmd_collection": slug}, indent=1) + "\n",
        encoding="utf-8")
    scaf.created.append("_state/extract-pairs.json")


def write_client_json(scaf, args, placeholders):
    path = scaf.vault / "_state" / "client.json"
    if path.exists():
        scaf.skipped.append("_state/client.json")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    client = {
        "client_slug": args.slug,
        "client_name": args.name,
        "ig_handle": placeholders["{{ig_handle}}"],
        "yt_handle": placeholders["{{yt_handle}}"],
        "timezone": args.timezone,
        "created": placeholders["{{date}}"],
        "onboarded": False,
        "last_ingest_at": None,
        "last_refresh_at": None,
        "last_analyze_at": None,
    }
    path.write_text(json.dumps(client, indent=1) + "\n", encoding="utf-8")
    scaf.created.append("_state/client.json")


def write_contract(scaf, args, placeholders, W):
    """Render the manifest template into _state/contract.json (fingerprint
    null), then unless --no-pin recompute+pin. Skips entirely if the file
    already exists and --force wasn't given (idempotent), keeping whatever
    pin state that copy already has."""
    path = scaf.vault / "_state" / "contract.json"
    manifest_text = render(MANIFEST_TEMPLATE.read_text(encoding="utf-8"), placeholders)
    manifest = json.loads(manifest_text)

    if path.exists() and not scaf.force:
        scaf.skipped.append("_state/contract.json")
        existing = json.loads(path.read_text(encoding="utf-8"))
        return bool(existing.get("fingerprint"))

    manifest["fingerprint"] = None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    contract_pinned = False
    if not args.no_pin:
        fp = W.contract_source_fingerprint(scaf.vault, manifest)
        manifest["fingerprint"] = fp
        path.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
        contract_pinned = bool(fp)
    scaf.created.append("_state/contract.json")
    return contract_pinned


def vault_rel_str(vault, p):
    try:
        return str(Path(p).resolve().relative_to(vault))
    except ValueError:
        return str(p)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--vault", required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--ig-handle", required=True)
    ap.add_argument("--yt-handle", required=True)
    ap.add_argument("--timezone", required=True)
    ap.add_argument("--wiki-root")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-pin", action="store_true")
    args = ap.parse_args()

    vault = Path(args.vault).expanduser().resolve()
    vault.mkdir(parents=True, exist_ok=True)

    wiki_root = resolve_wiki_root(args)
    sys.path.insert(0, str(wiki_root / "scripts"))
    import wikilib as W  # noqa: E402

    placeholders = build_placeholders(args)
    scaf = Scaffolder(vault, args.force)

    copy_vault_templates(scaf, placeholders)

    manifest_for_dirs = json.loads(render(MANIFEST_TEMPLATE.read_text(encoding="utf-8"),
                                          placeholders))
    build_category_and_reserved_dirs(scaf, manifest_for_dirs)

    write_state_scaffold(scaf, W)
    write_extract_pairs(scaf, args.slug)
    write_client_json(scaf, args, placeholders)
    contract_pinned = write_contract(scaf, args, placeholders, W)

    # Final assertion: the compiled contract loads with no drift (or, for a
    # --no-pin copy, at least parses) and every @import in its tree resolves.
    try:
        contract = W.load_contract(vault, verify_fingerprint=contract_pinned)
    except Exception as e:  # FileNotFoundError or RuntimeError (drift)
        sys.exit(f"contract failed to load after scaffolding: {e}")
    found, missing = W.contract_sources(vault, contract)

    result = {
        "vault": str(vault),
        "created": scaf.created,
        "skipped": scaf.skipped,
        "contract_pinned": contract_pinned,
        "contract_files_found": [vault_rel_str(vault, p) for p in found],
        "contract_files_missing": [vault_rel_str(vault, p) for p in missing],
    }
    cilib.jprint(result)
    if missing:
        sys.exit(1)


if __name__ == "__main__":
    main()
