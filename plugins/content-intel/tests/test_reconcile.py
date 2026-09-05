#!/usr/bin/env python3
"""Tests for scripts/reconcile.py against a hand-built scratch vault:
- ig-1 / atom post `mindset-post`: raw and atom agree -> no drift.
- ig-2 / atom post `routine-post`: raw and atom disagree -> drift findings
  (mismatch, missing key, extra key, missing exemplifies edge, confirmed-
  attribution invariants).
- ig-3: a raw post with no atom -> reported under raw_without_atom.
Also checks --fix-hot is idempotent.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
SCRATCH_ROOT = Path(__file__).resolve().parent / "scratch-vault"
sys.path.insert(0, str(SCRIPTS))
import cilib  # noqa: E402


def _wiki_pipeline_root():
    out = subprocess.run([sys.executable, str(SCRIPTS / "find_wiki_pipeline.py")],
                          capture_output=True, text=True)
    if out.returncode != 0 or not out.stdout.strip():
        pytest.skip("wiki-pipeline plugin not found on this machine: " + out.stderr)
    return out.stdout.strip()


WIKI_ROOT = None


def setup_module(module):
    global WIKI_ROOT
    WIKI_ROOT = _wiki_pipeline_root()


CATEGORIES = {
    "account": "accounts", "post": "posts", "story": "stories", "snapshot": "snapshots",
    "pillar": "pillars", "hook": "hooks", "tone": "tones", "persona": "personas",
    "audience-insight": "audience-insights", "insight": "insights",
    "recommendation": "recommendations", "brief": "briefs", "report": "reports",
    "baseline": "baselines", "voice-guide": "voice", "document": "documents",
}


def build_vault(vault):
    if vault.exists():
        shutil.rmtree(vault)
    vault.mkdir(parents=True)
    (vault / "_state").mkdir()
    (vault / "_state" / "contract.json").write_text(json.dumps({
        "governed_root": "acme",
        "categories": CATEGORIES,
        "raw_roots": ["_raw", "_raw_empty"],
        "identity_categories": ["account", "pillar", "hook", "tone", "persona"],
    }, indent=1), encoding="utf-8")

    (vault / "hot.md").write_text(
        "# hot.md\n\n## Flagged Contradictions\n\n## Heading Deviations\n\n"
        "## Source Revisions\n\n## Category Remediation\n\n## Open Questions\n",
        encoding="utf-8")

    # --- raw notes -----------------------------------------------------
    raw_dir = vault / "_raw" / "instagram"
    raw_dir.mkdir(parents=True)

    raw1 = {
        "source_path": "instagram:1", "file_name": "ig-1.md", "extracted_at": "2026-08-01T00:00:00+00:00",
        "content_id": "ig-1", "owner": "client", "platform": "instagram", "format": "reel",
        "title": "Instagram reel: test",
        "published": "2026-08-01T10:00:00+00:00", "pillar": "Mindset", "hook_type": "bold_claim",
        "tone": "direct", "attribution": "inferred", "cta_type": "follow",
        "views": 1000, "likes": 50, "comments": 10, "engagement_rate": 0.06,
    }
    cilib.write_note(raw_dir / "ig-1.md", raw1,
                      "# Instagram reel: test\n\n## Profile\ntext ^[extracted]\n")

    raw2 = {
        "source_path": "instagram:2", "file_name": "ig-2.md", "extracted_at": "2026-08-02T00:00:00+00:00",
        "content_id": "ig-2", "owner": "client", "platform": "instagram", "format": "carousel",
        "title": "Instagram carousel: test",
        "published": "2026-08-02T10:00:00+00:00", "pillar": "Morning Routine", "hook_type": "how_to",
        "tone": "educational", "attribution": "confirmed", "cta_type": "save",
        "views": 2000, "likes": 80, "comments": 40, "engagement_rate": 0.10,
    }
    cilib.write_note(raw_dir / "ig-2.md", raw2,
                      "# Instagram carousel: test\n\n## Profile\ntext ^[extracted]\n")

    raw3 = {
        "source_path": "instagram:3", "file_name": "ig-3.md", "extracted_at": "2026-08-03T00:00:00+00:00",
        "content_id": "ig-3", "owner": "client", "platform": "instagram", "format": "image",
        "title": "Instagram image: orphan",
        "published": "2026-08-03T10:00:00+00:00", "pillar": "Mindset", "hook_type": "question",
        "tone": "playful", "attribution": "inferred", "cta_type": "none",
        "views": 500, "likes": 20, "comments": 2, "engagement_rate": 0.04,
    }
    cilib.write_note(raw_dir / "ig-3.md", raw3,
                      "# Instagram image: orphan\n\n## Profile\ntext ^[extracted]\n")

    # --- atoms -----------------------------------------------------------
    posts_dir = vault / "acme" / "posts"
    posts_dir.mkdir(parents=True)

    atom1_fm = {
        "title": "Instagram reel: test", "category": "post", "tags": ["reel"],
        "summary": "s", "sources": ["instagram:1"],
        "relationships": [
            {"type": "exemplifies", "target": "[[acme/pillars/mindset]]"},
            {"type": "exemplifies", "target": "[[acme/hooks/bold-claim]]"},
            {"type": "exemplifies", "target": "[[acme/tones/direct]]"},
        ],
        "provenance": {"extracted": 0.6, "inferred": 0.4}, "base_confidence": 0.8,
        "lifecycle": "draft", "lifecycle_changed": "2026-08-01", "tier": "core",
        "created": "2026-08-01", "updated": "2026-08-01",
        # machine block, matches raw1 exactly on the keys present
        "content_id": "ig-1", "owner": "client", "platform": "instagram", "format": "reel",
        "published": "2026-08-01T10:00:00+00:00", "pillar": "Mindset", "hook_type": "bold_claim",
        "tone": "direct", "attribution": "inferred", "cta_type": "follow",
        "views": 1000, "likes": 50, "comments": 10, "engagement_rate": 0.06,
    }
    cilib.write_note(posts_dir / "mindset-post.md", atom1_fm,
                      "# Instagram reel: test\n\n## Summary\ns ^[extracted]\n\n"
                      "## Attribution (inferred)\npillar: Mindset ^[inferred]\n")

    atom2_fm = {
        "title": "Instagram carousel: test", "category": "post", "tags": ["carousel"],
        "summary": "s", "sources": ["instagram:2"],
        "relationships": [
            {"type": "exemplifies", "target": "[[acme/pillars/morning-routine]]"},
            {"type": "exemplifies", "target": "[[acme/tones/educational]]"},
            # exemplifies -> hooks/how-to intentionally missing (edge drift)
        ],
        "provenance": {"extracted": 0.9, "inferred": 0.1}, "base_confidence": 0.8,
        "lifecycle": "draft",  # invariant drift: attribution confirmed but lifecycle draft
        "lifecycle_changed": "2026-08-02", "tier": "core",
        "created": "2026-08-02", "updated": "2026-08-02",
        # machine block, deliberately drifted vs raw2
        "content_id": "ig-2", "owner": "client", "platform": "instagram", "format": "carousel",
        "published": "2026-08-02T10:00:00+00:00", "pillar": "Morning Routine", "hook_type": "how_to",
        "tone": "educational", "attribution": "confirmed", "cta_type": "save",
        "views": 2000, "likes": 999,  # mismatch vs raw2 likes=80
        # "comments" omitted entirely -> missing key (raw2 has comments=40)
        "engagement_rate": 0.10,
        "topics": ["extra"],  # extra key: not present on raw2 at all
    }
    cilib.write_note(posts_dir / "routine-post.md", atom2_fm,
                      "# Instagram carousel: test\n\n## Summary\ns ^[extracted]\n\n"
                      # invariant drift: confirmed attribution still has the inferred heading
                      "## Attribution (inferred)\npillar: Morning Routine ^[inferred]\n")


def run_reconcile(vault, extra_args=()):
    cmd = [sys.executable, str(SCRIPTS / "reconcile.py"), "--vault", str(vault),
           "--wiki-root", WIKI_ROOT, *extra_args]
    out = subprocess.run(cmd, capture_output=True, text=True)
    return out


@pytest.fixture()
def vault():
    v = SCRATCH_ROOT / "reconcile-test"
    build_vault(v)
    yield v
    shutil.rmtree(v, ignore_errors=True)


def test_atoms_checked_and_matching_atom_has_no_drift(vault):
    out = run_reconcile(vault)
    result = json.loads(out.stdout)
    assert result["atoms_checked"] == 2
    mindset_drift = [d for d in result["drift"] if d["atom"].endswith("mindset-post")]
    assert mindset_drift == []


def test_drift_findings_on_the_drifted_atom(vault):
    out = run_reconcile(vault)
    result = json.loads(out.stdout)
    routine_drift = {(d["key"], d["kind"]) for d in result["drift"] if d["atom"].endswith("routine-post")}
    assert ("likes", "mismatch") in routine_drift
    assert ("comments", "missing") in routine_drift
    assert ("topics", "extra") in routine_drift
    assert ("exemplifies:hook_type", "edge_missing") in routine_drift
    assert ("attribution_inferred_heading", "invariant") in routine_drift
    assert ("lifecycle", "invariant") in routine_drift
    # exit 1 because drift is non-empty
    assert out.returncode == 1


def test_raw_without_atom_reports_the_orphan(vault):
    out = run_reconcile(vault)
    result = json.loads(out.stdout)
    assert result["raw_without_atom"] == ["ig-3"]
    assert result["missing_raw"] == []


def test_summary_counts(vault):
    out = run_reconcile(vault)
    result = json.loads(out.stdout)
    s = result["summary"]
    assert s["mismatch_count"] == 1
    assert s["missing_key_count"] == 1
    assert s["extra_key_count"] == 1
    assert s["edge_missing_count"] == 1
    assert s["invariant_count"] == 2
    assert s["drift_count"] == len(result["drift"])


def test_fix_hot_writes_lines_and_is_idempotent(vault):
    out1 = run_reconcile(vault, extra_args=("--fix-hot",))
    result1 = json.loads(out1.stdout)
    hot_text_1 = (vault / "hot.md").read_text(encoding="utf-8")
    assert result1["hot_lines_added"] == len(result1["drift"])
    assert "reconcile:" in hot_text_1
    assert hot_text_1.count("reconcile:") == len(result1["drift"])
    # other sections of hot.md untouched
    assert "## Open Questions" in hot_text_1

    out2 = run_reconcile(vault, extra_args=("--fix-hot",))
    result2 = json.loads(out2.stdout)
    hot_text_2 = (vault / "hot.md").read_text(encoding="utf-8")
    # no new lines added the second time around
    assert result2["hot_lines_added"] == 0
    assert hot_text_1 == hot_text_2


def test_no_fix_hot_leaves_hot_md_untouched(vault):
    before = (vault / "hot.md").read_text(encoding="utf-8")
    run_reconcile(vault)
    after = (vault / "hot.md").read_text(encoding="utf-8")
    assert before == after
