"""Gestion des releases, vagues Canary et états de livraison simulée P04.

CLI: importable par l'API FastAPI; aucune exécution de binaire distant.
Dépendances: stdlib sqlite3/hashlib/json. IN: versions, nœuds, rapports de santé.
OUT: manifestes immuables, états des rollouts, journaux d'audit SQLite.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone

from industrial_edge_lab.control_plane.registry import get_node, set_desired, validate_version

SCHEMA = """
CREATE TABLE IF NOT EXISTS releases (
 version TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rollouts (
 rollout_id INTEGER PRIMARY KEY AUTOINCREMENT, version TEXT NOT NULL,
 phase TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rollout_nodes (
 rollout_id INTEGER NOT NULL, node_id TEXT NOT NULL, wave INTEGER NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending', detail TEXT NOT NULL DEFAULT '',
 PRIMARY KEY (rollout_id, node_id)
);
"""


def initialize(db: sqlite3.Connection) -> None:
    """Crée les tables P04 sur un registre P03 existant sans effacer ses données."""
    db.executescript(SCHEMA)


def timestamp() -> str:
    """Retourne une date UTC ISO pour tracer les créations de releases."""
    return datetime.now(timezone.utc).isoformat()


def canonical(value: dict) -> str:
    """Sérialise les données dans un ordre stable pour les empreintes SHA-256."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def publish(db: sqlite3.Connection, version: str, healthy: bool = True) -> dict:
    """Publie une release immuable contenant uniquement des données JSON simulées."""
    validate_version(version)
    if type(healthy) is not bool:
        raise ValueError("healthy doit être booléen")
    initialize(db)
    payload = canonical(
        {
            "application": "industrial-edge-runtime",
            "version": version,
            "healthcheck_pass": healthy,
            "schema_version": 1,
        }
    )
    sha = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    with db:
        db.execute(
            "INSERT OR IGNORE INTO releases VALUES(?,?,?,?)", (version, payload, sha, timestamp())
        )
    result = get_release(db, version)
    if result["sha256"] != sha:
        raise ValueError("Release déjà publiée avec un contenu différent (immutabilité)")
    return result


def get_release(db: sqlite3.Connection, version: str) -> dict:
    """Retourne un manifeste et un artefact JSON vérifiables."""
    validate_version(version)
    initialize(db)
    row = db.execute(
        "SELECT version,payload,sha256,created_at FROM releases WHERE version=?", (version,)
    ).fetchone()
    if row is None:
        raise KeyError(version)
    return dict(row)


def start_rollout(db: sqlite3.Connection, version: str, node_ids: list[str]) -> dict:
    """Programme un Canary sur le premier nœud et une seconde vague sur les autres."""
    get_release(db, version)
    if not 1 <= len(node_ids) <= 20 or len(set(node_ids)) != len(node_ids):
        raise ValueError("1 à 20 nœuds distincts requis")
    for node_id in node_ids:
        get_node(db, node_id)
    with db:
        cursor = db.execute(
            "INSERT INTO rollouts(version,phase,status,created_at) VALUES(?,'canary','running',?)",
            (version, timestamp()),
        )
        rollout_id = cursor.lastrowid
        if rollout_id is None:
            raise RuntimeError("Identifiant du rollout indisponible")
        for i, node_id in enumerate(node_ids):
            db.execute(
                "INSERT INTO rollout_nodes(rollout_id,node_id,wave) VALUES(?,?,?)",
                (rollout_id, node_id, 0 if i == 0 else 1),
            )
    set_desired(db, node_ids[0], version)
    return get_rollout(db, rollout_id)


def get_rollout(db: sqlite3.Connection, rollout_id: int) -> dict:
    """Expose les résultats de chaque nœud et l'étape active du déploiement."""
    initialize(db)
    row = db.execute("SELECT * FROM rollouts WHERE rollout_id=?", (rollout_id,)).fetchone()
    if row is None:
        raise KeyError(str(rollout_id))
    result = dict(row)
    result["nodes"] = [
        dict(item)
        for item in db.execute(
            "SELECT node_id,wave,status,detail FROM rollout_nodes WHERE rollout_id=? ORDER BY wave,node_id",
            (rollout_id,),
        )
    ]
    return result


def report(
    db: sqlite3.Connection, node_id: str, version: str, status: str, detail: str = ""
) -> list[dict]:
    """Stocke l'issue d'une installation; un échec stoppe le rollout concerné."""
    validate_version(version)
    if status not in {"healthy", "rolled_back"} or len(detail) > 500:
        raise ValueError("Rapport invalide")
    initialize(db)
    rows = db.execute(
        "SELECT rn.rollout_id FROM rollout_nodes rn JOIN rollouts r USING(rollout_id) "
        "WHERE rn.node_id=? AND r.version=? AND r.status='running' AND rn.status='pending'",
        (node_id, version),
    ).fetchall()
    for row in rows:
        rollout_id = row[0]
        with db:
            db.execute(
                "UPDATE rollout_nodes SET status=?,detail=? WHERE rollout_id=? AND node_id=?",
                (status, detail, rollout_id, node_id),
            )
            if status == "rolled_back":
                db.execute(
                    "UPDATE rollouts SET status='failed',phase='stopped' WHERE rollout_id=?",
                    (rollout_id,),
                )
    return [get_rollout(db, row[0]) for row in rows]


def advance(db: sqlite3.Connection, rollout_id: int) -> dict:
    """N'ouvre la vague suivante que si le Canary a été déclaré healthy."""
    rollout = get_rollout(db, rollout_id)
    if rollout["status"] != "running" or rollout["phase"] != "canary":
        raise ValueError("Rollout non éligible à l'avancement")
    first = [node for node in rollout["nodes"] if node["wave"] == 0]
    if len(first) != 1 or first[0]["status"] != "healthy":
        raise ValueError("Canary non validé : passage à la vague suivante interdit")
    with db:
        db.execute("UPDATE rollouts SET phase='general' WHERE rollout_id=?", (rollout_id,))
    for node in rollout["nodes"]:
        if node["wave"] == 1:
            set_desired(db, node["node_id"], rollout["version"])
    return get_rollout(db, rollout_id)


def finish(db: sqlite3.Connection, rollout_id: int) -> dict:
    """Clôture le rollout seulement si tous les nœuds sont healthy."""
    rollout = get_rollout(db, rollout_id)
    if rollout["status"] != "running" or any(n["status"] != "healthy" for n in rollout["nodes"]):
        raise ValueError("Tous les nœuds doivent être healthy avant clôture")
    with db:
        db.execute(
            "UPDATE rollouts SET status='completed',phase='done' WHERE rollout_id=?", (rollout_id,)
        )
    return get_rollout(db, rollout_id)
