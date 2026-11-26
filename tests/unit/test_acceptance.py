"""P09 : contrats transverses hors Docker et sans données persistantes."""

from industrial_edge_lab.agentic.workflow import run
from industrial_edge_lab.dashboard.aggregate import event_key, summarize
from industrial_edge_lab.ml.model import predict_or_fallback


def test_pipeline_correlation_and_human_gate():
    item = {
        "edge_node_id": "EDGE-001",
        "machine_id": "MOTOR-001",
        "run_id": "p09",
        "sequence": 4,
        "temperature_c": 95.0,
        "vibration_mm_s": 2.0,
        "status": "ALERTE",
    }
    model = predict_or_fallback("no-such-model-p09.json", 95.0, 2.0)
    result = run(
        {
            "incident_id": "INC-P09-T1",
            "machine_id": "MOTOR-001",
            "events": [item],
            "approved": False,
        }
    )
    dashboard = summarize([{"online": True, "converged": True}], [item])
    assert model["anomaly"] is True
    assert result["decision"] == "human_review_required"
    assert result["report"]["action_ot"] == "INTERDITE"
    assert dashboard["events"][0]["correlation_id"] == event_key(item)


def test_pipeline_rejects_unproven_diagnosis():
    result = run(
        {"incident_id": "INC-P09-T2", "machine_id": "MOTOR-001", "events": [], "approved": False}
    )
    assert result["decision"] == "insufficient_evidence"
    assert result["report"]["action_ot"] == "INTERDITE"
