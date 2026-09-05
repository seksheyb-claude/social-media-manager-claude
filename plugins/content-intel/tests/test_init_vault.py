#!/usr/bin/env python3
"""Tests for scripts/init_vault.py.

Scaffolds tests/scratch-vault, then proves the compiled contract actually
satisfies the (read-only) wiki-pipeline plugin's real validators by copying
the golden atom set (tests/golden/atoms/, one atom per category) into the
vault's governed root and running validate_atom.py + gates.py from that
plugin. Also covers idempotence, --force, and placeholder rendering."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = PLUGIN_ROOT / "scripts"
INIT_VAULT = SCRIPTS / "init_vault.py"
GOLDEN_ATOMS = PLUGIN_ROOT / "tests" / "golden" / "atoms"
SCRATCH_VAULT = PLUGIN_ROOT / "tests" / "scratch-vault"

# The wiki-pipeline plugin (not part of this repo; never modified by us) —
# see the task brief for this exact local-agent-mode path.
WIKI_ROOT = Path(
    "/Users/sekshey/Library/Application Support/Claude/local-agent-mode-sessions/"
    "d02cc727-7681-40db-aff2-878a43a950da/47828316-d8fb-4bb6-8adf-f583f8170675/"
    "rpm/plugin_01P6DK7M9d5fn86CHKkHXm1m"
)
VALIDATE_ATOM = WIKI_ROOT / "scripts" / "validate_atom.py"
GATES = WIKI_ROOT / "scripts" / "gates.py"

SLUG = "acme"

pytestmark = pytest.mark.skipif(
    not (WIKI_ROOT / "scripts" / "wikilib.py").exists(),
    reason="wiki-pipeline plugin not found at the expected local-agent-mode path",
)

# Expected contract tree size: CLAUDE.md + its 8 @imports (note-format,
# enforcement, hazards, sources/{posts,account,analysis,documents}, atoms).
EXPECTED_CONTRACT_FILES = 9


def run_init(vault, force=False, no_pin=False, ig_handle="acme", yt_handle="@AcmeYT"):
    cmd = [sys.executable, str(INIT_VAULT),
           "--vault", str(vault), "--slug", SLUG, "--name", "Acme Creator",
           "--ig-handle", ig_handle, "--yt-handle", yt_handle,
           "--timezone", "America/New_York", "--wiki-root", str(WIKI_ROOT)]
    if force:
        cmd.append("--force")
    if no_pin:
        cmd.append("--no-pin")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return json.loads(proc.stdout)


def copy_golden_atoms(vault_dir):
    dest_root = vault_dir / SLUG
    for src in GOLDEN_ATOMS.rglob("*.md"):
        rel = src.relative_to(GOLDEN_ATOMS)
        dst = dest_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, dst)


@pytest.fixture
def vault():
    if SCRATCH_VAULT.exists():
        shutil.rmtree(SCRATCH_VAULT)
    yield SCRATCH_VAULT


def test_golden_atoms_fixture_has_one_per_category():
    contract = json.loads((PLUGIN_ROOT / "templates" / "contract.manifest.template.json")
                           .read_text().replace("{{slug}}", SLUG)
                           .replace("{{ig_handle}}", "acme")
                           .replace("{{yt_handle_token}}", "acmeyt")
                           .replace("{{date}}", "2026-09-05"))
    plurals = sorted(contract["categories"].values())
    found_dirs = sorted(p.name for p in GOLDEN_ATOMS.iterdir() if p.is_dir())
    assert found_dirs == plurals
    atom_files = list(GOLDEN_ATOMS.rglob("*.md"))
    assert len(atom_files) == 16


def test_init_creates_expected_scaffold(vault):
    result = run_init(vault)
    assert result["vault"] == str(vault)
    assert result["contract_pinned"] is True
    assert result["contract_files_missing"] == []
    assert len(result["contract_files_found"]) == EXPECTED_CONTRACT_FILES

    assert "CLAUDE.md" in result["created"]
    assert "hot.md" in result["created"]
    assert "CAPABILITIES.md" in result["created"]
    assert "contract/note-format.md" in result["created"]
    assert "_state/contract.json" in result["created"]
    assert "_state/client.json" in result["created"]
    assert "_state/extract-pairs.json" in result["created"]
    for plural in ("posts", "pillars", "hooks", "tones", "accounts", "voice", "documents"):
        assert f"{SLUG}/{plural}/" in result["created"]
    assert "_analytics/" in result["created"]
    assert "competitors/README.md" in result["created"]
    assert "market/README.md" in result["created"]
    assert (vault / "competitors" / "README.md").exists()
    assert (vault / "market" / "README.md").exists()
    assert "reserved for phase 2" in (vault / "competitors" / "README.md").read_text().lower()
    assert "reserved for phase 2" in (vault / "market" / "README.md").read_text().lower()

    # .gitkeep markers became real (empty) directories, not literal files.
    assert (vault / "_raw" / "instagram").is_dir()
    assert not (vault / "_raw" / "instagram" / ".gitkeep").exists()

    client = json.loads((vault / "_state" / "client.json").read_text())
    assert client["client_slug"] == SLUG
    assert client["client_name"] == "Acme Creator"
    assert client["onboarded"] is False
    assert client["last_ingest_at"] is None
    assert client["ig_handle"] == "acme"
    assert client["yt_handle"] == "AcmeYT"          # leading @ stripped
    assert client["timezone"] == "America/New_York"

    pairs = json.loads((vault / "_state" / "extract-pairs.json").read_text())
    assert pairs == {"legacy": [], "sync": [], "qmd_collection": SLUG}

    contract = json.loads((vault / "_state" / "contract.json").read_text())
    assert contract["governed_root"] == SLUG
    assert contract["fingerprint"]
    assert contract["filename_stopwords"] == [SLUG, "acme", "acmeyt"]


def test_no_placeholders_remain(vault):
    run_init(vault)
    offenders = [str(p) for p in vault.rglob("*")
                 if p.is_file() and "{{" in p.read_text(encoding="utf-8", errors="replace")]
    assert offenders == []


def test_idempotent_second_run_skips_everything(vault):
    first = run_init(vault)
    assert first["created"], "first run should have created files"
    second = run_init(vault)
    assert second["created"] == []
    assert set(first["created"]) <= set(second["skipped"])
    assert second["contract_pinned"] == first["contract_pinned"]
    assert second["contract_files_missing"] == []


def test_force_recreates_but_content_is_stable(vault):
    run_init(vault)
    before = (vault / "CLAUDE.md").read_text()
    result = run_init(vault, force=True)
    assert "CLAUDE.md" in result["created"]
    assert "_state/contract.json" in result["created"]
    assert (vault / "CLAUDE.md").read_text() == before


def test_no_pin_leaves_fingerprint_null(vault):
    result = run_init(vault, no_pin=True)
    assert result["contract_pinned"] is False
    contract = json.loads((vault / "_state" / "contract.json").read_text())
    assert contract["fingerprint"] is None


def test_contract_loads_without_drift(vault):
    run_init(vault)
    sys.path.insert(0, str(WIKI_ROOT / "scripts"))
    import wikilib as W  # noqa: E402
    contract = W.load_contract(vault)  # raises RuntimeError on drift
    found, missing = W.contract_sources(vault, contract)
    assert missing == []
    assert len(found) == EXPECTED_CONTRACT_FILES


def test_golden_atoms_pass_validate_atom_and_gates(vault):
    run_init(vault)
    copy_golden_atoms(vault)

    atom_files = sorted((vault / SLUG).rglob("*.md"))
    assert len(atom_files) == 16

    for f in atom_files:
        proc = subprocess.run(
            [sys.executable, str(VALIDATE_ATOM), "--vault", str(vault), "--file", str(f)],
            capture_output=True, text=True)
        assert proc.returncode == 0, f"validate_atom.py failed on {f}:\n{proc.stdout}\n{proc.stderr}"
        out = json.loads(proc.stdout)
        assert out["violations"] == []

    proc = subprocess.run(
        [sys.executable, str(GATES), "--vault", str(vault)],
        capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    gate_result = json.loads(proc.stdout)
    assert gate_result["files_checked"] == 16
    assert gate_result["edges_checked"] > 0
    assert gate_result["failures"] == []
