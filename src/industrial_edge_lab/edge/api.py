"""API de consultation en lecture seule du nœud Edge.

IN : base SQLite /app/data/edge-events.sqlite alimentée par MQTT.
OUT : GET /health, GET /stats, GET /events?limit=10 (JSON HTTP).
CLI : python -m uvicorn industrial_edge_lab.edge.api:app --host 0.0.0.0 --port 8000
Dépendances : fastapi, uvicorn, module edge.store.
Les endpoints ne commandent aucun automate et ne modifient aucune mesure.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query

from industrial_edge_lab.edge.store import counts, last_events, open_store

app = FastAPI(title="Industrial Edge AI Lab — Node API", version="0.2.0")


def database_path() -> Path:
    """Résout le fichier SQLite, configurable pour les tests et Docker."""
    return Path(os.getenv("EDGE_DB_FILE", "data/edge-events.sqlite"))


@app.get("/health")
def health() -> dict:
    """Teste la lecture SQLite locale : 200 si accessible, 503 sinon."""
    try:
        conn = open_store(database_path())
        try:
            conn.execute("SELECT 1").fetchone()
        finally:
            conn.close()
        return {"status": "ok", "storage": "sqlite"}
    except OSError as exc:
        raise HTTPException(status_code=503, detail="Stockage indisponible") from exc


@app.get("/stats")
def stats() -> dict:
    """Expose les compteurs locaux, même sans connexion au broker MQTT."""
    conn = open_store(database_path())
    try:
        return counts(conn)
    finally:
        conn.close()


@app.get("/events")
def events(limit: int = Query(default=10, ge=1, le=100)) -> list[dict]:
    """Retourne les derniers événements conservés localement."""
    conn = open_store(database_path())
    try:
        return last_events(conn, limit)
    finally:
        conn.close()
