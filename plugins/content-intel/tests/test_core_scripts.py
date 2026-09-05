#!/usr/bin/env python3
"""Unit tests for the content-intel core scripts: derive_metrics, write_raw_post,
refresh_raw, due_refresh, rollup, baseline, ci_config, find_wiki_pipeline.

Most scripts are exercised by importing their module and calling the pure
function directly (fast, precise). ci_config.py and find_wiki_pipeline.py are
exercised as subprocesses because their behavior depends on process exit
codes and environment variables (HOME, WIKI_PIPELINE_ROOT).

Scratch vault fixtures live under tests/scratch-vault-core/<test node name>,
created fresh and torn down per test.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import cilib  # noqa: E402
import derive_metrics  # noqa: E402
import write_raw_post  # noqa: E402
import refresh_raw  # noqa: E402
import due_refresh  # noqa: E402
import rollup  # noqa: E402
import baseline  # noqa: E402

SCRATCH_ROOT = Path(__file__).resolve().parent / "scratch-vault-core"

WIKI_PIPELINE_ROOT = (
    "/Users/sekshey/Library/Application Support/Claude/local-agent-mode-sessions/"
    "d02cc727-7681-40db-aff2-878a43a950da/47828316-d8fb-4bb6-8adf-f583f8170675/"
    "rpm/plugin_01P6DK7M9d5fn86CHKkHXm1m"
)


@pytest.fixture
def vault(request):
    d = SCRATCH_ROOT / request.node.name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    yield d
    shutil.rmtree(d, ignore_errors=True)


def do_build(vault, payload, tz=None, run_id=None):
    """Run write_raw_post.build, write the note, and read it back (round-trips
    through YAML so serialization bugs show up too)."""
    path, fm, body = write_raw_post.build(payload, vault, tz, run_id)
    cilib.write_note(path, fm, body)
    read_fm, read_body = cilib.read_note(path)
    return path, read_fm, read_body


def write_raw_fm(vault, plat, content_id, extra):
    """Write a minimal raw note directly (bypassing write_raw_post) for tests
    that only need specific frontmatter fields (due_refresh, baseline)."""
    fm = {k: None for k in cilib.MACHINE_KEYS}
    fm.update(extra)
    fm["content_id"] = content_id
    fm["platform"] = plat
    path = Path(vault) / cilib.RAW_ROOTS[plat] / f"{content_id}.md"
    cilib.write_note(path, fm, "# t\n\n## Profile\nx\n")
    return path


# --------------------------------------------------------------------------
# derive_metrics.py
# --------------------------------------------------------------------------

def test_derive_null_propagation():
    out = derive_metrics.derive({"format": "image"})
    assert out["interactions"] is None
    assert out["format_class"] == "static"
    for k in ["engagement_rate", "engagement_rate_reach", "like_rate", "comment_rate",
              "save_rate", "share_rate", "hook_rate", "retention_rate", "conversion_rate",
              "profile_visit_rate", "link_click_rate", "story_exit_rate", "reply_rate",
              "views_per_follower", "interactions_per_follower", "views_share_24h",
              "engagement_index", "views_index"]:
        assert out[k] is None, k


def test_derive_zero_denominator():
    out = derive_metrics.derive({"format": "reel", "views": 0, "reach": 0,
                                  "likes": 10, "comments": 2, "saves": 1, "shares": 0})
    assert out["interactions"] == 13
    assert out["engagement_rate"] is None
    assert out["engagement_rate_reach"] is None
    assert out["like_rate"] is None
    assert out["comment_rate"] is None


def test_derive_reel_conversion_null():
    reel = derive_metrics.derive({"format": "reel", "views": 1000, "follows": 500})
    assert reel["conversion_rate"] is None
    image = derive_metrics.derive({"format": "image", "views": 1000, "follows": 500})
    assert image["conversion_rate"] == 0.5


def test_derive_hook_rate_from_skip_vs_yt_retention():
    assert derive_metrics.derive({"format": "reel", "skip_rate": 0.3})["hook_rate"] == 0.7
    assert derive_metrics.derive({"format": "video", "yt_retention_30s": 0.62})["hook_rate"] == 0.62
    assert derive_metrics.derive({"format": "reel"})["hook_rate"] is None
    # skip_rate takes priority when both are present
    both = derive_metrics.derive({"format": "reel", "skip_rate": 0.3, "yt_retention_30s": 0.9})
    assert both["hook_rate"] == 0.7


def test_derive_retention_cap_at_one():
    capped = derive_metrics.derive({"format": "reel", "avg_watch_time_sec": 50, "duration_sec": 10})
    assert capped["retention_rate"] == 1.0
    uncapped = derive_metrics.derive({"format": "reel", "avg_watch_time_sec": 5, "duration_sec": 10})
    assert uncapped["retention_rate"] == 0.5
    yt = derive_metrics.derive({"format": "video", "yt_avg_view_pct": 0.73})
    assert yt["retention_rate"] == 0.73


def test_derive_engagement_index_against_baseline():
    rec = {"format": "reel", "views": 1000, "likes": 80, "comments": 20,
           "baseline": {"baseline_version": "2026-02-01",
                        "median_engagement_rate_short_video": 0.05}}
    out = derive_metrics.derive(rec)
    assert out["engagement_rate"] == 0.1
    assert out["engagement_index"] == 2.0
    assert out["baseline_version"] == "2026-02-01"


# --------------------------------------------------------------------------
# write_raw_post.py
# --------------------------------------------------------------------------

def test_write_raw_post_full_note(vault, monkeypatch):
    monkeypatch.setenv("CI_NOW", "2026-01-02T00:00:00+00:00")
    caption = "Big news today! Check the plan #fitness #motivation with @friend1 and @friend2 now."
    transcript = " ".join(f"tw{i}" for i in range(1, 21))  # 20 words
    comments = [
        {"text": f"remark{i:02d}", "likes": i, "owner": (i == 25), "username": f"user_secret_{i:02d}"}
        for i in range(1, 26)
    ]
    payload = {
        "content_id": "ig-fullnote1", "platform": "instagram", "format": "reel",
        "published": "2026-01-01T00:00:00+00:00",
        "views": 10000, "reach": 8000, "likes": 500, "comments": 25, "saves": 20, "shares": 10,
        "pillar": "Mindset", "hook_type": "story_open", "tone": "playful",
        "transcript_source": "deepgram", "transcript_confidence": 0.9,
        "text": {"caption": caption, "transcript": transcript, "comments": comments,
                 "attribution_reasoning": "Because she opens with a personal story."},
    }
    _, fm, body = do_build(vault, payload)

    assert fm["hashtags"] == ["fitness", "motivation"]
    assert fm["hashtag_count"] == 2
    assert fm["mentions_count"] == 2
    assert fm["caption_words"] == 13
    assert fm["transcript_words"] == 20
    assert fm["hook_line"] == " ".join(f"tw{i}" for i in range(1, 16))
    assert fm["hook_line_source"] == "transcript"
    assert fm["hook_words"] == 15

    comment_lines = [l for l in body.splitlines() if l.startswith("- (")]
    assert len(comment_lines) == 20
    joined = "\n".join(comment_lines)
    for i in range(1, 6):  # lowest-liked 5 dropped
        assert f"remark{i:02d}" not in joined
    for i in range(6, 26):  # top 20 kept
        assert f"remark{i:02d}" in joined
    for i in range(1, 26):  # usernames never rendered anywhere
        assert f"user_secret_{i:02d}" not in body
    owner_line = next(l for l in comment_lines if "remark25" in l)
    assert "(owner)" in owner_line


@pytest.mark.parametrize("hours,expected", [(10, "none"), (30, "24h"), (240, "7d"), (960, "30d")])
def test_metrics_age_bucketing(vault, monkeypatch, hours, expected):
    now = "2026-03-01T00:00:00+00:00"
    monkeypatch.setenv("CI_NOW", now)
    published = cilib.parse_dt(now) - __import__("datetime").timedelta(hours=hours)
    payload = {
        "content_id": f"ig-age-{hours}", "platform": "instagram", "format": "reel",
        "published": published.isoformat(),
        "views": 1000, "likes": 10, "comments": 2,
        "text": {},
    }
    _, fm, _ = do_build(vault, payload)
    assert fm["metrics_age"] == expected


def test_snapshot_columns_written_once(vault, monkeypatch):
    monkeypatch.setenv("CI_NOW", "2026-03-02T06:00:00+00:00")  # published + 30h -> "24h" bucket
    published = "2026-03-01T00:00:00+00:00"

    _, fm1, _ = do_build(vault, {
        "content_id": "ig-snap1", "platform": "instagram", "format": "reel", "published": published,
        "views": 1000, "likes": 50, "comments": 10, "saves": 5, "shares": 2, "text": {},
    })
    assert fm1["metrics_age"] == "24h"
    assert fm1["views_24h"] == 1000

    _, fm2, _ = do_build(vault, {
        "content_id": "ig-snap1", "platform": "instagram", "format": "reel", "published": published,
        "views": 5000, "likes": 200, "comments": 40, "saves": 15, "shares": 8, "text": {},
    })
    assert fm2["metrics_age"] == "24h"
    assert fm2["views"] == 5000        # current metric updates
    assert fm2["views_24h"] == 1000    # snapshot column written only once


def test_reingest_preserves_ingested_at_and_frozen_inferred(vault, monkeypatch):
    monkeypatch.setenv("CI_NOW", "2026-04-01T00:00:00+00:00")
    _, fm1, _ = do_build(vault, {
        "content_id": "ig-reingest1", "platform": "instagram", "format": "reel",
        "published": "2026-03-25T00:00:00+00:00",
        "views": 1000, "likes": 10, "comments": 2,
        "pillar": "Mindset", "hook_type": "story_open", "tone": "playful",
        "text": {},
    })
    ingested_at_1 = fm1["ingested_at"]
    assert fm1["inferred_pillar"] == "Mindset"
    assert fm1["pillar"] == "Mindset"

    monkeypatch.setenv("CI_NOW", "2026-04-10T00:00:00+00:00")
    _, fm2, _ = do_build(vault, {
        "content_id": "ig-reingest1", "platform": "instagram", "format": "reel",
        "published": "2026-03-25T00:00:00+00:00",
        "views": 2000, "likes": 20, "comments": 4,
        "pillar": "Discipline", "hook_type": "contrarian", "tone": "direct",
        "text": {},
    })
    assert fm2["ingested_at"] == ingested_at_1
    assert fm2["inferred_pillar"] == "Mindset"       # frozen at first inference
    assert fm2["inferred_hook_type"] == "story_open"
    assert fm2["inferred_tone"] == "playful"
    assert fm2["pillar"] == "Discipline"             # current guess updates (not confirmed)
    assert fm2["attribution"] == "inferred"


def test_reingest_preserves_confirmed_attribution(vault, monkeypatch):
    monkeypatch.setenv("CI_NOW", "2026-04-01T00:00:00+00:00")
    path, fm1, _ = do_build(vault, {
        "content_id": "ig-confirmed1", "platform": "instagram", "format": "reel",
        "published": "2026-03-25T00:00:00+00:00",
        "views": 1000, "likes": 10, "comments": 2,
        "pillar": "Mindset", "hook_type": "story_open", "tone": "playful",
        "text": {},
    })
    # simulate a human confirming attribution (as /ci-analyze would do)
    fm_conf, body_conf = cilib.read_note(path)
    fm_conf["attribution"] = "confirmed"
    fm_conf["attribution_confirmed_at"] = "2026-04-05T00:00:00+00:00"
    fm_conf["pillar"] = "ConfirmedPillar"
    fm_conf["hook_type"] = "confirmed_hook"
    fm_conf["tone"] = "authoritative"
    cilib.write_note(path, fm_conf, body_conf)

    monkeypatch.setenv("CI_NOW", "2026-04-10T00:00:00+00:00")
    _, fm2, _ = do_build(vault, {
        "content_id": "ig-confirmed1", "platform": "instagram", "format": "reel",
        "published": "2026-03-25T00:00:00+00:00",
        "views": 5000, "likes": 100, "comments": 20,
        "pillar": "NewGuess", "hook_type": "listicle", "tone": "playful",
        "text": {},
    })
    assert fm2["attribution"] == "confirmed"
    assert fm2["attribution_confirmed_at"] == "2026-04-05T00:00:00+00:00"
    assert fm2["pillar"] == "ConfirmedPillar"
    assert fm2["hook_type"] == "confirmed_hook"
    assert fm2["tone"] == "authoritative"
    assert fm2["inferred_pillar"] == "Mindset"


def test_static_post_transcript_not_applicable(vault):
    _, fm, body = do_build(vault, {
        "content_id": "ig-static1", "platform": "instagram", "format": "image",
        "published": "2026-01-01T00:00:00+00:00",
        "views": 1000, "likes": 10, "comments": 1,
        "text": {"caption": "A nice photo #life", "transcript": None},
    })
    assert fm["transcript_status"] == "not_applicable"
    assert fm["transcript_source"] == "not_applicable"
    assert "(static post — caption is the content)" in body


def test_body_has_all_sections_minus_attribution_variant(vault):
    _, _, body_inferred = do_build(vault, {
        "content_id": "ig-sections1", "platform": "instagram", "format": "reel",
        "published": "2026-01-01T00:00:00+00:00",
        "views": 1000, "likes": 10, "comments": 1,
        "pillar": "Mindset", "hook_type": "story_open", "tone": "playful",
        "text": {"caption": "hi", "transcript": "hello world today", "attribution_reasoning": "reason"},
    })
    headings = [h for h, _ in cilib.sections(body_inferred) if h]
    assert len(headings) == len(set(headings))  # every section appears exactly once
    assert set(headings) == set(cilib.BODY_SECTIONS) - {"## Attribution"}

    _, _, body_confirmed = do_build(vault, {
        "content_id": "ig-sections2", "platform": "instagram", "format": "reel",
        "published": "2026-01-01T00:00:00+00:00",
        "views": 1000, "likes": 10, "comments": 1,
        "pillar": "Mindset", "hook_type": "story_open", "tone": "playful",
        "attribution": "confirmed", "attribution_confirmed_at": "2026-01-02T00:00:00+00:00",
        "text": {"caption": "hi", "transcript": "hello world today"},
    })
    headings2 = [h for h, _ in cilib.sections(body_confirmed) if h]
    assert len(headings2) == len(set(headings2))
    assert set(headings2) == set(cilib.BODY_SECTIONS) - {"## Attribution (inferred)"}


# --------------------------------------------------------------------------
# refresh_raw.py
# --------------------------------------------------------------------------

def test_refresh_7d_leaves_body_unchanged_and_30d_changes_it(vault, monkeypatch):
    monkeypatch.setenv("CI_NOW", "2026-05-01T00:00:00+00:00")
    published = "2026-04-25T00:00:00+00:00"
    path, fm0, body0 = do_build(vault, {
        "content_id": "ig-refresh1", "platform": "instagram", "format": "reel", "published": published,
        "views": 1000, "reach": 900, "likes": 50, "comments": 10, "saves": 5, "shares": 2,
        "text": {},
    })
    body_sha_0 = cilib.body_sha256(body0)
    assert fm0["metrics_final"] is False

    result7 = refresh_raw.refresh(
        vault, "ig-refresh1",
        {"views": 3000, "reach": 2500, "likes": 150, "comments": 30, "saves": 15, "shares": 8},
        fetched_at="2026-05-05T00:00:00+00:00",  # published + 10d -> "7d" bucket
    )
    assert result7["metrics_age"] == "7d"
    assert result7["metrics_final"] is False
    fm7, body7 = cilib.read_note(path)
    assert fm7["views"] == 3000
    assert cilib.body_sha256(body7) == body_sha_0  # frontmatter-only update, no revision

    result30 = refresh_raw.refresh(
        vault, "ig-refresh1",
        {"views": 9000, "reach": 8000, "likes": 500, "comments": 90, "saves": 40, "shares": 20},
        fetched_at="2026-06-04T00:00:00+00:00",  # published + 40d -> "30d" final
    )
    assert result30["metrics_age"] == "30d"
    assert result30["metrics_final"] is True
    fm30, body30 = cilib.read_note(path)
    assert fm30["metrics_final"] is True
    assert cilib.body_sha256(body30) != body_sha_0  # ## Metrics rewritten -> body revision
    assert "9,000" in body30


# --------------------------------------------------------------------------
# due_refresh.py
# --------------------------------------------------------------------------

def test_due_refresh_windows_and_stale(vault):
    now_iso = "2026-06-01T00:00:00+00:00"
    write_raw_fm(vault, "instagram", "ig-final", {
        "metrics_final": True, "format": "reel",
        "next_refresh_at": "2026-05-20T00:00:00+00:00", "metrics_age": "7d"})
    write_raw_fm(vault, "instagram", "ig-story", {
        "metrics_final": False, "format": "story",
        "next_refresh_at": "2026-05-20T00:00:00+00:00", "metrics_age": "24h"})
    write_raw_fm(vault, "instagram", "ig-none", {
        "metrics_final": False, "format": "reel",
        "next_refresh_at": None, "metrics_age": "none"})
    write_raw_fm(vault, "instagram", "ig-future", {
        "metrics_final": False, "format": "reel",
        "next_refresh_at": "2026-06-10T00:00:00+00:00", "metrics_age": "24h"})
    write_raw_fm(vault, "instagram", "ig-due-recent", {  # overdue 1 day
        "metrics_final": False, "format": "reel",
        "next_refresh_at": "2026-05-31T00:00:00+00:00", "metrics_age": "none"})
    write_raw_fm(vault, "instagram", "ig-due-stale", {  # overdue ~17 days
        "metrics_final": False, "format": "reel",
        "next_refresh_at": "2026-05-15T00:00:00+00:00", "metrics_age": "24h"})

    rows = due_refresh.due(vault, now=now_iso)
    ids = [r["content_id"] for r in rows]
    assert "ig-final" not in ids
    assert "ig-story" not in ids
    assert "ig-none" not in ids
    assert "ig-future" not in ids
    assert ids == ["ig-due-stale", "ig-due-recent"]  # oldest due first

    recent = next(r for r in rows if r["content_id"] == "ig-due-recent")
    stale = next(r for r in rows if r["content_id"] == "ig-due-stale")
    assert recent["stale"] is False
    assert stale["stale"] is True
    assert recent["slot"] == "24h"  # metrics_age none -> next slot 24h
    assert stale["slot"] == "7d"    # metrics_age 24h -> next slot 7d
    assert recent["overdue_days"] == pytest.approx(1.0, abs=0.05)

    limited = due_refresh.due(vault, now=now_iso, limit=1)
    assert len(limited) == 1
    assert limited[0]["content_id"] == "ig-due-stale"


# --------------------------------------------------------------------------
# rollup.py
# --------------------------------------------------------------------------

def test_rollup_writes_both_files_correct_row_count(vault, monkeypatch):
    monkeypatch.setenv("CI_NOW", "2026-07-01T00:00:00+00:00")
    for i in range(5):
        do_build(vault, {
            "content_id": f"ig-roll{i}", "platform": "instagram", "format": "reel",
            "published": f"2026-06-{i + 1:02d}T00:00:00+00:00",
            "views": 1000 * (i + 1), "likes": 50, "comments": 5, "saves": 2, "shares": 1,
            "text": {},
        })
    result = rollup.build(vault)
    assert result["rows"] == 5
    md_path = Path(result["rollup_md"])
    json_path = Path(result["rollup_json"])
    assert md_path.exists() and json_path.exists()
    data = json.loads(json_path.read_text())
    assert len(data) == 5
    assert {r["content_id"] for r in data} == {f"ig-roll{i}" for i in range(5)}
    md_text = md_path.read_text()
    assert "row_count: 5" in md_text
    for i in range(5):
        assert f"ig-roll{i}" in md_text


# --------------------------------------------------------------------------
# baseline.py
# --------------------------------------------------------------------------

def write_baseline_row(vault, cid, format_class, engagement_rate, metrics_age="7d"):
    write_raw_fm(vault, "instagram", cid, {
        "format_class": format_class,
        "format": {"static": "image", "short_video": "reel"}.get(format_class, format_class),
        "engagement_rate": engagement_rate,
        "metrics_age": metrics_age,
        "owner": "client",
    })


def test_baseline_medians_per_format_class(vault):
    for i, er in enumerate([0.1, 0.2, 0.3]):
        write_baseline_row(vault, f"ig-static{i}", "static", er, metrics_age="7d")
    for i, er in enumerate([0.05, 0.15, 0.25]):
        write_baseline_row(vault, f"ig-short{i}", "short_video", er, metrics_age="30d")

    base, _md = baseline.compute(vault, window="all", min_n=5)
    assert base["used_mature_only"] is True
    assert base["n_static"] == 3
    assert base["n_short_video"] == 3
    assert base["median_engagement_rate_static"] == 0.2
    assert base["median_engagement_rate_short_video"] == 0.15


def test_baseline_mature_only_fallback(vault):
    for i, er in enumerate([0.1, 0.2, 0.3]):
        write_baseline_row(vault, f"ig-imm{i}", "static", er, metrics_age="none")

    base, _md = baseline.compute(vault, window="all", min_n=5)
    assert base["used_mature_only"] is False  # only 0 mature rows, fewer than min_n=5
    assert base["posts_used"] == 3
    assert base["median_engagement_rate_static"] == 0.2


# --------------------------------------------------------------------------
# ci_config.py --validate  (subprocess: exercises exit codes)
# --------------------------------------------------------------------------

def test_ci_config_validate_errors(vault):
    bad_cfg = vault / "content-intel.config.yaml"
    bad_cfg.write_text(
        "client_slug: Bad_Slug\n"
        "client_name: Test Client\n"
        "vault_path: /nonexistent/path/for/sure\n"
        "timezone: UTC\n"
        "wiki_pipeline_root: /nonexistent/wiki/root\n"
        "qmd_collection: test\n"
        "platforms: {}\n"
        "ingest: {}\n",
        # budget, analyze, calendar, dry_run intentionally missing
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "ci_config.py"), "--config", str(bad_cfg), "--validate"],
        capture_output=True, text=True,
    )
    assert result.returncode == 1
    out = json.loads(result.stdout)
    assert out["ok"] is False
    joined = " ".join(out["errors"])
    assert "missing key: budget" in joined
    assert "missing key: analyze" in joined
    assert "missing key: calendar" in joined
    assert "missing key: dry_run" in joined
    assert "client_slug must match" in joined
    assert "vault_path does not exist" in joined
    assert "wiki_pipeline_root has no scripts/wikilib.py" in joined


def test_ci_config_validate_ok(vault):
    wpr = vault / "fake-wiki-pipeline"
    (wpr / "scripts").mkdir(parents=True)
    (wpr / "scripts" / "wikilib.py").write_text("# stub\n", encoding="utf-8")
    good_cfg = vault / "content-intel.config.yaml"
    good_cfg.write_text(
        "client_slug: acme-co\n"
        "client_name: Acme\n"
        f"vault_path: \"{vault}\"\n"
        "timezone: UTC\n"
        f"wiki_pipeline_root: \"{wpr}\"\n"
        "qmd_collection: acme-co\n"
        "platforms: {instagram: {handle: acme}}\n"
        "ingest: {backfill_posts: 100}\n"
        "analyze: {}\n"
        "calendar: {}\n"
        "budget: {composio_monthly_cap: 20000}\n"
        "dry_run: false\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "ci_config.py"), "--config", str(good_cfg), "--validate"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    out = json.loads(result.stdout)
    assert out["ok"] is True
    assert out["errors"] == []


# --------------------------------------------------------------------------
# find_wiki_pipeline.py (subprocess: exercises env-var search order)
# --------------------------------------------------------------------------

def test_find_wiki_pipeline_env(tmp_path):
    isolated_home = tmp_path / "home"
    isolated_home.mkdir()
    env = dict(os.environ)
    env["HOME"] = str(isolated_home)
    env["WIKI_PIPELINE_ROOT"] = WIKI_PIPELINE_ROOT
    result = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "find_wiki_pipeline.py")],
        capture_output=True, text=True, env=env,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == str(Path(WIKI_PIPELINE_ROOT).resolve())


def test_find_wiki_pipeline_not_found_without_env(tmp_path):
    isolated_home = tmp_path / "home2"
    isolated_home.mkdir()
    env = dict(os.environ)
    env["HOME"] = str(isolated_home)
    env.pop("WIKI_PIPELINE_ROOT", None)
    result = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "find_wiki_pipeline.py")],
        capture_output=True, text=True, env=env,
    )
    assert result.returncode == 1
    assert "not found" in result.stderr
