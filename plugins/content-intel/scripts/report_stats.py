#!/usr/bin/env python3
"""Compute the weekly/monthly analytics report over the raw layer. Every
number here is derived from raw post/account notes already carrying
`derive_metrics.py` output — this script only aggregates (median/count/share),
never re-derives a ratio.

  report_stats.py --vault V [--week YYYY-Www | --month YYYY-MM | --window-days N]
                   [--min-n 3] [--out path]

With none of --week/--month/--window-days given, defaults to the current ISO
week. Prints JSON; writes <vault>/_analytics/stats/<period_id>.json unless
--out is given (pass --out - for stdout only, no file write).

Sections (see docs/QUERYING.md for the shapes consumed by ci-analyze):
  period                       bounds + kind
  format_class_vs_baseline     period posts vs baseline.json per format_class
  format_table                 format x {comment_rate, engagement_rate,
                                save_rate}, over the period AND trailing 30d
  hook_type_table               hook_type x {save_rate, share_rate,
                                conversion_rate, engagement_proxy}, trailing
                                30d, using interactions_7d/views_7d as an
                                engagement proxy where the 7d snapshot exists
                                (else the post's current engagement_rate);
                                excludes transcript-sourced hooks whose
                                transcript is low_confidence; conversion_rate
                                omitted entirely when every qualifying post
                                has it null; cells with n < min_n are flagged
  tone_table                    tone x {engagement_rate, retention_rate, hook_rate}, period
  pillar_mix                    period: share of posts + median engagement_index per pillar
  persona_comment_theme_x_format  comment_themes -> format -> count, period
  hour_table / dow_table        published_hour_local / published_dow -> n, median engagement_rate, period
  top_bottom                    top/bottom 3 by engagement_index and by comment_rate, period, with rel paths
  follower_delta                latest two _raw/account snapshots per platform
  staleness_days                days since the newest ingested_at, vault-wide
  data_quality                  transcript_status low_confidence/missing counts, vault-wide
  attribution_pending           count of posts with attribution != confirmed, vault-wide
"""
import argparse
import datetime as dt
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402

PERIOD_METRICS = ["comment_rate", "engagement_rate", "save_rate"]
HOOK_METRICS = ["save_rate", "share_rate", "conversion_rate"]
TONE_METRICS = ["engagement_rate", "retention_rate", "hook_rate"]


# --------------------------------------------------------------------- math

def _median(vals, nd=4):
    return round(statistics.median(vals), nd) if vals else None


def _pct(vals, p, nd=4):
    if not vals:
        return None
    vals = sorted(vals)
    k = (len(vals) - 1) * p
    f, c = int(k), min(int(k) + 1, len(vals) - 1)
    return round(vals[f] + (vals[c] - vals[f]) * (k - f), nd)


def _nums(rows, key):
    return [float(r[key]) for r in rows if r.get(key) is not None]


def is_client(r):
    return (r.get("owner") or "client") == "client"


# ------------------------------------------------------------------ periods

def week_bounds(week_id):
    y, wk = week_id.split("-W")
    start = dt.date.fromisocalendar(int(y), int(wk), 1)
    return start, start + dt.timedelta(days=7)


def month_bounds(month_id):
    y, m = (int(x) for x in month_id.split("-"))
    start = dt.date(y, m, 1)
    end = dt.date(y + 1, 1, 1) if m == 12 else dt.date(y, m + 1, 1)
    return start, end


def as_dt(d):
    return dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc)


def resolve_period(args):
    if args.week:
        start, end = week_bounds(args.week)
        return args.week, "week", as_dt(start), as_dt(end)
    if args.month:
        start, end = month_bounds(args.month)
        return args.month, "month", as_dt(start), as_dt(end)
    if args.window_days:
        end_dt = cilib.now_dt()
        start_dt = end_dt - dt.timedelta(days=args.window_days)
        return f"{args.window_days}d-{end_dt.date().isoformat()}", "window_days", start_dt, end_dt
    week_id = cilib.iso_week()
    start, end = week_bounds(week_id)
    return week_id, "week", as_dt(start), as_dt(end)


def in_range(r, start_dt, end_dt):
    p = r.get("published")
    if not p:
        return False
    d = cilib.parse_dt(p)
    return start_dt <= d < end_dt


# ------------------------------------------------------------------ tables

def format_class_vs_baseline(period_rows, baseline):
    out = {}
    for fc in cilib.FORMAT_CLASSES:
        sub = [r for r in period_rows if r.get("format_class") == fc]
        idx_vals = _nums(sub, "engagement_index")
        out[fc] = {
            "n": len(sub),
            "median_engagement_rate": _median(_nums(sub, "engagement_rate")),
            "baseline_median_engagement_rate": baseline.get(f"median_engagement_rate_{fc}"),
            "engagement_index": {
                "n": len(idx_vals),
                "median": _median(idx_vals),
                "p25": _pct(idx_vals, 0.25),
                "p75": _pct(idx_vals, 0.75),
                "min": round(min(idx_vals), 4) if idx_vals else None,
                "max": round(max(idx_vals), 4) if idx_vals else None,
            },
        }
    return out


def format_metric_table(rows, min_n):
    out = {}
    fmts = sorted({r.get("format") for r in rows if r.get("format")})
    for fmt in fmts:
        sub = [r for r in rows if r.get("format") == fmt]
        cell = {"n": len(sub)}
        for m in PERIOD_METRICS:
            vals = _nums(sub, m)
            cell[m] = _median(vals)
        cell["low_confidence"] = len(sub) < min_n
        out[fmt] = cell
    return out


def hook_type_table(rows, min_n):
    """rows already restricted to the trailing-30d window; excludes
    transcript-sourced hooks whose transcript is low_confidence (caption
    hooks are kept regardless of transcript status)."""
    hook_rows = [r for r in rows
                 if not (r.get("transcript_status") == "low_confidence"
                         and r.get("hook_line_source") == "transcript")]

    def proxy(r):
        v7, i7 = r.get("views_7d"), r.get("interactions_7d")
        if v7 not in (None, 0) and i7 is not None:
            return round(float(i7) / float(v7), 4)
        return r.get("engagement_rate")

    conv_seen = _nums(hook_rows, "conversion_rate")
    include_conversion = bool(conv_seen)

    groups = {}
    for r in hook_rows:
        ht = r.get("hook_type")
        if not ht:
            continue
        groups.setdefault(ht, []).append(r)

    out = {}
    for ht, grows in sorted(groups.items()):
        cell = {"n": len(grows)}
        for m in ("save_rate", "share_rate"):
            vals = _nums(grows, m)
            cell[m] = {"n": len(vals), "median": _median(vals), "low_confidence": len(vals) < min_n}
        proxy_vals = [v for v in (proxy(r) for r in grows) if v is not None]
        cell["engagement_proxy"] = {"n": len(proxy_vals), "median": _median(proxy_vals),
                                     "low_confidence": len(proxy_vals) < min_n}
        if include_conversion:
            vals = _nums(grows, "conversion_rate")
            cell["conversion_rate"] = {"n": len(vals), "median": _median(vals), "low_confidence": len(vals) < min_n}
        out[ht] = cell
    return out, include_conversion


def tone_table(rows, min_n):
    groups = {}
    for r in rows:
        t = r.get("tone")
        if not t:
            continue
        groups.setdefault(t, []).append(r)
    out = {}
    for t, grows in sorted(groups.items()):
        cell = {"n": len(grows)}
        for m in TONE_METRICS:
            vals = _nums(grows, m)
            cell[m] = {"n": len(vals), "median": _median(vals), "low_confidence": len(vals) < min_n}
        out[t] = cell
    return out


def pillar_mix(rows):
    total = len(rows)
    groups = {}
    for r in rows:
        p = r.get("pillar") or "unassigned"
        groups.setdefault(p, []).append(r)
    out = {}
    for p, grows in sorted(groups.items()):
        out[p] = {
            "n": len(grows),
            "share": round(len(grows) / total, 4) if total else None,
            "median_engagement_index": _median(_nums(grows, "engagement_index")),
        }
    return out


def persona_comment_theme_x_format(rows):
    out = {}
    for r in rows:
        fmt = r.get("format")
        for theme in (r.get("comment_themes") or []):
            out.setdefault(theme, {}).setdefault(fmt, 0)
            out[theme][fmt] += 1
    return out


def hour_dow_tables(rows):
    hours, dows = {}, {}
    for r in rows:
        h = r.get("published_hour_local")
        if h is not None:
            hours.setdefault(h, []).append(r)
        d = r.get("published_dow")
        if d:
            dows.setdefault(d, []).append(r)
    hour_out = {str(h): {"n": len(grows), "median_engagement_rate": _median(_nums(grows, "engagement_rate"))}
                for h, grows in sorted(hours.items())}
    dow_order = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    dow_out = {d: {"n": len(dows[d]), "median_engagement_rate": _median(_nums(dows[d], "engagement_rate"))}
               for d in dow_order if d in dows}
    return hour_out, dow_out


def top_bottom(rows, key, n=3):
    qualifying = [r for r in rows if r.get(key) is not None]
    ranked = sorted(qualifying, key=lambda r: float(r[key]), reverse=True)

    def entry(r):
        return {"content_id": r.get("content_id"), "rel": r.get("_rel"), "format": r.get("format"), "value": r.get(key)}

    top = [entry(r) for r in ranked[:n]]
    bottom = [entry(r) for r in list(reversed(ranked))[:n]]
    return top, bottom


def follower_delta(vault):
    snaps = {}
    for p in cilib.raw_account_paths(vault):
        fm, _ = cilib.read_note(p)
        plat = fm.get("platform")
        if not plat or not fm.get("snapshot_date"):
            continue
        snaps.setdefault(plat, []).append(fm)
    out = {}
    for plat, rows in snaps.items():
        rows.sort(key=lambda r: str(r.get("snapshot_date")))
        latest = rows[-1]
        prev = rows[-2] if len(rows) >= 2 else None
        lf, pf = latest.get("followers"), prev.get("followers") if prev else None
        delta = (lf - pf) if (lf is not None and pf is not None) else None
        out[plat] = {
            "latest_date": latest.get("snapshot_date"), "latest_followers": lf,
            "prev_date": prev.get("snapshot_date") if prev else None, "prev_followers": pf,
            "delta": delta,
            "delta_pct": round(delta / pf, 4) if (delta is not None and pf) else None,
        }
    return out


def staleness_days(all_rows, now):
    stamps = [cilib.parse_dt(r["ingested_at"]) for r in all_rows if r.get("ingested_at")]
    if not stamps:
        return None
    return round((now - max(stamps)).total_seconds() / 86400.0, 2)


def data_quality(all_rows):
    return {
        "total_posts": len(all_rows),
        "transcript_low_confidence": sum(1 for r in all_rows if r.get("transcript_status") == "low_confidence"),
        "transcript_missing": sum(1 for r in all_rows if r.get("transcript_status") == "missing"),
    }


def attribution_pending(all_rows):
    return sum(1 for r in all_rows if (r.get("attribution") or "inferred") != "confirmed")


def load_baseline(vault):
    p = Path(vault) / cilib.ANALYTICS_DIR / "baseline.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


# --------------------------------------------------------------------- main

def compute(vault, args):
    period_id, kind, start_dt, end_dt = resolve_period(args)
    now = cilib.now_dt()
    min_n = args.min_n

    all_rows = cilib.load_raw_posts(vault)
    client_rows = [r for r in all_rows if is_client(r)]

    period_rows = [r for r in client_rows if in_range(r, start_dt, end_dt)]
    trailing_start = now - dt.timedelta(days=30)
    trailing_rows = [r for r in client_rows if in_range(r, trailing_start, now)]

    baseline = load_baseline(vault)
    hook_table, conversion_included = hook_type_table(trailing_rows, min_n)

    result = {
        "vault": str(vault),
        "computed_at": cilib.now_iso(),
        "min_n": min_n,
        "period": {"id": period_id, "kind": kind, "start": start_dt.isoformat(), "end": end_dt.isoformat()},
        "posts_in_period": len(period_rows),
        "posts_trailing_30d": len(trailing_rows),
        "format_class_vs_baseline": format_class_vs_baseline(period_rows, baseline),
        "format_table": {
            "period": format_metric_table(period_rows, min_n),
            "trailing_30d": format_metric_table(trailing_rows, min_n),
        },
        "hook_type_table": hook_table,
        "hook_type_conversion_included": conversion_included,
        "tone_table": tone_table(period_rows, min_n),
        "pillar_mix": pillar_mix(period_rows),
        "persona_comment_theme_x_format": persona_comment_theme_x_format(period_rows),
        "follower_delta": follower_delta(vault),
        "staleness_days": staleness_days(all_rows, now),
        "data_quality": data_quality(all_rows),
        "attribution_pending": attribution_pending(all_rows),
    }
    hour_out, dow_out = hour_dow_tables(period_rows)
    result["hour_table"] = hour_out
    result["dow_table"] = dow_out
    top_ei, bottom_ei = top_bottom(period_rows, "engagement_index")
    top_cr, bottom_cr = top_bottom(period_rows, "comment_rate")
    result["top_bottom"] = {
        "top_engagement_index": top_ei, "bottom_engagement_index": bottom_ei,
        "top_comment_rate": top_cr, "bottom_comment_rate": bottom_cr,
    }
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--week", help="YYYY-Www")
    g.add_argument("--month", help="YYYY-MM")
    g.add_argument("--window-days", type=int)
    ap.add_argument("--min-n", type=int, default=3)
    ap.add_argument("--out", help="output path; '-' prints JSON only, no file write")
    a = ap.parse_args()
    vault = cilib.vault_from_args(a)
    result = compute(vault, a)

    if a.out == "-":
        written = None
    else:
        if a.out:
            out_path = Path(a.out)
        else:
            out_path = Path(vault) / cilib.ANALYTICS_DIR / "stats" / f"{result['period']['id']}.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        written = str(out_path)
    if written:
        result["written"] = written
    cilib.jprint(result)


if __name__ == "__main__":
    main()
