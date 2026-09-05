#!/usr/bin/env python3
"""Rebuild <vault>/_analytics/rollup.md and rollup.json from every raw post
note. One row per post/story, keyed by content_id. Reports read this, never
the notes. Idempotent; run after every ingest/refresh."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402

COLUMNS = ["content_id", "rel", "published", "platform", "format", "pillar", "hook_type", "tone",
           "attribution", "views", "reach", "interactions", "engagement_rate", "comment_rate",
           "save_rate", "share_rate", "hook_rate", "retention_rate", "conversion_rate",
           "views_per_follower", "engagement_index", "metrics_age", "transcript_status",
           "cta_type", "topics"]


def cell(v):
    if v is None:
        return ""
    if isinstance(v, list):
        return ";".join(str(x) for x in v)
    if isinstance(v, float):
        return f"{v:.4f}".rstrip("0").rstrip(".")
    return str(v).replace("|", "/")


def build(vault):
    rows = cilib.load_raw_posts(vault)
    rows.sort(key=lambda r: str(r.get("published") or ""), reverse=True)
    out_dir = Path(vault) / cilib.ANALYTICS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = ["---", "note_type: rollup", f"row_count: {len(rows)}", f"last_updated: {cilib.now_iso()}",
             "---", "# Rollup (machine-generated; do not edit)", "",
             "| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    slim = []
    for r in rows:
        r2 = {k: r.get(k) for k in cilib.MACHINE_KEYS}
        r2["rel"] = r.get("_rel")
        slim.append(r2)
        lines.append("| " + " | ".join(cell(r2.get(c)) for c in COLUMNS) + " |")
    (out_dir / "rollup.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / "rollup.json").write_text(json.dumps(slim, indent=1, default=str), encoding="utf-8")
    return {"rows": len(rows), "rollup_md": str(out_dir / "rollup.md"), "rollup_json": str(out_dir / "rollup.json")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    a = ap.parse_args()
    print(json.dumps(build(cilib.vault_from_args(a))))


if __name__ == "__main__":
    main()
