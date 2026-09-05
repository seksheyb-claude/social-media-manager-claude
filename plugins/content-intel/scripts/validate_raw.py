#!/usr/bin/env python3
"""Validate raw notes under <vault>/_raw against the machine-key contract.

Raw post notes (_raw/instagram/*.md, _raw/youtube/*.md): every cilib.MACHINE_KEYS
key present in frontmatter; enum fields hold a known value (or null where the
field allows it); rate-style ratios lie in [0,1]; content_id's platform prefix
matches `platform`; `source_path` == "<platform>:<native id>"; `file_name` ==
"<content_id>.md" and matches the actual filename; the body carries every
heading in cilib.BODY_SECTIONS except exactly one of
"## Attribution (inferred)"/"## Attribution"; an H1 is present.

Raw account notes (_raw/account/*.md): every cilib.ACCOUNT_KEYS key present.

  validate_raw.py --vault V [--file path]* [--out]

With no --file, every note under _raw/instagram, _raw/youtube and _raw/account
is checked. Prints {files_checked, violations:[{path, code, msg}],
violation_count}. Exit 0 clean, 1 violations found, 3 when files_checked==0.
--out additionally writes the result to <vault>/_analytics/validate_raw.json."""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402

ENUMS = {
    "platform": ("instagram", "youtube"),
    "format": tuple(sorted(cilib.FORMAT_CLASS.keys())),
    "format_class": cilib.FORMAT_CLASSES,
    "cta_type": tuple(cilib.CTA_TYPES),
    "transcript_source": tuple(cilib.TRANSCRIPT_SOURCES),
    "transcript_status": ("ok", "low_confidence", "missing", "not_applicable"),
    "metrics_age": tuple(cilib.METRICS_AGES),
    "attribution": ("inferred", "confirmed"),
}
NULLABLE_ENUMS = {
    "hook_type": tuple(cilib.HOOK_TYPES),
    "tone": tuple(cilib.TONES),
}
RATIO_KEYS = tuple(cilib.RATE_KEYS)
ATTRIBUTION_HEADINGS = ("## Attribution (inferred)", "## Attribution")
REQUIRED_BODY_HEADINGS = tuple(h for h in cilib.BODY_SECTIONS if h not in ATTRIBUTION_HEADINGS)
PLATFORM_PREFIX = {"instagram": "ig-", "youtube": "yt-"}


def violation(path, code, msg):
    return {"path": str(path), "code": code, "msg": msg}


def discover_files(vault):
    vault = Path(vault)
    files = []
    for plat in ("instagram", "youtube"):
        d = vault / cilib.RAW_ROOTS[plat]
        if d.exists():
            files.extend(("post", p) for p in sorted(d.glob("*.md")))
    d = vault / cilib.RAW_ROOTS["account"]
    if d.exists():
        files.extend(("account", p) for p in sorted(d.glob("*.md")))
    return files


def classify(vault, path):
    try:
        rel = Path(path).resolve().relative_to(Path(vault).resolve())
    except ValueError:
        rel = Path(path)
    parts = rel.parts
    if len(parts) >= 2 and parts[0] == "_raw":
        if parts[1] in ("instagram", "youtube"):
            return "post"
        if parts[1] == "account":
            return "account"
    return None


def validate_h1(body):
    for line in body.splitlines():
        s = line.strip()
        if not s:
            continue
        return s.startswith("# ") and not s.startswith("## ")
    return False


def validate_post(path, fm, body, out):
    for k in cilib.MACHINE_KEYS:
        if k not in fm:
            out.append(violation(path, "missing_machine_key", f"missing key: {k}"))

    for k, allowed in ENUMS.items():
        v = fm.get(k)
        if v is not None and v not in allowed:
            out.append(violation(path, "bad_enum", f"{k}={v!r} not in {allowed}"))
    for k, allowed in NULLABLE_ENUMS.items():
        v = fm.get(k)
        if v is not None and v not in allowed:
            out.append(violation(path, "bad_enum", f"{k}={v!r} not in {allowed} or null"))

    for k in RATIO_KEYS:
        v = fm.get(k)
        if v is None:
            continue
        try:
            fv = float(v)
        except (TypeError, ValueError):
            out.append(violation(path, "bad_ratio", f"{k}={v!r} is not numeric"))
            continue
        if fv < 0 or fv > 1:
            out.append(violation(path, "bad_ratio_range", f"{k}={fv} not in [0,1]"))

    cid = fm.get("content_id")
    platform = fm.get("platform")
    if cid and platform:
        prefix = PLATFORM_PREFIX.get(platform)
        if prefix and not str(cid).startswith(prefix):
            out.append(violation(path, "bad_content_id_prefix",
                                  f"content_id={cid!r} does not start with {prefix!r} for platform={platform!r}"))
        native = str(cid).split("-", 1)[1] if "-" in str(cid) else str(cid)
        expected_source = f"{platform}:{native}"
        sp = fm.get("source_path")
        if sp != expected_source:
            out.append(violation(path, "bad_source_path", f"source_path={sp!r} expected {expected_source!r}"))
    if cid:
        expected_fn = f"{cid}.md"
        fn = fm.get("file_name")
        if fn != expected_fn:
            out.append(violation(path, "bad_file_name", f"file_name={fn!r} expected {expected_fn!r}"))
        if Path(path).name != expected_fn:
            out.append(violation(path, "bad_file_name", f"filename on disk is {Path(path).name!r}, expected {expected_fn!r}"))

    for h in REQUIRED_BODY_HEADINGS:
        if cilib.get_section(body, h) is None:
            out.append(violation(path, "missing_heading", f"missing heading {h!r}"))
    present_attr = [h for h in ATTRIBUTION_HEADINGS if cilib.get_section(body, h) is not None]
    if len(present_attr) != 1:
        out.append(violation(path, "bad_attribution_heading",
                              f"expected exactly one of {ATTRIBUTION_HEADINGS}, found {present_attr}"))

    if not validate_h1(body):
        out.append(violation(path, "missing_h1", "body has no H1 (# ...) heading"))


def validate_account(path, fm, out):
    for k in cilib.ACCOUNT_KEYS:
        if k not in fm:
            out.append(violation(path, "missing_account_key", f"missing key: {k}"))


def run(vault, files=None):
    vault = Path(vault)
    if files:
        pairs = [(classify(vault, Path(f)), Path(f)) for f in files]
    else:
        pairs = discover_files(vault)

    violations = []
    checked = 0
    for kind, path in pairs:
        if not Path(path).exists():
            violations.append(violation(path, "missing_file", "file does not exist"))
            continue
        checked += 1
        fm, body = cilib.read_note(path)
        if kind == "post":
            validate_post(path, fm, body, violations)
        elif kind == "account":
            validate_account(path, fm, violations)
        else:
            violations.append(violation(path, "unclassified_file",
                                         "not under _raw/instagram, _raw/youtube or _raw/account"))
    return {"files_checked": checked, "violations": violations, "violation_count": len(violations)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--file", action="append", dest="files")
    ap.add_argument("--out", action="store_true")
    a = ap.parse_args()
    vault = cilib.vault_from_args(a)
    result = run(vault, a.files)
    if a.out:
        out_dir = vault / cilib.ANALYTICS_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "validate_raw.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    cilib.jprint(result)
    if result["files_checked"] == 0:
        sys.exit(3)
    sys.exit(1 if result["violation_count"] else 0)


if __name__ == "__main__":
    main()
