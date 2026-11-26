"""Tests de réconciliation simulée sans serveur, Docker ni réseau externe."""

from industrial_edge_lab.fleet.agent import reconcile_step


def test_symbolic_reconciliation():
    """L'agent converge par version symbolique et retourne son état inspectable."""
    calls = []

    def fake_transport(base, path, method="GET", payload=None):
        calls.append((method, path, payload))
        if path.endswith("heartbeat"):
            return {"desired_version": "v0.3.1"}
        return {"node_id": "EDGE-002"}

    state = reconcile_step(
        "http://fake",
        "EDGE-002",
        {"sequence": 0, "actual_version": "v0.2.0"},
        transport=fake_transport,
    )
    assert state["actual_version"] == "v0.3.1"
    assert state["sequence"] == 2
    assert state["decision"] == "simulated_apply"
    assert len(calls) == 3


def test_pending_without_autoapply():
    """Désactiver la réconciliation n'altère jamais le logiciel déclaré."""

    def fake_transport(base, path, method="GET", payload=None):
        return {"desired_version": "v9"}

    state = reconcile_step(
        "http://fake",
        "EDGE-002",
        {"sequence": 0, "actual_version": "v1"},
        auto_apply=False,
        transport=fake_transport,
    )
    assert state["decision"] == "pending"
    assert state["actual_version"] == "v1"
