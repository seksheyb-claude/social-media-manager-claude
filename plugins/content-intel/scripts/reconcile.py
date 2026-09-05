#!/usr/bin/env python3
"""Post-promotion reconciliation: compare every post/story/snapshot atom's
machine frontmatter against its raw-note truth, check the pillar/hook/tone
`exemplifies` edges, and enforce the confirmed-attribution invariant.

Loads the compiled contract via the wiki-pipeline `wikilib` (its scripts dir
is put on sys.path from --wiki-root, $WIKI_PIPELINE_ROOT, or this workspace's
content-intel.config.yaml `wiki_pipeline_root`), then
`wikilib.load_contract(vault, verify_fingerprint=False)` unless --contract
points at a contract JSON file to use instead.

For every atom under `<governed_root>/posts`, `stories`, `snapshots`: the raw
note is found by content_id (posts/stories: `_raw/<platform>/<content_id>.md`,
falling back to a scan by content_id or by a `sources` scheme id such as
`instagram:<id>`) or, for snapshots, by `snapshot_id` under `_raw/account`.
Every `cilib.MACHINE_KEYS` value (posts/stories) or `cilib.ACCOUNT_KEYS` value
(snapshots) is compared key by key: a value mismatch, a key present in the raw
note but missing from the atom, or a key present on the atom but absent from
the raw note (an "extra" machine key) is each one drift finding. Post/story
atoms are also checked for an `exemplifies` edge to the raw note's pillar
(`pillars/<slugified-pillar>`), hook_type (`hooks/<hook_type with _ -> ->`) and
tone (`tones/<tone>`), and for the invariant that `attribution: confirmed` on
the raw note implies no `## Attribution (inferred)` heading in the atom body
and `lifecycle != draft`.

Prints JSON: {atoms_checked, drift: [...], missing_raw: [...],
raw_without_atom: [...], summary: {...}}. Exits 1 when drift is non-empty.

--fix-hot appends one line per drift finding under "## Flagged Contradictions"
in <vault>/hot.md (idempotent: a line already present is not duplicated).
--out also writes the JSON to a file.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402

POST_LIKE_CATEGORIES = ("post", "story")
EDGE_FOLDERS = {"pillar": "pillars", "hook_type": "hooks", "tone": "tones"}


# --------------------------------------------------------------- wiki-pipeline

def resolve_wiki_pipeline_root(args):
    if getattr(args, "wiki_root", None):
        return Path(args.wiki_root).expanduser().resolve()
    env = os.environ.get("WIKI_PIPELINE_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    try:
        cfg = cilib.load_config()
    except SystemExit:
        cfg = {}
    wp = cfg.get("wiki_pipeline_root")
    if wp:
        return Path(wp).expanduser().resolve()
    raise SystemExit(
        "wiki_pipeline_root not found: pass --wiki-root, set $WIKI_PIPELINE_ROOT, "
        "or set wiki_pipeline_root in content-intel.config.yaml")


def load_wikilib(args):
    root = resolve_wiki_pipeline_root(args)
    scripts_dir = str(root / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import wikilib  # noqa: E402
    return wikilib


def load_contract(vault, args, wikilib):
    if args.contract:
        return json.loads(Path(args.contract).read_text(encoding="utf-8"))
    return wikilib.load_contract(vault, verify_fingerprint=False)


# ------------------------------------------------------------------ raw match

def _raw_dir(vault, platform):
    return Path(vault) / cilib.RAW_ROOTS.get(platform, f"_raw/{platform}")


def find_raw_for_post(vault, atom_fm):
    """posts/stories: _raw/<platform>/<content_id>.md, else a scan by
    content_id, else a scan by a `sources` scheme id (`instagram:<id>`)."""
    platform = atom_fm.get("platform")
    cid = atom_fm.get("content_id")
    if platform and cid:
        direct = _raw_dir(vault, platform) / f"{cid}.md"
        if direct.exists():
            return direct
    if platform:
        d = _raw_dir(vault, platform)
        if d.is_dir():
            for p in sorted(d.glob("*.md")):
                fm, _ = cilib.read_note(p)
                if cid and fm.get("content_id") == cid:
                    return p
    for src in atom_fm.get("sources") or []:
        m = re.match(r"^([a-z]+):(.+)$", str(src).strip())
        if not m:
            continue
        plat2, native = m.group(1), m.group(2)
        d = _raw_dir(vault, plat2)
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.md")):
            fm, _ = cilib.read_note(p)
            if fm.get("source_path") == f"{plat2}:{native}" or (cid and fm.get("content_id") == cid):
                return p
    return None


def find_raw_for_snapshot(vault, atom_fm):
    """snapshots: _raw/account, matched by snapshot_id."""
    sid = atom_fm.get("snapshot_id")
    if not sid:
        return None
    d = Path(vault) / "_raw" / "account"
    if not d.is_dir():
        return None
    for p in sorted(d.glob("*.md")):
        fm, _ = cilib.read_note(p)
        if fm.get("snapshot_id") == sid:
            return p
    return None


# ------------------------------------------------------------------- slugify

def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


# --------------------------------------------------------------------- diffs

def diff_machine_keys(atom_fm, raw_fm, keys):
    """One finding per key that mismatches, is missing from the atom (present
    in raw), or is extra on the atom (absent from raw)."""
    out = []
    for k in keys:
        in_atom, in_raw = k in atom_fm, k in raw_fm
        if in_atom and in_raw:
            av, rv = atom_fm.get(k), raw_fm.get(k)
            if av != rv:
                out.append({"key": k, "kind": "mismatch", "atom_value": av, "raw_value": rv})
        elif in_raw and not in_atom:
            out.append({"key": k, "kind": "missing", "atom_value": None, "raw_value": raw_fm.get(k)})
        elif in_atom and not in_raw:
            out.append({"key": k, "kind": "extra", "atom_value": atom_fm.get(k), "raw_value": None})
    return out


def check_exemplifies_edges(governed_root, atom_fm, raw_fm, wikilib):
    """Post/story atoms must `exemplifies` the raw note's pillar, hook_type
    and tone (skipped when the raw value is null)."""
    out = []
    exemplifies = {t for t, ty in wikilib.edge_targets(atom_fm) if ty == "exemplifies"}
    for field, folder in EDGE_FOLDERS.items():
        raw_val = raw_fm.get(field)
        if raw_val in (None, ""):
            continue
        slug = str(raw_val).replace("_", "-") if field == "hook_type" else slugify(raw_val)
        expected = f"{governed_root}/{folder}/{slug}"
        if expected not in exemplifies:
            out.append({"key": f"exemplifies:{field}", "kind": "edge_missing",
                        "atom_value": sorted(exemplifies), "raw_value": expected})
    return out


def check_attribution_confirmed(atom_fm, atom_body, raw_fm):
    """raw `attribution: confirmed` implies no `## Attribution (inferred)`
    heading in the atom body, and `lifecycle != draft`."""
    out = []
    if raw_fm.get("attribution") != "confirmed":
        return out
    if cilib.get_section(atom_body, "## Attribution (inferred)") is not None:
        out.append({"key": "attribution_inferred_heading", "kind": "invariant",
                    "atom_value": "present", "raw_value": "absent (attribution confirmed)"})
    if atom_fm.get("lifecycle") == "draft":
        out.append({"key": "lifecycle", "kind": "invariant",
                    "atom_value": "draft", "raw_value": "not draft (attribution confirmed)"})
    return out


# ------------------------------------------------------------------ reconcile

def reconcile(vault, contract, wikilib):
    vault = Path(vault)
    groot = wikilib.governed_root(contract)
    folders = wikilib.category_folders(contract)

    drift = []
    missing_raw = []
    atoms_checked = 0
    matched_ids = set()

    for cat in ("post", "story", "snapshot"):
        folder = folders.get(cat)
        if not folder:
            continue
        d = vault / groot / folder
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.md")):
            atoms_checked += 1
            atom_fm, atom_body = cilib.read_note(p)
            notional = wikilib.notional_target(vault, contract, p)
            if cat == "snapshot":
                raw_path = find_raw_for_snapshot(vault, atom_fm)
                keys = cilib.ACCOUNT_KEYS
                ident = atom_fm.get("snapshot_id")
            else:
                raw_path = find_raw_for_post(vault, atom_fm)
                keys = cilib.MACHINE_KEYS
                ident = atom_fm.get("content_id")
            if raw_path is None:
                missing_raw.append(notional)
                continue
            if ident:
                matched_ids.add(ident)
            raw_fm, raw_body = cilib.read_note(raw_path)
            raw_rel = str(raw_path.resolve().relative_to(vault.resolve()))

            findings = diff_machine_keys(atom_fm, raw_fm, keys)
            if cat in POST_LIKE_CATEGORIES:
                findings += check_exemplifies_edges(groot, atom_fm, raw_fm, wikilib)
                findings += check_attribution_confirmed(atom_fm, atom_body, raw_fm)
            for f in findings:
                drift.append({"atom": notional, "raw": raw_rel, **f})

    raw_without_atom = []
    for plat in ("instagram", "youtube"):
        d = _raw_dir(vault, plat)
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.md")):
            fm, _ = cilib.read_note(p)
            cid = fm.get("content_id")
            if cid and cid not in matched_ids:
                raw_without_atom.append(cid)
    d = vault / "_raw" / "account"
    if d.is_dir():
        for p in sorted(d.glob("*.md")):
            fm, _ = cilib.read_note(p)
            sid = fm.get("snapshot_id")
            if sid and sid not in matched_ids:
                raw_without_atom.append(sid)

    summary = {
        "drift_count": len(drift),
        "missing_raw_count": len(missing_raw),
        "raw_without_atom_count": len(raw_without_atom),
        "mismatch_count": sum(1 for f in drift if f["kind"] == "mismatch"),
        "missing_key_count": sum(1 for f in drift if f["kind"] == "missing"),
        "extra_key_count": sum(1 for f in drift if f["kind"] == "extra"),
        "edge_missing_count": sum(1 for f in drift if f["kind"] == "edge_missing"),
        "invariant_count": sum(1 for f in drift if f["kind"] == "invariant"),
    }
    return {"atoms_checked": atoms_checked, "drift": drift, "missing_raw": missing_raw,
            "raw_without_atom": raw_without_atom, "summary": summary}


# ---------------------------------------------------------------------- hot.md

DEFAULT_HOT = ("# hot.md\n\n## Flagged Contradictions\n\n## Heading Deviations\n\n"
               "## Source Revisions\n\n## Category Remediation\n\n## Open Questions\n")


def fix_hot(vault, drift):
    """Append one idempotent line per drift finding under
    '## Flagged Contradictions' in <vault>/hot.md. Returns lines added."""
    hot_path = Path(vault) / "hot.md"
    if not hot_path.exists():
        hot_path.write_text(DEFAULT_HOT, encoding="utf-8")
    text = hot_path.read_text(encoding="utf-8")
    existing_text = cilib.get_section(text, "## Flagged Contradictions") or ""
    lines = [ln for ln in existing_text.splitlines() if ln.strip()]
    seen = set(lines)
    date = cilib.today()
    added = 0
    for f in drift:
        line = (f"- [{date}] reconcile: {f['atom']} key {f['key']} "
                f"atom={f['atom_value']} raw={f['raw_value']} — re-author from raw · Status: open")
        if line not in seen:
            lines.append(line)
            seen.add(line)
            added += 1
    new_text = cilib.replace_section(text, "## Flagged Contradictions", "\n".join(lines))
    hot_path.write_text(new_text, encoding="utf-8")
    return added


# -------------------------------------------------------------------------- cli

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--contract")
    ap.add_argument("--wiki-root")
    ap.add_argument("--fix-hot", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()

    vault = cilib.vault_from_args(a)
    wikilib = load_wikilib(a)
    contract = load_contract(vault, a, wikilib)
    result = reconcile(vault, contract, wikilib)

    if a.fix_hot:
        result["hot_lines_added"] = fix_hot(vault, result["drift"])

    text = json.dumps(result, indent=1, ensure_ascii=False, default=str)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    sys.exit(1 if result["drift"] else 0)


if __name__ == "__main__":
    main()
