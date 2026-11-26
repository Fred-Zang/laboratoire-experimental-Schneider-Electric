"""Tests SQLite P02 : persistance, déduplication, données invalides et lecture."""

import pytest

from industrial_edge_lab.edge.store import counts, insert_event, last_events, open_store


def sample(seq=1, machine="MOTOR-001"):
    """Fabrique un événement validé minimal pour les tests unitaires."""
    return dict(
        edge_node_id="EDGE-001",
        machine_id=machine,
        run_id="run-test",
        sequence=seq,
        status="ALERTE",
        anomaly=True,
        schema_version=1,
    )


def test_insert_and_duplicate(tmp_path):
    """Un doublon MQTT QoS1 ne doit pas être réenregistré."""
    db = tmp_path / "edge.sqlite"
    conn = open_store(db)
    assert insert_event(conn, sample()) is True
    assert insert_event(conn, sample()) is False
    assert counts(conn) == {"total": 1, "alerts": 1}
    conn.close()
    reopened = open_store(db)
    assert counts(reopened)["total"] == 1
    reopened.close()


def test_independent_machines_and_sequences(tmp_path):
    """La clé de déduplication contient nœud, machine, session et séquence."""
    conn = open_store(tmp_path / "db.sqlite")
    assert insert_event(conn, sample(1, "MOTOR-001"))
    assert insert_event(conn, sample(1, "MOTOR-002"))
    assert insert_event(conn, sample(2, "MOTOR-001"))
    assert len(last_events(conn)) == 3
    conn.close()


def test_invalid_sequence(tmp_path):
    """Les séquences booléennes sont rejetées explicitement."""
    conn = open_store(tmp_path / "db.sqlite")
    with pytest.raises(ValueError):
        insert_event(conn, sample(True))
    conn.close()


def test_bad_limit(tmp_path):
    """Interdit un historique illimité susceptible de saturer le nœud."""
    conn = open_store(tmp_path / "db.sqlite")
    with pytest.raises(ValueError):
        last_events(conn, 101)
    conn.close()


def test_uniqueness_survives_connection_restart(tmp_path):
    """La contrainte SQL est durable après fermeture et réouverture."""
    db = tmp_path / "db.sqlite"
    conn = open_store(db)
    insert_event(conn, sample())
    conn.close()
    conn = open_store(db)
    assert not insert_event(conn, sample())
    assert counts(conn)["total"] == 1
    conn.close()
