"""Tests P08 : corrélation stable, erreurs réseau et interface sans action OT."""

from fastapi.testclient import TestClient

from industrial_edge_lab.dashboard import app as module
from industrial_edge_lab.dashboard.aggregate import event_key, summarize


def test_correlation_stable_and_aggregate():
    event = {
        "edge_node_id": "EDGE-001",
        "machine_id": "MOTOR-001",
        "run_id": "r",
        "sequence": 1,
        "status": "ALERTE",
    }
    assert event_key(event) == event_key(dict(event))
    result = summarize([{"online": True, "converged": False}], [event])
    assert result["sample_alerts"] == 1
    assert result["fleet_online"] == 1
    assert event_key(event).startswith("evt-")


def test_dashboard_degraded(monkeypatch):
    def unavailable(*args, **kwargs):
        raise ConnectionError("indisponible")

    monkeypatch.setattr(module, "remote_json", unavailable)
    monkeypatch.setattr(module, "local_backlog", unavailable)
    client = TestClient(module.app)
    assert client.get("/health").json()["status"] == "ok"
    snap = client.get("/api/snapshot").json()
    assert snap["status"] == "degraded"
    assert snap["actions_enabled"] is False
    assert snap["summary"]["fleet_total"] == 0
    assert client.get("/ready").json()["status"] == "degraded"
    assert "textContent" in client.get("/").text
    assert client.post("/api/snapshot").status_code == 405


def test_dashboard_partial_failure(monkeypatch):
    def fake_remote(base, path, timeout=1):
        if path == "/nodes":
            return [{"node_id": "EDGE-001", "online": True, "converged": True}]
        if path.startswith("/events"):
            return [{"machine_id": "PUMP-003", "sequence": 3, "status": "NORMAL"}]
        raise ConnectionError("audit off")

    monkeypatch.setattr(module, "remote_json", fake_remote)
    monkeypatch.setattr(
        module, "local_backlog", lambda path: {"total": 3, "acked": 2, "pending": 1, "attempts": 4}
    )
    snap = module.snapshot()
    assert snap["status"] == "degraded"
    assert snap["summary"]["outbox"]["pending"] == 1
    assert snap["summary"]["events"][0]["correlation_id"].startswith("evt-")
