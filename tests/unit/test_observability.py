"""Tests isolés P12 : aucun appel à LangSmith ni aux protocoles OT."""

import json
import os

import pytest

from industrial_edge_lab.agentic.observability_p12 import (
    allow_langsmith,
    synthetic_incident,
    trace_demo,
)


def test_synthetic_only():
    incident = synthetic_incident()
    assert incident["approved"] is False
    assert incident["events"][0]["temperature_c"] > 80


def test_cloud_rejected_without_double_opt_in():
    with pytest.raises(ValueError, match="P12_ALLOW_LANGSMITH"):
        allow_langsmith("langsmith", {"LANGSMITH_API_KEY": "example"})


def test_cloud_rejected_without_key():
    with pytest.raises(ValueError, match="LANGSMITH_API_KEY"):
        allow_langsmith("langsmith", {"P12_ALLOW_LANGSMITH": "YES"})


def test_cloud_opt_in_contract():
    allow_langsmith("langsmith", {"P12_ALLOW_LANGSMITH": "YES", "LANGSMITH_API_KEY": "demo"})


def test_unknown_mode_rejected():
    with pytest.raises(ValueError):
        allow_langsmith("random", {})


def test_local_trace_real_graph_and_no_cloud(tmp_path, monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    report = trace_demo("local", tmp_path / "trace.json")
    assert os.environ["LANGSMITH_TRACING"] == "false"
    assert report["cloud_trace_requested"] is False
    assert report["no_ot_actuation"] is True
    assert [step["node"] for step in report["nodes"]] == [
        "read_telemetry",
        "classify",
        "human_gate",
        "render_report",
    ]
    stored = json.loads((tmp_path / "trace.json").read_text(encoding="utf-8"))
    assert "temperature_c" not in json.dumps(stored)
    assert "events" not in stored


def test_local_no_file_when_unrequested():
    assert trace_demo("local")["source"] == "synthetic-only"
