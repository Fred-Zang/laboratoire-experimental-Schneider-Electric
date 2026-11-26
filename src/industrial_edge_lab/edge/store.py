"""Persistance locale SQLite pour un Edge déconnectable.

IN : dict d'événement classifié (schema_version, machine_id, sequence, status).
OUT : événement inséré ou doublon ignoré ; compteurs et historique consultables.
CLI : python -m industrial_edge_lab.edge.store --db data/p02-demo.sqlite --stats
Dépendances : sqlite3 / json / pathlib (bibliothèque standard).
SQLite est autonome et persiste dans le volume /app/data de l'Edge.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    edge_node_id TEXT NOT NULL,
    machine_id TEXT NOT NULL,
    sequence INTEGER NOT NULL CHECK (sequence >= 0),
    run_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('NORMAL','ALERTE')),
    anomaly INTEGER NOT NULL,
    payload TEXT NOT NULL,
    received_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    UNIQUE(edge_node_id, machine_id, run_id, sequence)
);
CREATE INDEX IF NOT EXISTS idx_events_status ON events(status, id);
"""


def open_store(db_path: str | Path) -> sqlite3.Connection:
    """Ouvre la base, crée le schéma et configure la concurrence WAL.

    Args:
        db_path: chemin de persistance SQLite sur disque.
    Returns:
        Connexion SQLite à fermer par l'appelant.
    """
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=10)
    connection.execute("PRAGMA busy_timeout=10000")
    connection.execute("PRAGMA journal_mode=WAL")
    connection.executescript(SCHEMA)
    return connection


def insert_event(connection: sqlite3.Connection, event: dict) -> bool:
    """Enregistre atomiquement une mesure ; False si déjà reçue (QoS1).

    Args:
        connection: base SQLite initialisée.
        event: événement enrichi par le classificateur Edge.
    Returns:
        True pour un nouvel événement, False pour un doublon.
    Raises:
        KeyError, ValueError, sqlite3.Error: événement invalide ou E/S en échec.
    """
    node = event["edge_node_id"]
    machine = event["machine_id"]
    sequence = event["sequence"]
    status = event["status"]
    run_id = event.get("run_id", "legacy-p01")
    if not isinstance(node, str) or not node or not isinstance(machine, str) or not machine:
        raise ValueError("Identifiant Edge/machine invalide")
    if not isinstance(run_id, str) or not run_id:
        raise ValueError("run_id invalide")
    if type(sequence) is not int or sequence < 0 or status not in ("NORMAL", "ALERTE"):
        raise ValueError("Séquence ou statut invalide")
    body = json.dumps(event, ensure_ascii=False, allow_nan=False)
    with connection:
        cursor = connection.execute(
            """INSERT OR IGNORE INTO events
               (edge_node_id, machine_id, run_id, sequence, status, anomaly, payload)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (node, machine, run_id, sequence, status, int(bool(event.get("anomaly"))), body),
        )
    return cursor.rowcount == 1


def counts(connection: sqlite3.Connection) -> dict:
    """Retourne le total des mesures et des anomalies durables."""
    total, alerts = connection.execute(
        "SELECT COUNT(*), COALESCE(SUM(anomaly), 0) FROM events"
    ).fetchone()
    return {"total": int(total), "alerts": int(alerts)}


def last_events(connection: sqlite3.Connection, limit: int = 10) -> list[dict]:
    """Charge les derniers événements, triés du plus récent au plus ancien."""
    if not 1 <= limit <= 100:
        raise ValueError("limit doit être compris entre 1 et 100")
    rows = connection.execute(
        "SELECT payload FROM events ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [json.loads(row[0]) for row in rows]


def main() -> None:
    """Affiche les statistiques de la base pour diagnostiquer le nœud."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/p02-demo.sqlite")
    parser.add_argument("--stats", action="store_true")
    args = parser.parse_args()
    connection = open_store(args.db)
    try:
        print(json.dumps(counts(connection), ensure_ascii=False))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
