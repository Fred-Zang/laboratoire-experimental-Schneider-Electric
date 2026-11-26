"""Tests des garde-fous, preuves et audit du workflow P06."""

import pytest

from industrial_edge_lab.agentic.workflow import read_telemetry, run

EVENT = {"machine_id": "MOTOR-001", "temperature_c": 92.0, "vibration_mm_s": 4.7}


def incident(approved=False, events=None):
    return {
        "incident_id": "INC-1",
        "machine_id": "MOTOR-001",
        "events": [EVENT] if events is None else events,
        "approved": approved,
    }


def test_refusal_requires_human():
    result = run(incident())
    assert result["decision"] == "human_review_required"
    assert result["report"]["action_ot"] == "INTERDITE"
    assert result["report"]["sources"] == ["synthetic-event:0"]
    assert len(result["audit"]) == 4


def test_approved_report_not_machine_actuation():
    result = run(incident(approved=True))
    assert result["decision"] == "approved_report_only"
    assert result["report"]["action_ot"] == "INTERDITE"


def test_missing_data_safe():
    result = run(incident(events=[]))
    assert result["decision"] == "insufficient_evidence"
    assert result["report"]["sources"] == []


def test_tool_limit_and_determinism():
    with pytest.raises(ValueError):
        read_telemetry(incident(events=[EVENT] * 11))
    assert run(incident(), use_langgraph=False)["report"] == run(incident())["report"]
