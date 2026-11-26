"""Tests de contrat du Control Plane P03 : registre, idempotence, heartbeat et audit."""

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from industrial_edge_lab.control_plane.registry import (
    audit_events,
    connect,
    get_node,
    heartbeat,
    list_nodes,
    register,
    set_desired,
)


def test_register_idempotent_and_desired_preserved(tmp_path):
    """Un re-register ne doit pas écraser une version demandée par l'administrateur."""
    with connect(tmp_path / "fleet.db") as db:
        register(db, "EDGE-001")
        set_desired(db, "EDGE-001", "v7")
        register(db, "EDGE-001")
        assert get_node(db, "EDGE-001")["desired_version"] == "v7"


def test_heartbeat_and_convergence(tmp_path):
    """Un heartbeat valide actualise l'état réel et le drapeau de convergence."""
    with connect(tmp_path / "fleet.db") as db:
        register(db, "EDGE-001")
        assert not get_node(db, "EDGE-001")["converged"]
        result = heartbeat(db, "EDGE-001", "v0.3.0", 1)
        assert result["online"] and result["converged"]
        assert result["last_sequence"] == 1


def test_old_heartbeat_rejected(tmp_path):
    """Le registre rejette un heartbeat retardé qui régressait la séquence."""
    with connect(tmp_path / "fleet.db") as db:
        register(db, "EDGE-001")
        heartbeat(db, "EDGE-001", "v0.3.0", 12)
        with pytest.raises(ValueError, match="périmé"):
            heartbeat(db, "EDGE-001", "v0.2.0", 11)
        assert get_node(db, "EDGE-001")["actual_version"] == "v0.3.0"


def test_offline_is_derived(tmp_path):
    """Un nœud ancien devient offline sans modifier le registre d'origine."""
    with connect(tmp_path / "fleet.db") as db:
        register(db, "EDGE-001")
        heartbeat(db, "EDGE-001", "v0.3.0", 1)
        old = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        db.execute("UPDATE nodes SET heartbeat_at=? WHERE node_id='EDGE-001'", (old,))
        assert not get_node(db, "EDGE-001")["online"]


def test_invalid_payload_and_audit(tmp_path):
    """Les entrées sont validées et les changements de cible journalisés."""
    with connect(tmp_path / "fleet.db") as db:
        with pytest.raises(ValueError):
            register(db, "!")
        register(db, "EDGE-002")
        with pytest.raises(ValueError):
            set_desired(db, "EDGE-002", "a b")
        set_desired(db, "EDGE-002", "v0.3.9")
        assert len(audit_events(db)) == 1
        assert len(list_nodes(db)) == 1


def test_persistence_after_reopen(tmp_path):
    """Une nouvelle connexion retrouve l'inventaire après fermeture SQLite."""
    path = tmp_path / "fleet.db"
    with connect(path) as db:
        register(db, "EDGE-003")
        heartbeat(db, "EDGE-003", "v0.3.0", 4)
    with connect(path) as db:
        assert get_node(db, "EDGE-003")["last_sequence"] == 4


def test_sqlite_schema_created(tmp_path):
    """Le registre de flotte reste exploitable avec SQLite standard."""
    path = tmp_path / "fleet.db"
    with connect(path) as db:
        assert isinstance(db, sqlite3.Connection)
