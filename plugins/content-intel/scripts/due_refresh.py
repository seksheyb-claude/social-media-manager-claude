#!/usr/bin/env python3
"""List raw posts whose next metrics refresh is due. JSON list of
{content_id, platform, rel, format, native_id, slot, due_at, overdue_days, stale}.
slot = the bucket the refresh will reach (24h|7d|30d). stale = overdue > 7 days
(the skill tags these). --limit caps the list, oldest due first."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402

NEXT = {"none": "24h", "24h": "7d", "7d": "30d"}


def due(vault, now=None, limit=None):
    now = cilib.parse_dt(now) if now else cilib.now_dt()
    rows = []
    for fm in cilib.load_raw_posts(vault):
        if fm.get("metrics_final") or fm.get("format") == "story":
            continue
        nra = fm.get("next_refresh_at")
        if not nra:
            continue
        d = cilib.parse_dt(nra)
        if d <= now:
            cid = fm["content_id"]
            rows.append({
                "content_id": cid, "platform": fm.get("platform"), "rel": fm.get("_rel"),
                "format": fm.get("format"), "native_id": cid.split("-", 1)[1] if "-" in cid else cid,
                "slot": NEXT.get(fm.get("metrics_age") or "none", "30d"),
                "due_at": nra, "overdue_days": round((now - d).total_seconds() / 86400, 1),
                "stale": (now - d).days > 7,
            })
    rows.sort(key=lambda r: r["due_at"])
    return rows[:limit] if limit else rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--now")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    cilib.jprint(due(cilib.vault_from_args(a), a.now, a.limit))


if __name__ == "__main__":
    main()
