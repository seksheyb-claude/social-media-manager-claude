#!/usr/bin/env python3
"""Render one raw post/story note under <vault>/_raw/<platform>/<content_id>.md.

Input: JSON payload (--json inline, --file path, or stdin) holding any subset of
the machine keys (see cilib.MACHINE_KEYS) plus:
  "text": {"caption": str|null, "transcript": str|null,
           "comments": [{"text": str, "likes": int, "owner": bool}],
           "attribution_reasoning": str|null, "ingest_notes": str|null}
The script fills every remaining machine key (null when unknown), derives
counts from the text (caption_words, hashtags, hook_words, transcript_words),
classifies transcript_status and metrics_age, writes snapshot columns,
computes derived ratios via derive_metrics.derive using
<vault>/_analytics/baseline.json when present, and renders the fixed body
sections. Re-running on an existing note is a full re-ingest that preserves
ingested_at, the frozen inferred_* values, confirmed attribution, and any
snapshot already recorded. Prints a one-line JSON summary."""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402
from derive_metrics import derive  # noqa: E402

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

DOW = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def bucket(published, fetched):
    """metrics_age bucket from age = fetched - published."""
    if published is None or fetched is None:
        return "none"
    age = cilib.parse_dt(fetched) - cilib.parse_dt(published)
    h = age.total_seconds() / 3600.0
    if h < 18:
        return "none"
    if h < 6 * 24:
        return "24h"
    if h < 28 * 24:
        return "7d"
    return "30d"


def next_refresh(published, age, fmt):
    if fmt == "story" or age == "30d" or published is None:
        return None
    p = cilib.parse_dt(published)
    days = {"none": 1, "24h": 7, "7d": 30}[age]
    return (p + dt.timedelta(days=days)).isoformat()


def words(s):
    return len(re.findall(r"\S+", s or ""))


def transcript_status(source, conf, fmt):
    if fmt in ("image", "carousel"):
        return "not_applicable"
    if source in (None, "none"):
        return "missing"
    if source == "not_applicable":
        return "not_applicable"
    if conf is None:
        return "ok" if source in ("youtube_captions_manual", "manual") else "low_confidence"
    return "ok" if float(conf) >= 0.80 else "low_confidence"


def default_confidence(source, conf):
    if conf is not None:
        return conf
    return {"youtube_captions_manual": 0.98, "youtube_captions_asr": 0.75, "manual": 1.0}.get(source)


def local_parts(published, tz):
    if not published:
        return None, None
    d = cilib.parse_dt(published)
    if tz and ZoneInfo:
        try:
            d = d.astimezone(ZoneInfo(tz))
        except Exception:
            pass
    return DOW[d.weekday()], d.hour


def load_baseline(vault):
    p = Path(vault) / cilib.ANALYTICS_DIR / "baseline.json"
    if p.exists():
        try:
            return json.loads(p.read_text())
        except Exception:
            return {}
    return {}


def build(payload, vault, tz, run_id):
    text = payload.pop("text", {}) or {}
    fm = {k: None for k in cilib.MACHINE_KEYS}
    for k, v in payload.items():
        if k in fm:
            fm[k] = v
    cid = fm["content_id"]
    if not cid or not fm.get("platform"):
        raise SystemExit("payload needs content_id and platform")
    plat = fm["platform"]
    out_path = Path(vault) / cilib.RAW_ROOTS[plat] / f"{cid}.md"

    existing = {}
    if out_path.exists():
        existing, _ = cilib.read_note(out_path)

    now = cilib.now_iso()
    fm["owner"] = fm.get("owner") or "client"
    fm["ingested_at"] = existing.get("ingested_at") or now
    fm["ingest_run_id"] = run_id or f"ingest-{now[:16].replace(':', '')}"
    fm["ingest_status"] = fm.get("ingest_status") or "ok"
    fm["ingest_errors"] = fm.get("ingest_errors") or []
    fm["format_class"] = cilib.FORMAT_CLASS.get(fm.get("format"))
    fm["format_inferred"] = bool(fm.get("format_inferred") or False)
    fm["published_dow"], fm["published_hour_local"] = local_parts(fm.get("published"), tz)
    if fm.get("format") == "story" and fm.get("published") and not fm.get("expires_at"):
        fm["expires_at"] = (cilib.parse_dt(fm["published"]) + dt.timedelta(hours=24)).isoformat()

    cap = text.get("caption") or ""
    tr = text.get("transcript")
    fm["caption_words"] = words(cap)
    if fm.get("hashtags") is None:
        fm["hashtags"] = [h.lstrip("#").lower() for h in re.findall(r"#\w+", cap)]
    fm["hashtag_count"] = len(fm["hashtags"] or [])
    if fm.get("mentions_count") is None:
        fm["mentions_count"] = len(re.findall(r"(?<!\w)@\w+", cap))
    fm["topics"] = fm.get("topics") or []
    if not fm.get("hook_line"):
        if tr and tr.strip():
            fm["hook_line"] = " ".join(re.findall(r"\S+", tr)[:15])
            fm["hook_line_source"] = "transcript"
        elif cap.strip():
            fm["hook_line"] = cap.strip().splitlines()[0][:160]
            fm["hook_line_source"] = "caption"
        elif fm.get("title"):
            fm["hook_line"] = fm["title"]
            fm["hook_line_source"] = "title"
        else:
            fm["hook_line_source"] = "none"
    fm["hook_line_source"] = fm.get("hook_line_source") or ("transcript" if tr else "caption")
    fm["hook_words"] = words(fm.get("hook_line"))
    if not fm.get("title"):
        fm["title"] = (cap.strip().splitlines()[0][:60] if cap.strip() else cid)
    fm["cta_type"] = fm.get("cta_type") or "none"

    # transcript
    src = fm.get("transcript_source")
    if fm.get("format") in ("image", "carousel"):
        src = "not_applicable"
    src = src or "none"
    fm["transcript_source"] = src
    fm["transcript_confidence"] = default_confidence(src, fm.get("transcript_confidence"))
    fm["transcript_status"] = transcript_status(src, fm["transcript_confidence"], fm.get("format"))
    fm["transcript_words"] = words(tr) if tr else None

    # attribution: freeze first inference; keep confirmations
    for k in ("pillar", "hook_type", "tone"):
        frozen = f"inferred_{k}"
        fm[frozen] = existing.get(frozen) or fm.get(frozen) or fm.get(k)
        if existing.get("attribution") == "confirmed":
            fm[k] = existing.get(k)
    if existing.get("attribution") == "confirmed":
        fm["attribution"] = "confirmed"
        fm["attribution_confirmed_at"] = existing.get("attribution_confirmed_at")
    else:
        fm["attribution"] = fm.get("attribution") or "inferred"
    fm["hook_type_confidence"] = fm.get("hook_type_confidence")
    fm["tone_confidence"] = fm.get("tone_confidence")
    fm["yt_analytics_source"] = fm.get("yt_analytics_source") or ("none" if plat == "youtube" else None)

    # freshness + snapshots
    fetched = fm.get("metrics_fetched_at") or now
    has_metrics = any(fm.get(k) is not None for k in ("views", "reach", "likes", "comments"))
    fm["metrics_fetched_at"] = fetched if has_metrics else None
    age = bucket(fm.get("published"), fetched) if has_metrics else "none"
    prev_age = existing.get("metrics_age") or "none"
    if cilib.METRICS_AGES.index(prev_age) > cilib.METRICS_AGES.index(age):
        age = prev_age
    if fm.get("format") == "story" and has_metrics:
        age = "24h"
    fm["metrics_age"] = age
    for k in cilib.SNAPSHOT_KEYS:
        fm[k] = existing.get(k)
    inter = None
    present = [fm.get(k) for k in ("likes", "comments", "saves", "shares", "replies") if fm.get(k) is not None]
    if present:
        inter = int(sum(present))
    if age in ("24h", "7d") and has_metrics:
        for base, val in (("views", fm.get("views")), ("reach", fm.get("reach")), ("interactions", inter)):
            key = f"{base}_{age}"
            if fm.get(key) is None:
                fm[key] = val
    fm["metrics_final"] = bool(age == "30d" or fm.get("format") == "story")
    fm["next_refresh_at"] = next_refresh(fm.get("published"), age, fm.get("format"))

    # derived
    rec = {k: fm.get(k) for k in cilib.RAW_METRIC_KEYS + cilib.SNAPSHOT_KEYS}
    rec.update({"format": fm.get("format"), "duration_sec": fm.get("duration_sec"),
                "metrics_age": age, "baseline": load_baseline(vault)})
    d = derive(rec)
    for k in cilib.DERIVED_KEYS:
        fm[k] = d.get(k)

    # comments
    comments = text.get("comments") or []
    fm["comments_fetched"] = fm.get("comments_fetched") if fm.get("comments_fetched") is not None else len(comments)
    fm["comments_fetched_at"] = fm.get("comments_fetched_at") or (now if comments else None)
    fm["comments_truncated"] = bool(fm.get("comments_truncated") or False)
    fm["comment_themes"] = fm.get("comment_themes") or []
    if fm.get("comment_questions_count") is None and comments:
        fm["comment_questions_count"] = sum(1 for c in comments if "?" in (c.get("text") or ""))

    # wiki-pipeline raw-note header
    native = cid.split("-", 1)[1] if "-" in cid else cid
    head = {"source_path": f"{plat}:{native}", "file_name": f"{cid}.md",
            "extracted_at": now, "ci_schema_version": cilib.CI_SCHEMA_VERSION}
    full = {**head, **fm}

    body = render_body(fm, text, comments)
    return out_path, full, body


def render_body(fm, text, comments):
    parts = [f"# {fm['title']}", ""]
    parts += ["## Profile", cilib.render_profile(fm), ""]
    cap = (text.get("caption") or "").strip()
    parts += ["## Caption", cap if cap else "(no caption)", ""]
    tr = (text.get("transcript") or "").strip()
    if fm.get("transcript_status") == "not_applicable":
        parts += ["## Transcript", "(static post — caption is the content)", ""]
    elif tr:
        marker = " ^[ambiguous]" if fm.get("transcript_status") == "low_confidence" else ""
        parts += ["## Transcript", tr + marker, ""]
    else:
        parts += ["## Transcript", f"(no transcript — transcript_source: {fm.get('transcript_source')})", ""]
    parts += ["## Metrics", cilib.render_metrics_table(fm), ""]
    if comments:
        lines = []
        for c in sorted(comments, key=lambda c: -(c.get("likes") or 0))[:20]:
            who = "(owner) " if c.get("owner") else ""
            t = re.sub(r"\s+", " ", (c.get("text") or "")).strip()
            t = re.sub(r"(?<!\w)@\w+", "@user", t)
            lines.append(f"- ({c.get('likes') or 0} likes) {who}{t}")
        parts += ["## Comments", "\n".join(lines), ""]
    else:
        parts += ["## Comments", "(no comments fetched)", ""]
    head = "## Attribution" if fm.get("attribution") == "confirmed" else "## Attribution (inferred)"
    mk = "^[extracted]" if fm.get("attribution") == "confirmed" else "^[inferred]"
    att = [f"pillar: {fm.get('pillar')} · hook_type: {fm.get('hook_type')} (confidence {fm.get('hook_type_confidence')}) · "
           f"tone: {fm.get('tone')} (confidence {fm.get('tone_confidence')}) · cta_type: {fm.get('cta_type')} {mk}"]
    if text.get("attribution_reasoning"):
        att.append("")
        att.append(text["attribution_reasoning"].strip() + f" {mk}")
    parts += [head, "\n".join(att), ""]
    notes = (text.get("ingest_notes") or "").strip()
    parts += ["## Ingest Notes", notes if notes else f"ingest_status: {fm.get('ingest_status')}; errors: {fm.get('ingest_errors') or 'none'}", ""]
    return "\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault")
    ap.add_argument("--json")
    ap.add_argument("--file")
    ap.add_argument("--tz")
    ap.add_argument("--run-id")
    a = ap.parse_args()
    vault = cilib.vault_from_args(a)
    tz = a.tz
    if not tz:
        try:
            tz = cilib.load_config().get("timezone")
        except SystemExit:
            tz = None
    if a.json:
        payload = json.loads(a.json)
    elif a.file:
        payload = json.loads(Path(a.file).read_text())
    else:
        payload = json.load(sys.stdin)
    path, fm, body = build(payload, vault, tz, a.run_id)
    cilib.write_note(path, fm, body)
    print(json.dumps({"path": str(path), "content_id": fm["content_id"], "metrics_age": fm["metrics_age"],
                      "transcript_status": fm["transcript_status"], "engagement_rate": fm["engagement_rate"]}))


if __name__ == "__main__":
    main()
