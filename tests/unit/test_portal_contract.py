"""Public portal contracts: static assets, evidence and publication boundary."""

import html
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PORTAL = ROOT / "portal"


def test_static_portal_contract():
    result = subprocess.run(
        [sys.executable, "scripts/validate_portal.py", "--static-only"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_public_evidence_is_historical():
    evidence = json.loads((PORTAL / "evidence.json").read_text())
    assert evidence["unit_tests"] == 118
    assert evidence["checks_total"] == evidence["checks_passed"] == 22
    assert evidence["benchmark"]["remote_langsmith"] == "not_run"
    assert evidence["date"] == "2026-11-26"


def test_both_e2e_scenarios_are_separate_and_safe():
    scenarios = json.loads((PORTAL / "evidence.json").read_text())["scenarios"]
    assert set(scenarios) == {"mqtt", "opcua"}
    assert all(not scenario["actions_enabled"] for scenario in scenarios.values())
    assert all(scenario["model_version"] == "ml-v0.5.0" for scenario in scenarios.values())


def test_mermaid_sources_are_embedded_and_available():
    page = (PORTAL / "index.html").read_text()
    sources = list((PORTAL / "diagrams").glob("*.mmd"))
    assert len(sources) == 6
    for source in sources:
        assert html.escape(source.read_text()) in page
        assert source.with_suffix(".svg").is_file()


def test_pages_uploads_only_the_public_site():
    workflow = (ROOT / ".github/workflows/pages.yml").read_text()
    assert "path: portal\n" in workflow
    assert "--static-only" in workflow
    assert "docs/private" not in workflow
    assert "--directory portal" in (ROOT / "Makefile").read_text()


def test_portal_discloses_limits():
    page = (PORTAL / "index.html").read_text()
    assert "Pas de LLM génératif" in page
    assert "service distant n’a pas été réexécuté" in page
    assert "Aucun statut de qualification industrielle" in page
    assert "pas branché automatiquement au broker" in page
