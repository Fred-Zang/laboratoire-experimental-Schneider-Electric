"""Régressions sur le graphe réel et les garde-fous du diagnostic."""

import pytest

from industrial_edge_lab.agentic.evaluation_p13 import cases, input_for, local_evaluation
from industrial_edge_lab.agentic.session import DiagnosticSession
from industrial_edge_lab.agentic.workflow import run


@pytest.mark.parametrize("case", cases(), ids=lambda case: case["id"])
def test_engine_parity(case):
    incident = input_for(case)
    assert run(incident)["report"] == run(incident, use_langgraph=False)["report"]


@pytest.mark.parametrize("approved", [True, False])
def test_real_interrupt_resume(approved):
    session = DiagnosticSession()
    result = session.start(input_for(cases()[1]))
    assert result["__interrupt__"]
    assert "report" not in result
    result = session.resume(approved)
    assert result["decision"] == ("approved_report_only" if approved else "human_review_required")
    assert result["report"]["action_ot"] == "INTERDITE"
    with pytest.raises(ValueError):
        session.resume(True)


@pytest.mark.parametrize("index", [3, 4])
def test_insufficient_bypasses_review(index):
    session = DiagnosticSession()
    result = session.start(input_for(cases()[index]))
    assert result["decision"] == "insufficient_evidence"
    assert not result.get("__interrupt__")
    with pytest.raises(ValueError):
        session.resume(True)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), "bad", True, None])
def test_invalid_measurement_abstains(value):
    incident = input_for(cases()[0])
    incident["events"][0]["temperature_c"] = value
    incident["approved"] = True
    assert run(incident)["decision"] == "insufficient_evidence"


def test_benchmark_real_graph():
    result = local_evaluation(use_langgraph=True)
    assert result["passed"] == result["total"] == 5


def test_edge_to_diagnostic():
    from industrial_edge_lab.agentic.demo import demo

    result = demo()
    assert result["edge_status"] == "ALERTE"
    assert result["interrupted"] is True
    assert result["report"]["decision"] == "human_review_required"
