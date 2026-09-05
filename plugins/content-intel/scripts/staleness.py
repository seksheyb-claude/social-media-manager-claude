#!/usr/bin/env python3
"""Check how stale the vault's raw data is.

Reads <vault>/_state/client.json `last_ingest_at`; falls back to the newest
`ingested_at` across raw posts when client.json is absent or has no value.

  staleness.py --vault V [--max-days 10]

Prints {last_ingest_at, days, stale, banner}. Exit 2 when stale (days >
max-days), exit 0 otherwise, exit 3 when no ingest has ever happened (no
client.json value and no raw posts with ingested_at)."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402


def last_ingest_at(vault):
    vault = Path(vault)
    client = vault / "_state" / "client.json"
    if client.exists():
        try:
            data = json.loads(client.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            data = {}
        v = data.get("last_ingest_at") if isinstance(data, dict) else None
        if v:
            return v
    latest = None
    for fm in cilib.load_raw_posts(vault):
        ia = fm.get("ingested_at")
        if not ia:
            continue
        d = cilib.parse_dt(ia)
        if latest is None or d > latest:
            latest = d
    return latest.isoformat() if latest else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--max-days", type=float, default=10)
    a = ap.parse_args()
    vault = cilib.vault_from_args(a)

    last = last_ingest_at(vault)
    if last is None:
        cilib.jprint({"last_ingest_at": None, "days": None, "stale": True,
                      "banner": "No ingest has ever run — run /ci-ingest full."})
        sys.exit(3)

    days = round((cilib.now_dt() - cilib.parse_dt(last)).total_seconds() / 86400, 2)
    stale = days > a.max_days
    banner = None
    if stale:
        banner = (f"STALE DATA: last ingest {days:.1f} days ago (> {a.max_days:g}d) — "
                  "run /ci-ingest full before trusting this analysis.")
    cilib.jprint({"last_ingest_at": last, "days": days, "stale": stale, "banner": banner})
    sys.exit(2 if stale else 0)


if __name__ == "__main__":
    main()
