"""Tests directs des routes HTTP, sans conteneur ni réseau réel."""

from fastapi.testclient import TestClient

from industrial_edge_lab.control_plane.api import app


def test_register_desired_heartbeat_and_audit(tmp_path, monkeypatch):
    """Vérifie que la REST API sépare versions désirées et observées."""
    monkeypatch.setenv("FLEET_DB_FILE", str(tmp_path / "fleet.sqlite"))
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    response = client.post("/nodes/register", json={"node_id": "EDGE-123"})
    assert response.status_code == 200
    response = client.put("/nodes/EDGE-123/desired", json={"version": "v8"})
    assert response.json()["desired_version"] == "v8"
    assert not response.json()["converged"]
    response = client.post(
        "/nodes/EDGE-123/heartbeat", json={"actual_version": "v8", "sequence": 1}
    )
    assert response.json()["converged"]
    assert client.get("/nodes").json()[0]["node_id"] == "EDGE-123"
    assert client.get("/audit").json()[0]["event_type"] == "desired_updated"


def test_unknown_node(tmp_path, monkeypatch):
    """Une ressource inconnue retourne 404 au lieu d'une erreur serveur."""
    monkeypatch.setenv("FLEET_DB_FILE", str(tmp_path / "fleet.sqlite"))
    assert TestClient(app).get("/nodes/EDGE-999").status_code == 404
