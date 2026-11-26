"""Teste le contrat HTTP d'ingestion sécurisée et idempotente."""

from fastapi.testclient import TestClient

from industrial_edge_lab.control_plane.api import app


def test_sync_authorization_and_idempotence(tmp_path, monkeypatch):
    monkeypatch.setenv("FLEET_DB_FILE", str(tmp_path / "fleet.sqlite"))
    monkeypatch.setenv("SYNC_SHARED_TOKEN", "local-test-secret")
    client = TestClient(app)
    payload = {"event_id": "HTTP-0001", "node_id": "EDGE-001", "payload": {"severity": "warning"}}
    assert client.post("/sync/events", json=payload).status_code == 401
    headers = {"X-Lab-Token": "local-test-secret"}
    first = client.post("/sync/events", json=payload, headers=headers)
    second = client.post("/sync/events", json=payload, headers=headers)
    assert first.status_code == second.status_code == 200
    assert first.json()["new"] is True and second.json()["new"] is False
    assert client.get("/sync/events", headers=headers).json() == ["HTTP-0001"]
    conflict = {**payload, "payload": {"severity": "critical"}}
    assert client.post("/sync/events", json=conflict, headers=headers).status_code == 422
