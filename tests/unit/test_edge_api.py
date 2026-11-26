"""Tests FastAPI P02 sans navigateur et sans dépendance au broker."""

from industrial_edge_lab.edge.api import database_path, events, health, stats
from industrial_edge_lab.edge.store import insert_event, open_store


def test_api_read_only(tmp_path, monkeypatch):
    """Les routes retournent les données SQL sans exécuter Docker ni MQTT."""
    db = tmp_path / "api.sqlite"
    monkeypatch.setenv("EDGE_DB_FILE", str(db))
    assert database_path() == db
    conn = open_store(db)
    insert_event(
        conn,
        dict(
            edge_node_id="EDGE-001",
            machine_id="PUMP-003",
            sequence=2,
            status="NORMAL",
            anomaly=False,
        ),
    )
    conn.close()
    assert health()["status"] == "ok"
    assert stats() == {"total": 1, "alerts": 0}
    assert len(events(limit=5)) == 1
