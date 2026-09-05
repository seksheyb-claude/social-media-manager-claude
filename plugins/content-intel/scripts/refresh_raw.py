#!/usr/bin/env python3
"""Refresh metrics on an existing raw post note.

  refresh_raw.py --vault V --content-id ig-123 --metrics '{"views":..}' [--fetched-at ISO]

Updates the raw metric keys given, advances metrics_age (never regresses),
records the snapshot for a newly reached 24h/7d bucket (never overwrites),
recomputes derived ratios, sets next_refresh_at / metrics_final. At 30d
(final) it also rewrites the `## Metrics` table and `## Profile` line in the
body so the wiki-pipeline sees a revision and supersedes the atom; at 7d it
touches frontmatter only (invisible to change detection). Prints JSON."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402
from derive_metrics import derive  # noqa: E402
from write_raw_post import bucket, next_refresh, load_baseline  # noqa: E402


def refresh(vault, content_id, metrics, fetched_at=None, force_body=False):
    plat = "instagram" if content_id.startswith("ig-") else "youtube"
    path = Path(vault) / cilib.RAW_ROOTS[plat] / f"{content_id}.md"
    if not path.exists():
        raise SystemExit(f"no raw note for {content_id} at {path}")
    fm, body = cilib.read_note(path)
    if fm.get("metrics_final") and not force_body:
        return {"content_id": content_id, "skipped": "metrics_final"}
    fetched = fetched_at or cilib.now_iso()
    for k, v in metrics.items():
        if k in cilib.RAW_METRIC_KEYS:
            fm[k] = v
    fm["metrics_fetched_at"] = fetched
    prev = fm.get("metrics_age") or "none"
    age = bucket(fm.get("published"), fetched)
    if cilib.METRICS_AGES.index(prev) > cilib.METRICS_AGES.index(age):
        age = prev
    fm["metrics_age"] = age
    present = [fm.get(k) for k in ("likes", "comments", "saves", "shares", "replies") if fm.get(k) is not None]
    inter = int(sum(present)) if present else None
    if age in ("24h", "7d"):
        for base, val in (("views", fm.get("views")), ("reach", fm.get("reach")), ("interactions", inter)):
            key = f"{base}_{age}"
            if fm.get(key) is None:
                fm[key] = val
    fm["metrics_final"] = bool(age == "30d" or fm.get("format") == "story")
    fm["next_refresh_at"] = next_refresh(fm.get("published"), age, fm.get("format"))
    rec = {k: fm.get(k) for k in cilib.RAW_METRIC_KEYS + cilib.SNAPSHOT_KEYS}
    rec.update({"format": fm.get("format"), "duration_sec": fm.get("duration_sec"),
                "metrics_age": age, "baseline": load_baseline(vault)})
    d = derive(rec)
    for k in cilib.DERIVED_KEYS:
        fm[k] = d.get(k)
    body_changed = False
    if fm["metrics_final"] or force_body:
        body = cilib.replace_section(body, "## Metrics", cilib.render_metrics_table(fm))
        body = cilib.replace_section(body, "## Profile", cilib.render_profile(fm))
        body_changed = True
    cilib.write_note(path, fm, body)
    return {"content_id": content_id, "metrics_age": age, "metrics_final": fm["metrics_final"],
            "body_changed": body_changed, "engagement_rate": fm.get("engagement_rate"),
            "next_refresh_at": fm.get("next_refresh_at")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--content-id", required=True)
    ap.add_argument("--metrics", required=True, help="JSON of raw metric keys")
    ap.add_argument("--fetched-at")
    ap.add_argument("--force-body", action="store_true", help="rewrite the ## Metrics section even when not final")
    a = ap.parse_args()
    vault = cilib.vault_from_args(a)
    print(json.dumps(refresh(vault, a.content_id, json.loads(a.metrics), a.fetched_at, a.force_body)))


if __name__ == "__main__":
    main()
