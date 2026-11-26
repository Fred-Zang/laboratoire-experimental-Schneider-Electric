"""Inbox Control Plane P07 : IN event_id JSON, OUT SQLite sans doublon.

CLI : import via FastAPI endpoints. Dépendance : sqlite3 standard uniquement.
"""

from __future__ import annotations

import json
import sqlite3

from industrial_edge_lab.sync.outbox import validate


def ensure(db: sqlite3.Connection) -> None:
    """Ajoute la boîte de réception sans réinitialiser l'inventaire P03."""
    db.execute("""CREATE TABLE IF NOT EXISTS sync_inbox (
        event_id TEXT PRIMARY KEY, node_id TEXT NOT NULL, payload TEXT NOT NULL)""")
    db.commit()


def ingest(db: sqlite3.Connection, event_id: str, node_id: str, payload: dict) -> dict:
    """INSERT OR IGNORE protège contre retry et réponse HTTP perdue."""
    validate(event_id, node_id, payload)
    ensure(db)
    with db:
        cursor = db.execute(
            "INSERT OR IGNORE INTO sync_inbox(event_id,node_id,payload) VALUES(?,?,?)",
            (event_id, node_id, json.dumps(payload, sort_keys=True)),
        )
        existing = db.execute(
            "SELECT node_id,payload FROM sync_inbox WHERE event_id=?", (event_id,)
        ).fetchone()
        if existing[0] != node_id or json.loads(existing[1]) != payload:
            raise ValueError("Conflit d'identifiant idempotent")
    return {"event_id": event_id, "accepted": True, "new": cursor.rowcount == 1}


def ids(db: sqlite3.Connection) -> list[str]:
    """Liste les identifiants uniques présents au centre."""
    ensure(db)
    return [row[0] for row in db.execute("SELECT event_id FROM sync_inbox ORDER BY event_id")]
