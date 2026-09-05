#!/usr/bin/env python3
"""Shared helpers for content-intel scripts. No third-party deps beyond PyYAML.

Every script takes --vault (or resolves it from ./content-intel.config.yaml)
and works on the filesystem. Numbers are computed here or in derive_metrics.py,
never by a model."""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML is required: pip install pyyaml")

CI_SCHEMA_VERSION = 1
CONFIG_NAME = "content-intel.config.yaml"
FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.S)

RAW_ROOTS = {"instagram": "_raw/instagram", "youtube": "_raw/youtube",
             "account": "_raw/account", "analysis": "_raw/analysis"}
ANALYTICS_DIR = "_analytics"

FORMAT_CLASS = {"reel": "short_video", "short": "short_video", "video": "long_video",
                "image": "static", "carousel": "static", "story": "ephemeral"}
FORMAT_CLASSES = ("short_video", "long_video", "static", "ephemeral")

HOOK_TYPES = ["question", "contrarian", "bold_claim", "story_open", "how_to", "listicle",
              "curiosity_gap", "pain_point", "social_proof", "direct_address",
              "demonstration", "humor", "news_trend", "other"]
TONES = ["playful", "direct", "educational", "storytelling", "inspirational",
         "provocative", "conversational", "authoritative"]
CTA_TYPES = ["follow", "comment", "save", "share", "link", "dm", "subscribe",
             "watch_next", "none", "other"]
TRANSCRIPT_SOURCES = ["youtube_captions_manual", "youtube_captions_asr", "deepgram",
                      "manual", "none", "not_applicable"]
METRICS_AGES = ["none", "24h", "7d", "30d"]

# Canonical machine frontmatter block, in order. Every raw post/story note
# carries every key; atoms copy the block unchanged.
MACHINE_KEYS = [
    # identity
    "content_id", "owner", "account_handle", "account_id", "platform", "format",
    "format_class", "format_inferred", "title", "permalink", "media_url",
    "thumbnail_url", "published", "published_dow", "published_hour_local",
    "expires_at", "duration_sec", "carousel_slides", "brief_id", "ingested_at",
    "ingest_run_id", "ingest_status", "ingest_errors",
    # inferred attributes
    "pillar", "hook_type", "hook_type_confidence", "tone", "tone_confidence",
    "attribution", "attribution_confirmed_at", "inferred_pillar",
    "inferred_hook_type", "inferred_tone", "topics", "hook_line",
    "hook_line_source", "hook_words", "caption_words", "hashtags",
    "hashtag_count", "mentions_count", "cta_type", "cta_written", "cta_spoken",
    "language",
    # transcript status
    "transcript_source", "transcript_confidence", "transcript_status",
    "transcript_words",
    # raw metrics
    "views", "reach", "likes", "comments", "saves", "shares", "replies",
    "total_interactions", "follows", "profile_visits", "profile_activity",
    "link_clicks", "story_taps_forward", "story_taps_back", "story_exits",
    "story_swipes_forward", "avg_watch_time_sec", "total_watch_time_sec",
    "skip_rate", "followers_at_ingest", "yt_impressions", "yt_impressions_ctr",
    "yt_avg_view_pct", "yt_retention_30s", "yt_subs_gained",
    "yt_analytics_source", "yt_analytics_at",
    # freshness
    "metrics_age", "metrics_fetched_at", "metrics_final", "next_refresh_at",
    "views_24h", "reach_24h", "interactions_24h", "views_7d", "reach_7d",
    "interactions_7d",
    # derived
    "interactions", "engagement_rate", "engagement_rate_reach", "like_rate",
    "comment_rate", "save_rate", "share_rate", "hook_rate", "retention_rate",
    "conversion_rate", "profile_visit_rate", "link_click_rate",
    "story_exit_rate", "reply_rate", "views_per_follower",
    "interactions_per_follower", "views_share_24h", "engagement_index",
    "views_index", "baseline_version",
    # comments
    "comments_fetched", "comments_fetched_at", "comments_truncated",
    "comment_sentiment", "comment_themes", "comment_questions_count",
]
RAW_METRIC_KEYS = MACHINE_KEYS[MACHINE_KEYS.index("views"):MACHINE_KEYS.index("yt_analytics_at") + 1]
DERIVED_KEYS = MACHINE_KEYS[MACHINE_KEYS.index("interactions"):MACHINE_KEYS.index("baseline_version") + 1]
SNAPSHOT_KEYS = ["views_24h", "reach_24h", "interactions_24h", "views_7d", "reach_7d", "interactions_7d"]

ACCOUNT_KEYS = [
    "snapshot_id", "platform", "account_handle", "account_id", "snapshot_date",
    "period_days", "followers", "net_follows", "reach", "views",
    "accounts_engaged", "total_interactions", "profile_links_taps",
    "online_peak_hours", "online_peak_days", "video_count", "demographics_ok",
    "top_countries", "top_cities", "age_buckets", "gender_split",
    "engaged_rate", "follower_growth_rate", "ingested_at", "ingest_run_id",
]

BODY_SECTIONS = ["## Profile", "## Caption", "## Transcript", "## Metrics",
                 "## Comments", "## Attribution (inferred)", "## Attribution",
                 "## Ingest Notes"]


# ----------------------------------------------------------------- time/paths

def now_iso():
    forced = os.environ.get("CI_NOW")
    if forced:
        return forced
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def now_dt():
    return parse_dt(now_iso())


def parse_dt(s):
    if s is None:
        return None
    if isinstance(s, _dt.datetime):
        return s if s.tzinfo else s.replace(tzinfo=_dt.timezone.utc)
    if isinstance(s, _dt.date):
        return _dt.datetime(s.year, s.month, s.day, tzinfo=_dt.timezone.utc)
    s = str(s).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    d = _dt.datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=_dt.timezone.utc)


def today():
    return now_dt().date().isoformat()


def iso_week(d=None):
    d = (d or now_dt()).date()
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def find_config(start=None):
    p = Path(start or os.getcwd()).resolve()
    for cand in [p, *p.parents]:
        c = cand / CONFIG_NAME
        if c.exists():
            return c
    return None


def load_config(path=None):
    c = Path(path) if path else find_config()
    if not c or not c.exists():
        raise SystemExit(f"no {CONFIG_NAME} found in this directory or its parents — run /ci-init")
    data = yaml.safe_load(c.read_text(encoding="utf-8")) or {}
    data["_config_path"] = str(c)
    return data


def vault_from_args(args):
    v = getattr(args, "vault", None)
    if v:
        return Path(v).expanduser().resolve()
    cfg = load_config()
    return Path(cfg["vault_path"]).expanduser().resolve()


# ----------------------------------------------------------------- notes I/O

def split_frontmatter(text):
    m = FM_RE.match(text)
    if not m:
        return None, text
    return m.group(1), text[m.end():]


def read_note(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    fm_str, body = split_frontmatter(text)
    fm = {}
    if fm_str is not None:
        try:
            fm = yaml.safe_load(fm_str) or {}
        except yaml.YAMLError:
            fm = {}
        if not isinstance(fm, dict):
            fm = {}
    return fm, body


def dump_frontmatter(fm):
    return yaml.safe_dump(fm, sort_keys=False, allow_unicode=True, default_flow_style=False, width=1000)


def write_note(path, fm, body):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "---\n" + dump_frontmatter(fm) + "---\n" + body.lstrip("\n")
    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text, encoding="utf-8")
    return path


def body_sha256(body):
    return hashlib.sha256(body.strip().encode("utf-8")).hexdigest()


def sections(body):
    """Ordered list of (heading_line_or_None, text) split on top-level `## `."""
    out, cur, buf = [], None, []
    for line in body.splitlines():
        if line.startswith("## "):
            out.append((cur, "\n".join(buf)))
            cur, buf = line.strip(), []
        else:
            buf.append(line)
    out.append((cur, "\n".join(buf)))
    return out


def get_section(body, heading):
    for h, t in sections(body):
        if h and h.lower() == heading.lower():
            return t
    return None


def replace_section(body, heading, new_text):
    """Replace the text under `heading` (create at end if absent)."""
    parts = sections(body)
    found = False
    out = []
    for h, t in parts:
        if h and h.lower() == heading.lower():
            out.append((h, "\n" + new_text.strip("\n") + "\n"))
            found = True
        else:
            out.append((h, t))
    if not found:
        out.append((heading, "\n" + new_text.strip("\n") + "\n"))
    chunks = []
    for h, t in out:
        if h is None:
            chunks.append(t.rstrip("\n") + "\n" if t.strip() else "")
        else:
            chunks.append(h + "\n" + t.strip("\n") + "\n\n")
    return "".join(chunks).rstrip("\n") + "\n"


# -------------------------------------------------------------- raw note walk

def raw_post_paths(vault):
    vault = Path(vault)
    out = []
    for plat in ("instagram", "youtube"):
        d = vault / RAW_ROOTS[plat]
        if d.exists():
            out.extend(sorted(p for p in d.glob("*.md")))
    return out


def raw_account_paths(vault):
    d = Path(vault) / RAW_ROOTS["account"]
    return sorted(d.glob("*.md")) if d.exists() else []


def load_raw_posts(vault):
    rows = []
    for p in raw_post_paths(vault):
        fm, body = read_note(p)
        if fm.get("content_id"):
            fm["_path"] = str(p)
            fm["_rel"] = str(p.relative_to(vault))
            rows.append(fm)
    return rows


# ------------------------------------------------------------------ rendering

def fmt_num(v, pct=False):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return str(v).lower()
    if isinstance(v, float):
        return f"{v*100:.1f}%" if pct else (f"{v:.4f}".rstrip("0").rstrip(".") if v < 1000 else f"{v:,.0f}")
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


RATE_KEYS = ["engagement_rate", "engagement_rate_reach", "like_rate", "comment_rate",
             "save_rate", "share_rate", "hook_rate", "retention_rate", "conversion_rate",
             "profile_visit_rate", "link_click_rate", "story_exit_rate", "reply_rate",
             "views_share_24h"]
COUNT_KEYS = ["views", "reach", "likes", "comments", "saves", "shares", "replies",
              "follows", "profile_visits", "profile_activity", "link_clicks",
              "story_taps_forward", "story_taps_back", "story_exits",
              "story_swipes_forward", "interactions", "yt_impressions", "yt_subs_gained"]


def render_metrics_table(fm):
    """Markdown table of the metric block: counts with 24h/7d/latest columns,
    then ratios, then watch-time. Ends with the provenance marker so an atom
    author can copy it verbatim."""
    lines = ["| metric | 24h | 7d | latest |", "|---|---|---|---|"]
    for k in ["views", "reach", "interactions"]:
        lines.append(f"| {k} | {fmt_num(fm.get(k + '_24h'))} | {fmt_num(fm.get(k + '_7d'))} | {fmt_num(fm.get(k))} |")
    for k in COUNT_KEYS:
        if k in ("views", "reach", "interactions"):
            continue
        if fm.get(k) is not None:
            lines.append(f"| {k} | | | {fmt_num(fm.get(k))} |")
    for k in ["avg_watch_time_sec", "total_watch_time_sec", "duration_sec", "skip_rate",
              "yt_impressions_ctr", "yt_avg_view_pct", "yt_retention_30s"]:
        if fm.get(k) is not None:
            lines.append(f"| {k} | | | {fmt_num(fm.get(k), pct=k in ('skip_rate','yt_impressions_ctr','yt_avg_view_pct','yt_retention_30s'))} |")
    lines.append("| | | | |")
    for k in RATE_KEYS:
        if fm.get(k) is not None:
            lines.append(f"| {k} | | | {fmt_num(fm.get(k), pct=True)} |")
    for k in ["views_per_follower", "interactions_per_follower", "engagement_index", "views_index"]:
        if fm.get(k) is not None:
            lines.append(f"| {k} | | | {fmt_num(fm.get(k))} |")
    lines.append(f"| metrics_age | | | {fm.get('metrics_age')} |")
    lines.append(f"| metrics_fetched_at | | | {fm.get('metrics_fetched_at')} |")
    lines.append(f"| baseline_version | | | {fm.get('baseline_version')} |")
    return "\n".join(lines) + " ^[extracted]"


def render_profile(fm):
    """One prose sentence naming platform, format, pillar, hook type, tone and
    headline ratios, so text retrieval (qmd) matches on words."""
    plat = "Instagram" if fm.get("platform") == "instagram" else "YouTube"
    bits = [f"{plat} {fm.get('format')} published {str(fm.get('published'))[:10]}"]
    if fm.get("pillar"):
        bits.append(f"in the {fm['pillar']} pillar")
    if fm.get("hook_type"):
        bits.append(f"opening with a {str(fm['hook_type']).replace('_', ' ')} hook")
    if fm.get("tone"):
        bits.append(f"in a {fm['tone']} tone")
    if fm.get("cta_type") and fm.get("cta_type") != "none":
        bits.append(f"with a {fm['cta_type']} call to action")
    s = ", ".join(bits) + "."
    perf = []
    if fm.get("views") is not None:
        perf.append(f"{fmt_num(fm['views'])} views")
    if fm.get("engagement_rate") is not None:
        perf.append(f"engagement rate {fmt_num(fm['engagement_rate'], pct=True)}")
    if fm.get("comment_rate") is not None:
        perf.append(f"comment rate {fmt_num(fm['comment_rate'], pct=True)}")
    if fm.get("save_rate") is not None:
        perf.append(f"save rate {fmt_num(fm['save_rate'], pct=True)}")
    if fm.get("hook_rate") is not None:
        perf.append(f"hook rate {fmt_num(fm['hook_rate'], pct=True)}")
    if fm.get("engagement_index") is not None:
        perf.append(f"engagement index {fmt_num(fm['engagement_index'])} versus baseline")
    if perf:
        s += " Performance at " + str(fm.get("metrics_age")) + ": " + ", ".join(perf) + "."
    if fm.get("transcript_status") in ("missing", "low_confidence"):
        s += f" Transcript {str(fm['transcript_status']).replace('_', ' ')}."
    return s + " ^[extracted]"


def jprint(obj):
    print(json.dumps(obj, indent=1, ensure_ascii=False, default=str))
