#!/usr/bin/env python3
"""Tests for scripts/report_stats.py against a hand-built scratch vault.

CI_NOW is pinned so period/trailing-30d windows are deterministic:
  now = 2026-09-05T12:00:00+00:00
  --window-days 14  -> period   = [2026-08-22T12:00, 2026-09-05T12:00)
  trailing 30d      -> window   = [2026-08-06T12:00, 2026-09-05T12:00)

13 raw posts are written directly with cilib.write_note (frontmatter only —
report_stats never reads the body). One post (ig-7) sits well outside both
windows and exists only to exercise the vault-wide sections (staleness,
data_quality, attribution_pending). Two instagram account snapshots and one
youtube snapshot exercise follower_delta (present vs. single-snapshot null).
"""
import os
import sys
import types
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import cilib  # noqa: E402
import report_stats  # noqa: E402

VAULT = Path(__file__).resolve().parents[1] / "tests" / "scratch-vault" / "report_stats"
NOW_ISO = "2026-09-05T12:00:00+00:00"

# content_id -> frontmatter fields (only what report_stats reads)
POSTS = {
    "ig-1": dict(platform="instagram", format="reel", format_class="short_video",
                 published="2026-09-01T10:00:00+00:00", published_dow="tue", published_hour_local=9,
                 owner="client", attribution="inferred", pillar="Mindset", hook_type="question",
                 tone="playful", transcript_status="ok", hook_line_source="transcript",
                 engagement_rate=0.10, comment_rate=0.020, save_rate=0.03, share_rate=0.01,
                 conversion_rate=None, engagement_index=1.2, hook_rate=0.8, retention_rate=0.5,
                 views_7d=1000, interactions_7d=90, comment_themes=["pricing", "howto"],
                 ingested_at="2026-09-01T11:00:00+00:00"),
    "ig-2": dict(platform="instagram", format="reel", format_class="short_video",
                 published="2026-08-28T10:00:00+00:00", published_dow="fri", published_hour_local=9,
                 owner="client", attribution="inferred", pillar="Mindset", hook_type="question",
                 tone="direct", transcript_status="low_confidence", hook_line_source="transcript",
                 engagement_rate=0.05, comment_rate=0.011, save_rate=0.02, share_rate=0.005,
                 conversion_rate=None, engagement_index=0.6, hook_rate=0.4, retention_rate=0.3,
                 views_7d=None, interactions_7d=None, comment_themes=["pricing"],
                 ingested_at="2026-08-28T11:00:00+00:00"),
    "ig-3": dict(platform="instagram", format="reel", format_class="short_video",
                 published="2026-08-10T00:00:00+00:00", published_dow="mon", published_hour_local=18,
                 owner="client", attribution="inferred", pillar="Growth", hook_type="contrarian",
                 tone="provocative", transcript_status="ok", hook_line_source="transcript",
                 engagement_rate=0.12, comment_rate=0.026, save_rate=0.04, share_rate=0.02,
                 conversion_rate=None, engagement_index=1.5, hook_rate=0.85, retention_rate=0.6,
                 views_7d=2000, interactions_7d=300, comment_themes=["motivation"],
                 ingested_at="2026-08-11T00:00:00+00:00"),
    "ig-4": dict(platform="instagram", format="carousel", format_class="static",
                 published="2026-09-02T09:00:00+00:00", published_dow="wed", published_hour_local=12,
                 owner="client", attribution="inferred", pillar="Growth", hook_type="listicle",
                 tone="educational", transcript_status="not_applicable", hook_line_source="caption",
                 engagement_rate=0.08, comment_rate=0.031, save_rate=0.05, share_rate=0.01,
                 conversion_rate=None, engagement_index=1.0, hook_rate=None, retention_rate=None,
                 views_7d=None, interactions_7d=None, comment_themes=["howto"],
                 ingested_at="2026-09-02T10:00:00+00:00"),
    "ig-5": dict(platform="instagram", format="carousel", format_class="static",
                 published="2026-08-25T09:00:00+00:00", published_dow="tue", published_hour_local=15,
                 owner="client", attribution="inferred", pillar="Voice", hook_type="listicle",
                 tone="authoritative", transcript_status="not_applicable", hook_line_source="caption",
                 engagement_rate=0.09, comment_rate=0.022, save_rate=0.06, share_rate=0.008,
                 conversion_rate=None, engagement_index=1.1, hook_rate=None, retention_rate=None,
                 views_7d=None, interactions_7d=None, comment_themes=["howto", "pricing"],
                 ingested_at="2026-08-25T10:00:00+00:00"),
    "ig-6": dict(platform="instagram", format="image", format_class="static",
                 published="2026-08-30T09:00:00+00:00", published_dow="sun", published_hour_local=15,
                 owner="client", attribution="inferred", pillar="Voice", hook_type="social_proof",
                 tone="authoritative", transcript_status="not_applicable", hook_line_source="caption",
                 engagement_rate=0.07, comment_rate=0.016, save_rate=0.04, share_rate=0.005,
                 conversion_rate=None, engagement_index=0.9, hook_rate=None, retention_rate=None,
                 views_7d=None, interactions_7d=None, comment_themes=["testimonial"],
                 ingested_at="2026-08-30T10:00:00+00:00"),
    "ig-7": dict(platform="instagram", format="image", format_class="static",
                 published="2026-07-01T09:00:00+00:00", published_dow="wed", published_hour_local=11,
                 owner="client", attribution="confirmed", pillar="Voice", hook_type="other",
                 tone="conversational", transcript_status="missing", hook_line_source="caption",
                 engagement_rate=0.05, comment_rate=0.010, save_rate=0.02, share_rate=0.004,
                 conversion_rate=None, engagement_index=0.5, hook_rate=None, retention_rate=None,
                 views_7d=None, interactions_7d=None, comment_themes=[],
                 ingested_at="2026-07-02T09:00:00+00:00"),
    "ig-8": dict(platform="instagram", format="story", format_class="ephemeral",
                 published="2026-09-04T20:05:00+00:00", published_dow="fri", published_hour_local=20,
                 owner="client", attribution="inferred", pillar=None, hook_type=None,
                 tone=None, transcript_status="not_applicable", hook_line_source="caption",
                 engagement_rate=0.20, comment_rate=None, save_rate=None, share_rate=None,
                 conversion_rate=None, engagement_index=None, hook_rate=None, retention_rate=None,
                 views_7d=None, interactions_7d=None, comment_themes=[],
                 ingested_at="2026-09-04T20:05:00+00:00"),
    "ig-9": dict(platform="instagram", format="reel", format_class="short_video",
                 published="2026-08-23T09:10:00+00:00", published_dow="sun", published_hour_local=9,
                 owner="client", attribution="inferred", pillar="Mindset", hook_type="pain_point",
                 tone="storytelling", transcript_status="ok", hook_line_source="transcript",
                 engagement_rate=0.13, comment_rate=0.041, save_rate=0.05, share_rate=0.02,
                 conversion_rate=None, engagement_index=1.6, hook_rate=0.9, retention_rate=0.65,
                 views_7d=None, interactions_7d=None, comment_themes=["motivation", "pricing"],
                 ingested_at="2026-08-23T10:00:00+00:00"),
    "ig-10": dict(platform="instagram", format="reel", format_class="short_video",
                  published="2026-08-24T09:00:00+00:00", published_dow="mon", published_hour_local=9,
                  owner="client", attribution="inferred", pillar="Mindset", hook_type="pain_point",
                  tone="storytelling", transcript_status="low_confidence", hook_line_source="caption",
                  engagement_rate=0.03, comment_rate=0.006, save_rate=0.01, share_rate=0.002,
                  conversion_rate=None, engagement_index=0.4, hook_rate=0.2, retention_rate=0.15,
                  views_7d=800, interactions_7d=40, comment_themes=["pricing"],
                  ingested_at="2026-08-24T10:00:00+00:00"),
    "ig-11": dict(platform="instagram", format="reel", format_class="short_video",
                  published="2026-08-26T09:00:00+00:00", published_dow="wed", published_hour_local=10,
                  owner="client", attribution="inferred", pillar="Growth", hook_type="how_to",
                  tone="direct", transcript_status="ok", hook_line_source="transcript",
                  engagement_rate=0.09, comment_rate=0.017, save_rate=0.02, share_rate=0.01,
                  conversion_rate=None, engagement_index=1.05, hook_rate=0.75, retention_rate=0.55,
                  views_7d=None, interactions_7d=None, comment_themes=["howto"],
                  ingested_at="2026-08-26T10:00:00+00:00"),
    "yt-1": dict(platform="youtube", format="video", format_class="long_video",
                 published="2026-09-03T20:00:00+00:00", published_dow="thu", published_hour_local=19,
                 owner="client", attribution="inferred", pillar="Mindset", hook_type="how_to",
                 tone="educational", transcript_status="ok", hook_line_source="transcript",
                 engagement_rate=0.06, comment_rate=0.012, save_rate=0.02, share_rate=0.005,
                 conversion_rate=None, engagement_index=1.3, hook_rate=0.7, retention_rate=0.55,
                 views_7d=5000, interactions_7d=250, comment_themes=["motivation"],
                 ingested_at="2026-09-03T21:00:00+00:00"),
    "yt-2": dict(platform="youtube", format="short", format_class="short_video",
                 published="2026-08-27T08:00:00+00:00", published_dow="wed", published_hour_local=8,
                 owner="client", attribution="inferred", pillar="Growth", hook_type="how_to",
                 tone="direct", transcript_status="ok", hook_line_source="transcript",
                 engagement_rate=0.11, comment_rate=0.024, save_rate=0.03, share_rate=0.015,
                 conversion_rate=None, engagement_index=1.4, hook_rate=0.6, retention_rate=0.45,
                 views_7d=None, interactions_7d=None, comment_themes=["howto"],
                 ingested_at="2026-08-27T09:00:00+00:00"),
}

ACCOUNTS = [
    ("2026-08-01-instagram.md", dict(platform="instagram", account_handle="apoorva", snapshot_date="2026-08-01", followers=10000)),
    ("2026-08-29-instagram.md", dict(platform="instagram", account_handle="apoorva", snapshot_date="2026-08-29", followers=10400)),
    ("2026-08-15-youtube.md", dict(platform="youtube", account_handle="apoorva", snapshot_date="2026-08-15", followers=5000)),
]


@pytest.fixture(scope="module")
def result():
    os.environ["CI_NOW"] = NOW_ISO
    if VAULT.exists():
        import shutil
        shutil.rmtree(VAULT)
    for cid, fm in POSTS.items():
        plat = fm["platform"]
        full = {"content_id": cid, **fm}
        path = VAULT / cilib.RAW_ROOTS[plat] / f"{cid}.md"
        cilib.write_note(path, full, f"# {cid}\n\n## Profile\ntest\n")
    for fname, fm in ACCOUNTS:
        path = VAULT / cilib.RAW_ROOTS["account"] / fname
        cilib.write_note(path, fm, "# snapshot\n\n## Summary\ntest\n")

    args = types.SimpleNamespace(vault=str(VAULT), week=None, month=None, window_days=14, min_n=3, out="-")
    r = report_stats.compute(VAULT, args)
    yield r
    del os.environ["CI_NOW"]


def test_period_bounds(result):
    p = result["period"]
    assert p["kind"] == "window_days"
    assert p["start"] == "2026-08-22T12:00:00+00:00"
    assert p["end"] == "2026-09-05T12:00:00+00:00"
    assert result["posts_in_period"] == 11
    assert result["posts_trailing_30d"] == 12


def test_format_class_vs_baseline(result):
    fcb = result["format_class_vs_baseline"]
    sv = fcb["short_video"]
    assert sv["n"] == 6
    assert sv["median_engagement_rate"] == pytest.approx(0.095)
    assert sv["baseline_median_engagement_rate"] is None  # no baseline.json in scratch vault
    assert sv["engagement_index"]["n"] == 6
    assert sv["engagement_index"]["median"] == pytest.approx(1.125)

    lv = fcb["long_video"]
    assert lv["n"] == 1
    assert lv["median_engagement_rate"] == pytest.approx(0.06)

    st = fcb["static"]
    assert st["n"] == 3
    assert st["median_engagement_rate"] == pytest.approx(0.08)
    assert st["engagement_index"]["median"] == pytest.approx(1.0)

    ep = fcb["ephemeral"]
    assert ep["n"] == 1
    assert ep["median_engagement_rate"] == pytest.approx(0.20)
    assert ep["engagement_index"]["median"] is None
    assert ep["engagement_index"]["n"] == 0


def test_format_table_period_and_trailing(result):
    period = result["format_table"]["period"]
    reel = period["reel"]
    assert reel["n"] == 5
    assert reel["low_confidence"] is False
    assert reel["engagement_rate"] == pytest.approx(0.09)
    assert reel["comment_rate"] == pytest.approx(0.017)
    assert reel["save_rate"] == pytest.approx(0.02)

    trailing = result["format_table"]["trailing_30d"]
    reel_t = trailing["reel"]
    assert reel_t["n"] == 6
    assert reel_t["low_confidence"] is False
    assert reel_t["engagement_rate"] == pytest.approx(0.095)
    assert reel_t["comment_rate"] == pytest.approx(0.0185)
    assert reel_t["save_rate"] == pytest.approx(0.025)

    # single-post formats are flagged low_confidence at the default min_n=3
    assert period["video"]["n"] == 1
    assert period["video"]["low_confidence"] is True


def test_hook_type_table_min_n_and_conversion_omission(result):
    ht = result["hook_type_table"]
    assert result["hook_type_conversion_included"] is False
    for cell in ht.values():
        assert "conversion_rate" not in cell

    how_to = ht["how_to"]
    assert how_to["n"] == 3
    assert how_to["save_rate"]["n"] == 3
    assert how_to["save_rate"]["low_confidence"] is False
    assert how_to["save_rate"]["median"] == pytest.approx(0.02)
    assert how_to["share_rate"]["median"] == pytest.approx(0.01)
    assert how_to["engagement_proxy"]["median"] == pytest.approx(0.09)

    question = ht["question"]
    assert question["n"] == 1  # ig-2 excluded: low_confidence transcript + transcript-sourced hook
    assert question["save_rate"]["low_confidence"] is True
    assert question["engagement_proxy"]["median"] == pytest.approx(0.09)

    pain_point = ht["pain_point"]
    assert pain_point["n"] == 2  # ig-10 kept: low_confidence transcript but caption-sourced hook
    assert pain_point["engagement_proxy"]["median"] == pytest.approx(0.09)

    assert "unassigned" not in ht  # ig-8 has no hook_type -> not grouped


def test_tone_table(result):
    tt = result["tone_table"]
    direct = tt["direct"]
    assert direct["n"] == 3
    assert direct["engagement_rate"]["median"] == pytest.approx(0.09)
    assert direct["engagement_rate"]["low_confidence"] is False
    assert direct["hook_rate"]["median"] == pytest.approx(0.6)
    assert direct["retention_rate"]["median"] == pytest.approx(0.45)

    authoritative = tt["authoritative"]
    assert authoritative["n"] == 2
    assert authoritative["hook_rate"]["n"] == 0
    assert authoritative["hook_rate"]["median"] is None
    assert authoritative["hook_rate"]["low_confidence"] is True

    assert None not in tt and "None" not in tt  # ig-8's null tone excluded


def test_pillar_mix(result):
    pm = result["pillar_mix"]
    assert pm["Mindset"]["n"] == 5
    assert pm["Mindset"]["share"] == pytest.approx(0.4545, abs=1e-4)
    assert pm["Mindset"]["median_engagement_index"] == pytest.approx(1.2)
    assert pm["Growth"]["n"] == 3
    assert pm["Growth"]["median_engagement_index"] == pytest.approx(1.05)
    assert pm["Voice"]["n"] == 2
    assert pm["Voice"]["median_engagement_index"] == pytest.approx(1.0)
    assert pm["unassigned"]["n"] == 1
    assert pm["unassigned"]["median_engagement_index"] is None


def test_persona_comment_theme_x_format(result):
    pt = result["persona_comment_theme_x_format"]
    assert pt["pricing"] == {"reel": 4, "carousel": 1}
    assert pt["howto"] == {"reel": 2, "carousel": 2, "short": 1}
    assert pt["testimonial"] == {"image": 1}
    assert pt["motivation"] == {"reel": 1, "video": 1}


def test_hour_and_dow_tables(result):
    hours = result["hour_table"]
    assert hours["9"]["n"] == 4
    assert hours["9"]["median_engagement_rate"] == pytest.approx(0.075)
    dows = result["dow_table"]
    assert dows["wed"]["n"] == 3
    assert dows["wed"]["median_engagement_rate"] == pytest.approx(0.09)
    assert dows["mon"]["n"] == 1
    assert dows["mon"]["median_engagement_rate"] == pytest.approx(0.03)


def test_top_bottom(result):
    tb = result["top_bottom"]
    assert [e["content_id"] for e in tb["top_engagement_index"]] == ["ig-9", "yt-2", "yt-1"]
    assert [e["content_id"] for e in tb["bottom_engagement_index"]] == ["ig-10", "ig-2", "ig-6"]
    assert [e["content_id"] for e in tb["top_comment_rate"]] == ["ig-9", "ig-4", "yt-2"]
    assert [e["content_id"] for e in tb["bottom_comment_rate"]] == ["ig-10", "ig-2", "yt-1"]
    for e in tb["top_engagement_index"]:
        assert e["rel"] and e["rel"].endswith(".md")


def test_follower_delta(result):
    fd = result["follower_delta"]
    ig = fd["instagram"]
    assert ig["latest_followers"] == 10400
    assert ig["prev_followers"] == 10000
    assert ig["delta"] == 400
    assert ig["delta_pct"] == pytest.approx(0.04)
    yt = fd["youtube"]
    assert yt["latest_followers"] == 5000
    assert yt["prev_followers"] is None
    assert yt["delta"] is None


def test_staleness_data_quality_attribution(result):
    assert result["staleness_days"] == pytest.approx(0.66, abs=0.01)
    dq = result["data_quality"]
    assert dq["total_posts"] == 13
    assert dq["transcript_low_confidence"] == 2
    assert dq["transcript_missing"] == 1
    assert result["attribution_pending"] == 12  # all but ig-7 (confirmed)


def test_out_dash_means_no_file_written(result):
    stats_dir = VAULT / "_analytics" / "stats"
    assert not stats_dir.exists()


def test_cli_writes_default_output():
    """A second, smaller run through main() proves the --out-omitted path
    writes <vault>/_analytics/stats/<period>.json."""
    import shutil
    import subprocess
    workspace = Path(__file__).resolve().parent / "scratch-workspace" / "report_stats_cli"
    if workspace.exists():
        shutil.rmtree(workspace)
    vault = workspace / "vault"
    fm = dict(content_id="ig-x", platform="instagram", format="reel", format_class="short_video",
              published="2026-09-01T00:00:00+00:00", owner="client", attribution="inferred",
              engagement_rate=0.1, comment_rate=0.02, save_rate=0.01, share_rate=0.005,
              conversion_rate=None, engagement_index=1.0, ingested_at="2026-09-01T01:00:00+00:00",
              pillar="Mindset", hook_type="question", tone="playful", hook_rate=0.5, retention_rate=0.5,
              transcript_status="ok", hook_line_source="transcript", published_dow="tue",
              published_hour_local=9, comment_themes=[])
    path = vault / cilib.RAW_ROOTS["instagram"] / "ig-x.md"
    cilib.write_note(path, fm, "# ig-x\n")
    env = dict(os.environ, CI_NOW=NOW_ISO)
    script = SCRIPTS / "report_stats.py"
    proc = subprocess.run([sys.executable, str(script), "--vault", str(vault), "--window-days", "7"],
                           capture_output=True, text=True, env=env)
    assert proc.returncode == 0, proc.stderr
    out_files = list((vault / "_analytics" / "stats").glob("*.json"))
    assert len(out_files) == 1
    assert "7d-2026-09-05" in out_files[0].name
