#!/usr/bin/env python3
"""Compute the performance baseline: per format_class medians and p75 of the
key ratios over a window. Writes <vault>/_analytics/baseline.json (used by
derive_metrics for engagement_index) and prints a markdown table for the
analysis note. Prefers posts with metrics_age 7d/30d; falls back to all posts
when fewer than --min-n qualify.

  baseline.py --vault V [--window all|90|180] [--min-n 5] [--write]"""
import argparse
import datetime as dt
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402

RATIOS = ["engagement_rate", "views_per_follower", "hook_rate", "retention_rate", "save_rate",
          "share_rate", "comment_rate", "conversion_rate", "interactions_per_follower"]


def pct(vals, p):
    if not vals:
        return None
    vals = sorted(vals)
    k = (len(vals) - 1) * p
    f, c = int(k), min(int(k) + 1, len(vals) - 1)
    return round(vals[f] + (vals[c] - vals[f]) * (k - f), 4)


def compute(vault, window="all", min_n=5):
    rows = cilib.load_raw_posts(vault)
    now = cilib.now_dt()
    if window != "all":
        cutoff = now - dt.timedelta(days=int(window))
        rows = [r for r in rows if r.get("published") and cilib.parse_dt(r["published"]) >= cutoff]
    rows = [r for r in rows if r.get("owner", "client") == "client"]
    mature = [r for r in rows if r.get("metrics_age") in ("7d", "30d")]
    use = mature if len(mature) >= min_n else rows
    base = {"baseline_version": cilib.today(), "window": window, "posts_in_window": len(rows),
            "posts_used": len(use), "used_mature_only": use is mature, "computed_at": cilib.now_iso()}
    md = ["| format_class | n | metric | median | p75 |", "|---|---|---|---|---|"]
    for fc in cilib.FORMAT_CLASSES:
        sub = [r for r in use if r.get("format_class") == fc]
        base[f"n_{fc}"] = len(sub)
        for m in RATIOS:
            vals = [float(r[m]) for r in sub if r.get(m) is not None]
            med = round(statistics.median(vals), 4) if vals else None
            base[f"median_{m}_{fc}"] = med
            base[f"p75_{m}_{fc}"] = pct(vals, 0.75)
            if med is not None:
                md.append(f"| {fc} | {len(vals)} | {m} | {cilib.fmt_num(med, pct=m.endswith('_rate'))} | {cilib.fmt_num(base[f'p75_{m}_{fc}'], pct=m.endswith('_rate'))} |")
    # pillar mix + cadence
    pillars = {}
    for r in rows:
        p = r.get("pillar") or "unassigned"
        pillars[p] = pillars.get(p, 0) + 1
    base["pillar_mix"] = {k: round(v / len(rows), 3) for k, v in pillars.items()} if rows else {}
    if rows:
        dates = sorted(cilib.parse_dt(r["published"]) for r in rows if r.get("published"))
        if len(dates) > 1:
            weeks = max((dates[-1] - dates[0]).days / 7.0, 1.0)
            base["posting_cadence_per_week"] = round(len(dates) / weeks, 2)
    fmts = {}
    for r in rows:
        fmts[r.get("format")] = fmts.get(r.get("format"), 0) + 1
    base["format_mix"] = fmts
    return base, "\n".join(md) + " ^[extracted]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--window", default="all")
    ap.add_argument("--min-n", type=int, default=5)
    ap.add_argument("--write", action="store_true", help="write _analytics/baseline.json")
    ap.add_argument("--md", action="store_true", help="print the markdown table instead of JSON")
    a = ap.parse_args()
    vault = cilib.vault_from_args(a)
    base, md = compute(vault, a.window, a.min_n)
    if a.write:
        out = Path(vault) / cilib.ANALYTICS_DIR / "baseline.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(base, indent=1), encoding="utf-8")
        base["written"] = str(out)
    if a.md:
        print(md)
    else:
        cilib.jprint(base)


if __name__ == "__main__":
    main()
