#!/usr/bin/env python3
"""Compute derived ratios from raw metrics. THE only place ratios are computed.

Input (stdin or --json): a dict with the raw metric keys (views, reach, likes,
comments, saves, shares, replies, follows, profile_visits, link_clicks,
story_exits, avg_watch_time_sec, skip_rate, yt_retention_30s, yt_avg_view_pct,
yt_subs_gained), plus format, duration_sec, followers_at_ingest, metrics_age,
the snapshot keys (views_24h …) and optionally baseline
({"baseline_version": …, "median_engagement_rate_<fc>": …,
  "median_views_per_follower_<fc>": …}).
Output: JSON of the derived keys (+ format_class). Null-safe: any missing
operand or zero denominator yields null. Ratios rounded to 4 dp."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402


def div(a, b, cap=None):
    if a is None or b in (None, 0):
        return None
    try:
        v = float(a) / float(b)
    except (TypeError, ValueError):
        return None
    if cap is not None:
        v = min(v, cap)
    return round(v, 4)


def nsum(*vals):
    present = [v for v in vals if v is not None]
    return int(sum(present)) if present else None


def derive(rec):
    fmt = rec.get("format")
    fc = rec.get("format_class") or cilib.FORMAT_CLASS.get(fmt)
    views = rec.get("views")
    reach = rec.get("reach")
    inter = nsum(rec.get("likes"), rec.get("comments"), rec.get("saves"), rec.get("shares"), rec.get("replies"))
    out = {"format_class": fc, "interactions": inter}
    out["engagement_rate"] = div(inter, views)
    out["engagement_rate_reach"] = div(inter, reach)
    out["like_rate"] = div(rec.get("likes"), views)
    out["comment_rate"] = div(rec.get("comments"), views)
    out["save_rate"] = div(rec.get("saves"), views)
    out["share_rate"] = div(rec.get("shares"), views)
    # hook_rate: IG reels 1 - skip_rate; YT retention at 30s
    sk = rec.get("skip_rate")
    if sk is not None:
        out["hook_rate"] = round(max(0.0, 1.0 - float(sk)), 4)
    elif rec.get("yt_retention_30s") is not None:
        out["hook_rate"] = round(float(rec["yt_retention_30s"]), 4)
    else:
        out["hook_rate"] = None
    # retention_rate: avg watch / duration (cap 1), else YT avg view pct
    if rec.get("avg_watch_time_sec") is not None and rec.get("duration_sec"):
        out["retention_rate"] = div(rec["avg_watch_time_sec"], rec["duration_sec"], cap=1.0)
    elif rec.get("yt_avg_view_pct") is not None:
        out["retention_rate"] = round(float(rec["yt_avg_view_pct"]), 4)
    else:
        out["retention_rate"] = None
    # conversion: follows/views; reels never expose follows -> null
    follows = rec.get("follows")
    if follows is None and rec.get("yt_subs_gained") is not None:
        follows = rec.get("yt_subs_gained")
    out["conversion_rate"] = None if fmt == "reel" else div(follows, views)
    out["profile_visit_rate"] = div(rec.get("profile_visits"), views)
    out["link_click_rate"] = div(rec.get("link_clicks"), views)
    out["story_exit_rate"] = div(rec.get("story_exits"), views)
    out["reply_rate"] = div(rec.get("replies"), views)
    fol = rec.get("followers_at_ingest")
    out["views_per_follower"] = div(views, fol)
    out["interactions_per_follower"] = div(inter, fol)
    out["views_share_24h"] = div(rec.get("views_24h"), views) if rec.get("metrics_age") in ("7d", "30d") else None
    base = rec.get("baseline") or {}
    out["engagement_index"] = div(out["engagement_rate"], base.get(f"median_engagement_rate_{fc}")) if fc else None
    out["views_index"] = div(out["views_per_follower"], base.get(f"median_views_per_follower_{fc}")) if fc else None
    out["baseline_version"] = base.get("baseline_version")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="inline JSON record (else stdin)")
    a = ap.parse_args()
    rec = json.loads(a.json) if a.json else json.load(sys.stdin)
    cilib.jprint(derive(rec))


if __name__ == "__main__":
    main()
