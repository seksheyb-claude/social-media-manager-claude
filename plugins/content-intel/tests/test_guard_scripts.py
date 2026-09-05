"""Tests for validate_raw.py, budget.py, staleness.py, dryrun_fixture.py.

Scratch vaults are created under tests/scratch-vault (never /tmp) and removed
after each test."""
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
FIXTURES = ROOT / "tests" / "fixtures" / "composio"
SCRATCH = ROOT / "tests" / "scratch-vault"

sys.path.insert(0, str(SCRIPTS))
import cilib  # noqa: E402
import validate_raw  # noqa: E402
import write_raw_post  # noqa: E402


@pytest.fixture()
def vault():
    d = SCRATCH / f"v-{uuid.uuid4().hex[:10]}"
    d.mkdir(parents=True)
    yield d
    shutil.rmtree(d, ignore_errors=True)


def run_script(name, args, cwd=None, env=None):
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / name), *args],
        capture_output=True, text=True, cwd=cwd, env=full_env,
    )
    return result


def make_reel_payload(content_id="ig-17900000000000001", **overrides):
    payload = {
        "content_id": content_id,
        "owner": "client",
        "account_handle": "the_client_handle",
        "account_id": "17841400000000000",
        "platform": "instagram",
        "format": "reel",
        "title": "3 things nobody tells you",
        "permalink": "https://www.instagram.com/reel/Cxxxreel001/",
        "published": "2026-08-28T14:03:11+00:00",
        "duration_sec": 32,
        "pillar": "Mindset",
        "hook_type": "contrarian",
        "hook_type_confidence": 0.8,
        "tone": "direct",
        "tone_confidence": 0.75,
        "cta_type": "save",
        "topics": ["mindset"],
        "transcript_source": "deepgram",
        "transcript_confidence": 0.9834,
        "views": 48213, "reach": 39877, "likes": 2140, "comments": 187,
        "saves": 612, "shares": 340, "skip_rate": 0.34, "avg_watch_time_sec": 14.23,
        "metrics_fetched_at": "2026-08-29T00:00:00+00:00",
        "text": {
            "caption": "3 things nobody tells you about starting over #mindset",
            "transcript": "The first thing is that motivation is not the problem, consistency is.",
            "comments": [
                {"text": "So glad this helped!", "likes": 41, "owner": True},
                {"text": "How long did this take?", "likes": 12, "owner": False},
            ],
            "attribution_reasoning": "Contrarian hook challenging the 'motivation' narrative; direct tone.",
        },
    }
    payload.update(overrides)
    return payload


def write_valid_post(vault, content_id="ig-17900000000000001", **overrides):
    payload = make_reel_payload(content_id, **overrides)
    path, fm, body = write_raw_post.build(payload, vault, tz=None, run_id="test-run-0001")
    cilib.write_note(path, fm, body)
    return path, fm, body


def make_account_fm(**overrides):
    fm = {k: None for k in cilib.ACCOUNT_KEYS}
    fm.update({
        "snapshot_id": "snap-2026-09-01-instagram",
        "platform": "instagram",
        "account_handle": "the_client_handle",
        "account_id": "17841400000000000",
        "snapshot_date": "2026-09-01",
        "period_days": 7,
        "followers": 62400,
        "net_follows": 214,
        "reach": 81200,
        "views": 119400,
        "accounts_engaged": 23100,
        "total_interactions": 31050,
        "ingested_at": "2026-09-01T06:00:00+00:00",
        "ingest_run_id": "ingest-test-0001",
    })
    fm.update(overrides)
    return fm


def write_account_note(vault, **overrides):
    fm = make_account_fm(**overrides)
    path = Path(vault) / cilib.RAW_ROOTS["account"] / f"{fm['snapshot_date']}-{fm['platform']}.md"
    body = "# Instagram account snapshot 2026-09-01\n\n## Summary\ntext\n"
    cilib.write_note(path, fm, body)
    return path, fm, body


# --------------------------------------------------------------- validate_raw

def test_validate_raw_clean_post_note(vault):
    write_valid_post(vault)
    result = validate_raw.run(vault)
    assert result["files_checked"] == 1
    assert result["violation_count"] == 0, result["violations"]


def test_validate_raw_cli_exit_codes(vault):
    write_valid_post(vault)
    r = run_script("validate_raw.py", ["--vault", str(vault)])
    assert r.returncode == 0, r.stdout + r.stderr
    out = json.loads(r.stdout)
    assert out["violation_count"] == 0


def test_validate_raw_no_files_exit3(vault):
    r = run_script("validate_raw.py", ["--vault", str(vault)])
    assert r.returncode == 3
    out = json.loads(r.stdout)
    assert out["files_checked"] == 0


def test_validate_raw_missing_machine_key(vault):
    path, fm, body = write_valid_post(vault)
    fm2, body2 = cilib.read_note(path)
    del fm2["views_per_follower"]
    cilib.write_note(path, fm2, body2)
    result = validate_raw.run(vault)
    codes = {v["code"] for v in result["violations"]}
    assert "missing_machine_key" in codes
    assert result["violation_count"] >= 1


def test_validate_raw_bad_enum(vault):
    path, fm, body = write_valid_post(vault)
    fm2, body2 = cilib.read_note(path)
    fm2["tone"] = "sassy"
    fm2["platform"] = "tiktok"
    cilib.write_note(path, fm2, body2)
    result = validate_raw.run(vault)
    codes = [v["code"] for v in result["violations"]]
    assert codes.count("bad_enum") >= 2


def test_validate_raw_hook_type_and_tone_null_ok(vault):
    write_valid_post(vault, pillar=None, hook_type=None, tone=None)
    result = validate_raw.run(vault)
    assert result["violation_count"] == 0, result["violations"]


def test_validate_raw_bad_ratio_range(vault):
    path, fm, body = write_valid_post(vault)
    fm2, body2 = cilib.read_note(path)
    fm2["engagement_rate"] = 1.4
    cilib.write_note(path, fm2, body2)
    result = validate_raw.run(vault)
    codes = {v["code"] for v in result["violations"]}
    assert "bad_ratio_range" in codes


def test_validate_raw_content_id_prefix_mismatch(vault):
    path, fm, body = write_valid_post(vault)
    fm2, body2 = cilib.read_note(path)
    fm2["platform"] = "youtube"
    cilib.write_note(path, fm2, body2)
    result = validate_raw.run(vault)
    codes = {v["code"] for v in result["violations"]}
    assert "bad_content_id_prefix" in codes
    assert "bad_source_path" in codes


def test_validate_raw_bad_source_path(vault):
    path, fm, body = write_valid_post(vault)
    fm2, body2 = cilib.read_note(path)
    fm2["source_path"] = "instagram:wrong-id"
    cilib.write_note(path, fm2, body2)
    result = validate_raw.run(vault)
    codes = {v["code"] for v in result["violations"]}
    assert "bad_source_path" in codes


def test_validate_raw_bad_file_name(vault):
    path, fm, body = write_valid_post(vault)
    fm2, body2 = cilib.read_note(path)
    fm2["file_name"] = "wrong-name.md"
    cilib.write_note(path, fm2, body2)
    result = validate_raw.run(vault)
    codes = {v["code"] for v in result["violations"]}
    assert "bad_file_name" in codes


def test_validate_raw_missing_heading(vault):
    path, fm, body = write_valid_post(vault)
    fm2, body2 = cilib.read_note(path)
    body3 = cilib.replace_section(body2, "## Comments", "")
    lines = [ln for ln in body3.splitlines() if ln.strip() != "## Comments"]
    body3 = "\n".join(lines) + "\n"
    cilib.write_note(path, fm2, body3)
    result = validate_raw.run(vault)
    codes = {v["code"] for v in result["violations"]}
    assert "missing_heading" in codes


def test_validate_raw_attribution_heading_both_present(vault):
    path, fm, body = write_valid_post(vault)
    fm2, body2 = cilib.read_note(path)
    body3 = body2 + "\n## Attribution\nconfirmed line\n"
    cilib.write_note(path, fm2, body3)
    result = validate_raw.run(vault)
    codes = {v["code"] for v in result["violations"]}
    assert "bad_attribution_heading" in codes


def test_validate_raw_attribution_heading_none_present(vault):
    path, fm, body = write_valid_post(vault)
    fm2, body2 = cilib.read_note(path)
    body3 = body2.replace("## Attribution (inferred)", "## Attribution Notes")
    cilib.write_note(path, fm2, body3)
    result = validate_raw.run(vault)
    codes = {v["code"] for v in result["violations"]}
    assert "bad_attribution_heading" in codes


def test_validate_raw_missing_h1(vault):
    path, fm, body = write_valid_post(vault)
    fm2, body2 = cilib.read_note(path)
    body3 = "\n".join(ln for ln in body2.splitlines() if not ln.startswith("# 3 things"))
    cilib.write_note(path, fm2, body3)
    result = validate_raw.run(vault)
    codes = {v["code"] for v in result["violations"]}
    assert "missing_h1" in codes


def test_validate_raw_account_note_clean(vault):
    write_account_note(vault)
    result = validate_raw.run(vault)
    assert result["files_checked"] == 1
    assert result["violation_count"] == 0, result["violations"]


def test_validate_raw_account_note_missing_key(vault):
    path, fm, body = write_account_note(vault)
    fm2, body2 = cilib.read_note(path)
    del fm2["followers"]
    cilib.write_note(path, fm2, body2)
    result = validate_raw.run(vault)
    codes = {v["code"] for v in result["violations"]}
    assert "missing_account_key" in codes


def test_validate_raw_out_writes_analytics_file(vault):
    write_valid_post(vault)
    r = run_script("validate_raw.py", ["--vault", str(vault), "--out"])
    assert r.returncode == 0
    out_file = vault / "_analytics" / "validate_raw.json"
    assert out_file.exists()
    data = json.loads(out_file.read_text())
    assert data["violation_count"] == 0


def test_validate_raw_explicit_file_arg(vault):
    path, fm, body = write_valid_post(vault)
    r = run_script("validate_raw.py", ["--vault", str(vault), "--file", str(path)])
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out["files_checked"] == 1


# ------------------------------------------------------------------- budget

def test_budget_no_log_default_cap(vault):
    r = run_script("budget.py", ["--vault", str(vault)], env={"CI_NOW": "2026-09-05T00:00:00Z"})
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out["month"] == "2026-09"
    assert out["cap"] == 20000
    assert out["mtd_calls"] == 0
    assert out["remaining"] == 20000
    assert out["ok"] is True


def test_budget_log_call_accumulates(vault):
    env = {"CI_NOW": "2026-09-05T00:00:00Z"}
    r1 = run_script("budget.py", ["--vault", str(vault), "--log-call", "ci-ingest", "50"], env=env)
    assert r1.returncode == 0
    r2 = run_script("budget.py", ["--vault", str(vault), "--log-call", "ci-ingest", "30"], env=env)
    assert r2.returncode == 0
    out2 = json.loads(r2.stdout)
    assert out2["mtd_calls"] == 80
    log_path = vault / "_analytics" / "composio-calls.jsonl"
    lines = [json.loads(x) for x in log_path.read_text().splitlines() if x.strip()]
    assert len(lines) == 2
    assert lines[0]["skill"] == "ci-ingest"
    assert lines[0]["calls"] == 50


def test_budget_ignores_other_months(vault):
    log_path = vault / "_analytics" / "composio-calls.jsonl"
    log_path.parent.mkdir(parents=True)
    with log_path.open("w") as f:
        f.write(json.dumps({"ts": "2026-08-15T00:00:00Z", "skill": "old", "calls": 999}) + "\n")
        f.write(json.dumps({"ts": "2026-09-01T00:00:00Z", "skill": "new", "calls": 40}) + "\n")
    r = run_script("budget.py", ["--vault", str(vault)], env={"CI_NOW": "2026-09-05T00:00:00Z"})
    out = json.loads(r.stdout)
    assert out["mtd_calls"] == 40


def test_budget_reserve_ok(vault):
    r = run_script("budget.py", ["--vault", str(vault), "--cap", "1000", "--reserve", "100"],
                    env={"CI_NOW": "2026-09-05T00:00:00Z"})
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out["ok"] is True


def test_budget_reserve_exceeds_90pct_exit1(vault):
    log_path = vault / "_analytics" / "composio-calls.jsonl"
    log_path.parent.mkdir(parents=True)
    log_path.write_text(json.dumps({"ts": "2026-09-01T00:00:00Z", "skill": "x", "calls": 850}) + "\n")
    r = run_script("budget.py", ["--vault", str(vault), "--cap", "1000", "--reserve", "100"],
                    env={"CI_NOW": "2026-09-05T00:00:00Z"})
    assert r.returncode == 1
    out = json.loads(r.stdout)
    assert out["ok"] is False
    assert out["mtd_calls"] == 850


def test_budget_config_cap_fallback(vault, tmp_workspace):
    ws, _ = tmp_workspace
    (ws / "content-intel.config.yaml").write_text(
        f"client_slug: test-client\nvault_path: {vault}\nbudget:\n  composio_monthly_cap: 5000\n"
    )
    r = run_script("budget.py", ["--vault", str(vault)], cwd=str(ws), env={"CI_NOW": "2026-09-05T00:00:00Z"})
    out = json.loads(r.stdout)
    assert out["cap"] == 5000


@pytest.fixture()
def tmp_workspace():
    d = ROOT / "tests" / "scratch-workspace" / f"w-{uuid.uuid4().hex[:10]}"
    d.mkdir(parents=True)
    yield d, None
    shutil.rmtree(d, ignore_errors=True)


# ----------------------------------------------------------------- staleness

def test_staleness_client_json_fresh(vault):
    state = vault / "_state"
    state.mkdir(parents=True)
    (state / "client.json").write_text(json.dumps({"last_ingest_at": "2026-09-04T00:00:00Z"}))
    r = run_script("staleness.py", ["--vault", str(vault)], env={"CI_NOW": "2026-09-05T00:00:00Z"})
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out["stale"] is False
    assert out["last_ingest_at"] == "2026-09-04T00:00:00Z"


def test_staleness_client_json_stale_exit2(vault):
    state = vault / "_state"
    state.mkdir(parents=True)
    (state / "client.json").write_text(json.dumps({"last_ingest_at": "2026-08-01T00:00:00Z"}))
    r = run_script("staleness.py", ["--vault", str(vault), "--max-days", "10"],
                    env={"CI_NOW": "2026-09-05T00:00:00Z"})
    assert r.returncode == 2
    out = json.loads(r.stdout)
    assert out["stale"] is True
    assert "STALE DATA" in out["banner"]


def test_staleness_fallback_to_raw_posts(vault):
    write_valid_post(vault)
    fm, body = cilib.read_note(vault / "_raw" / "instagram" / "ig-17900000000000001.md")
    fm["ingested_at"] = "2026-09-04T12:00:00Z"
    cilib.write_note(vault / "_raw" / "instagram" / "ig-17900000000000001.md", fm, body)
    r = run_script("staleness.py", ["--vault", str(vault)], env={"CI_NOW": "2026-09-05T00:00:00Z"})
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out["last_ingest_at"] == "2026-09-04T12:00:00+00:00"


def test_staleness_never_ingested_exit3(vault):
    r = run_script("staleness.py", ["--vault", str(vault)], env={"CI_NOW": "2026-09-05T00:00:00Z"})
    assert r.returncode == 3
    out = json.loads(r.stdout)
    assert out["last_ingest_at"] is None
    assert out["stale"] is True


def test_staleness_max_days_boundary_not_stale(vault):
    state = vault / "_state"
    state.mkdir(parents=True)
    (state / "client.json").write_text(json.dumps({"last_ingest_at": "2026-08-26T00:00:00Z"}))
    r = run_script("staleness.py", ["--vault", str(vault), "--max-days", "10"],
                    env={"CI_NOW": "2026-09-05T00:00:00Z"})
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out["days"] == 10.0
    assert out["stale"] is False


# ------------------------------------------------------------- dryrun_fixture

def test_dryrun_fixture_media_list():
    r = run_script("dryrun_fixture.py", ["--tool", "INSTAGRAM_GET_IG_USER_MEDIA", "--args", "{}"])
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert len(out["data"]) == 8


def test_dryrun_fixture_reel_insights():
    args = json.dumps({"media_id": "17900000000000001_reel"})
    r = run_script("dryrun_fixture.py", ["--tool", "INSTAGRAM_GET_IG_MEDIA_INSIGHTS", "--args", args])
    assert r.returncode == 0
    out = json.loads(r.stdout)
    names = {row["name"] for row in out["data"]}
    assert "ig_reels_avg_watch_time" in names
    assert "reels_skip_rate" in names


def test_dryrun_fixture_feed_insights():
    args = json.dumps({"media_id": "17900000000000004_feed"})
    r = run_script("dryrun_fixture.py", ["--tool", "INSTAGRAM_GET_IG_MEDIA_INSIGHTS", "--args", args])
    out = json.loads(r.stdout)
    names = {row["name"] for row in out["data"]}
    assert "profile_visits" in names
    assert "follows" in names
    assert "ig_reels_avg_watch_time" not in names


def test_dryrun_fixture_unsupported_insights_400():
    args = json.dumps({"media_id": "17900000000000003_unsupported"})
    r = run_script("dryrun_fixture.py", ["--tool", "INSTAGRAM_GET_IG_MEDIA_INSIGHTS", "--args", args])
    assert r.returncode == 0
    out = json.loads(r.stdout)
    assert out["status_code"] == 400
    assert "error" in out


def test_dryrun_fixture_deepgram_ok():
    args = json.dumps({"url": "https://scontent.cdninstagram.com/v/reel_001.mp4"})
    r = run_script("dryrun_fixture.py", ["--tool", "DEEPGRAM_TRANSCRIBE_AUDIO", "--args", args])
    out = json.loads(r.stdout)
    alt = out["results"]["channels"][0]["alternatives"][0]
    assert alt["confidence"] > 0.9
    assert "transcript" in alt


def test_dryrun_fixture_deepgram_badurl():
    args = json.dumps({"url": "https://expired.example.com/badurl.mp4"})
    r = run_script("dryrun_fixture.py", ["--tool", "DEEPGRAM_TRANSCRIBE_AUDIO", "--args", args])
    out = json.loads(r.stdout)
    assert out["err_code"] == "INVALID_URL"


def test_dryrun_fixture_caption_download_403():
    args = json.dumps({"caption_id": "caption_track_403"})
    r = run_script("dryrun_fixture.py", ["--tool", "YOUTUBE_DOWNLOAD_CAPTION", "--args", args])
    out = json.loads(r.stdout)
    assert out["error"]["code"] == 403


def test_dryrun_fixture_caption_vtt_text():
    args = json.dumps({"caption_id": "caption_track_001"})
    r = run_script("dryrun_fixture.py", ["--tool", "YOUTUBE_DOWNLOAD_CAPTION", "--args", args])
    assert r.returncode == 0
    assert r.stdout.startswith("WEBVTT")


def test_dryrun_fixture_no_match_exit4():
    r = run_script("dryrun_fixture.py", ["--tool", "NOT_A_REAL_TOOL", "--args", "{}"])
    assert r.returncode == 4


def test_dryrun_fixture_missing_manifest_dir_exit4(tmp_path):
    r = run_script("dryrun_fixture.py", ["--tool", "INSTAGRAM_GET_IG_USER_MEDIA", "--args", "{}",
                                          "--fixtures", str(tmp_path / "nope")])
    assert r.returncode == 4


def test_dryrun_fixture_playlist_items_four_videos():
    r = run_script("dryrun_fixture.py", ["--tool", "YOUTUBE_LIST_PLAYLIST_ITEMS", "--args", "{}"])
    out = json.loads(r.stdout)
    assert len(out["items"]) == 4


def test_dryrun_fixture_comments_twelve_with_owner():
    r = run_script("dryrun_fixture.py", ["--tool", "INSTAGRAM_GET_IG_MEDIA_COMMENTS", "--args", "{}"])
    out = json.loads(r.stdout)
    assert len(out["data"]) == 12
    assert any(c["username"] == "the_client_handle" for c in out["data"])
