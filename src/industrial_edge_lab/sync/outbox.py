"""Outbox P07 : IN incidents JSON, OUT SQLite et accusés de réception durables.

CLI: python -m industrial_edge_lab.sync.outbox seed CHEMIN COMPTE
Dépendances: sqlite3 + stdlib; indépendant de Docker. Idempotence par event_id.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path


def connect(path: str | Path) -> sqlite3.Connection:
    """Active le mode WAL et les verrous temporisés pour agents concurrents."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(target, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=10000")
    db.execute("""CREATE TABLE IF NOT EXISTS outbox (
        event_id TEXT PRIMARY KEY, node_id TEXT NOT NULL,
        payload TEXT NOT NULL, acked INTEGER NOT NULL DEFAULT 0,
        attempts INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)""")
    return db


def validate(event_id: str, node_id: str, payload: dict) -> None:
    """Contrôle la taille du message et les caractères des identifiants."""
    for key in (event_id, node_id):
        if not isinstance(key, str) or not 3 <= len(key) <= 80:
            raise ValueError("Identifiant invalide")
        if not all(x.isalnum() or x in "-_.:" for x in key):
            raise ValueError("Caractère interdit dans un identifiant")
    if not isinstance(payload, dict) or not payload or len(json.dumps(payload)) > 8192:
        raise ValueError("Payload absent ou trop volumineux")


def enqueue(db: sqlite3.Connection, event_id: str, node_id: str, payload: dict) -> bool:
    """Écrit la tâche dans une transaction, sans effacer un événement existant."""
    validate(event_id, node_id, payload)
    with db:
        result = db.execute(
            "INSERT OR IGNORE INTO outbox(event_id,node_id,payload,created_at) VALUES(?,?,?,?)",
            (
                event_id,
                node_id,
                json.dumps(payload, sort_keys=True),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
    return result.rowcount == 1


def pending(db: sqlite3.Connection, limit: int = 50) -> list[dict]:
    """Restitue les messages à envoyer par ordre d'insertion stable."""
    if not 1 <= limit <= 500:
        raise ValueError("Limit invalide")
    return [
        {**dict(row), "payload": json.loads(row["payload"])}
        for row in db.execute(
            "SELECT * FROM outbox WHERE acked=0 ORDER BY created_at,event_id LIMIT ?", (limit,)
        )
    ]


def attempted(db: sqlite3.Connection, event_id: str) -> None:
    """Comptabilise l'essai, même lorsque le réseau est indisponible."""
    with db:
        db.execute("UPDATE outbox SET attempts=attempts+1 WHERE event_id=?", (event_id,))


def acknowledge(db: sqlite3.Connection, event_id: str) -> None:
    """Marque transmis uniquement après confirmation explicite du centre."""
    with db:
        db.execute("UPDATE outbox SET acked=1 WHERE event_id=?", (event_id,))


def stats(db: sqlite3.Connection) -> dict:
    """Comptabilise les messages sans perdre ceux déjà acquittés."""
    row = db.execute(
        "SELECT COUNT(*) total, SUM(acked) acked, SUM(attempts) attempts FROM outbox"
    ).fetchone()
    return {
        "total": row["total"],
        "acked": row["acked"] or 0,
        "pending": row["total"] - (row["acked"] or 0),
        "attempts": row["attempts"] or 0,
    }


def main(argv: list[str]) -> int:
    """Sème des événements uniques pour les tests, sans écraser la base existante."""
    if len(argv) != 5 or argv[1] != "seed":
        print("Usage: seed CHEMIN NODE_ID PREFIX")
        return 2
    with connect(argv[2]) as db:
        for seq in range(1, 6):
            enqueue(
                db,
                f"{argv[4]}-{seq:03d}",
                argv[3],
                {"incident_id": f"INC-{argv[4]}-{seq:03d}", "severity": "warning"},
            )
        print(json.dumps(stats(db)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
