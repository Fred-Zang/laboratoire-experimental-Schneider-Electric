"""API HTTP locale du Control Plane P03.

CLI: uvicorn industrial_edge_lab.control_plane.api:app --host 127.0.0.1 --port 8003
Dépendances: FastAPI, sqlite3. IN: JSON REST de configuration et heartbeats.
OUT: JSON inventaire, versions, audit. Aucun déploiement réel dans P03.
IMPORTANT: sans authentification ; service lié à 127.0.0.1 sur l'hôte uniquement.
"""

from __future__ import annotations

import hmac
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from industrial_edge_lab.control_plane.deployments import (
    advance,
    finish,
    get_release,
    get_rollout,
    publish,
    report,
    start_rollout,
)
from industrial_edge_lab.control_plane.registry import (
    audit_events,
    connect,
    get_node,
    heartbeat,
    list_nodes,
    register,
    set_desired,
)
from industrial_edge_lab.sync.inbox import ids as sync_ids
from industrial_edge_lab.sync.inbox import ingest as sync_ingest

app = FastAPI(title="Industrial Edge AI Lab — Fleet Control Plane", version="0.4.0")


class RegisterRequest(BaseModel):
    """Annonce initiale du matériel simulé."""

    node_id: str = Field(min_length=3, max_length=64)
    platform: str = Field(default="linux-amd64-simulated", max_length=80)


class HeartbeatRequest(BaseModel):
    """Mesure d'état réellement déclarée par un agent Edge."""

    actual_version: str = Field(min_length=1, max_length=64)
    sequence: int = Field(ge=0)


class DesiredRequest(BaseModel):
    """Déclaration d'un état désiré, sans exécuter de binaire."""

    version: str = Field(min_length=1, max_length=64)


@contextmanager
def database():
    """Crée une connexion par requête puis la ferme systématiquement."""
    path = Path(os.getenv("FLEET_DB_FILE", "data/fleet.sqlite"))
    db = connect(path)
    try:
        yield db
    finally:
        db.close()


def safely(call):
    """Convertit les erreurs métiers en erreurs HTTP explicites."""
    try:
        with database() as db:
            return call(db)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Nœud inconnu : {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail="Registre temporairement indisponible") from exc


@app.get("/health")
def health_check():
    """Expose l'état HTTP du service et valide l'accès SQLite."""
    safely(lambda db: db.execute("SELECT 1").fetchone())
    return {"status": "ok", "component": "control-plane"}


@app.get("/nodes")
def nodes():
    """Liste les nœuds et la convergence vers leur état désiré."""
    return safely(list_nodes)


@app.get("/nodes/{node_id}")
def node(node_id: str):
    """Retourne l'état observé d'un équipement Edge simulé."""
    return safely(lambda db: get_node(db, node_id))


@app.post("/nodes/register")
def node_register(payload: RegisterRequest):
    """Inscrit de manière idempotente un équipement simulé."""
    return safely(lambda db: register(db, payload.node_id, payload.platform))


@app.post("/nodes/{node_id}/heartbeat")
def node_heartbeat(node_id: str, payload: HeartbeatRequest):
    """Accepte un heartbeat monotone et actualise la version observée."""
    return safely(lambda db: heartbeat(db, node_id, payload.actual_version, payload.sequence))


@app.put("/nodes/{node_id}/desired")
def node_desired(node_id: str, payload: DesiredRequest):
    """Change uniquement l'état désiré, et non un logiciel industriel réel."""
    return safely(lambda db: set_desired(db, node_id, payload.version))


@app.get("/audit")
def audit(limit: int = 30):
    """Liste les changements de configuration déclarés dans l'API."""
    return safely(lambda db: audit_events(db, limit))


class ReleaseRequest(BaseModel):
    """Release de démonstration : artefact JSON, aucun programme exécutable."""

    version: str = Field(min_length=1, max_length=64)
    healthy: bool = True


class RolloutRequest(BaseModel):
    """Liste ordonnée des nœuds : premier = Canary, autres = seconde vague."""

    version: str = Field(min_length=1, max_length=64)
    node_ids: list[str] = Field(min_length=1, max_length=20)


class DeploymentReport(BaseModel):
    """Compte rendu émis par un agent après contrôle d'intégrité et de santé."""

    node_id: str
    version: str
    status: str
    detail: str = ""


@app.post("/releases")
def api_release(payload: ReleaseRequest):
    """Publie un artefact de release immuable (simulé, JSON uniquement)."""
    return safely(lambda db: publish(db, payload.version, payload.healthy))


@app.get("/releases/{version}")
def api_get_release(version: str):
    """Expose le contenu versionné accompagné de son checksum SHA-256."""
    return safely(lambda db: get_release(db, version))


@app.post("/rollouts")
def api_start_rollout(payload: RolloutRequest):
    """Cible seulement le Canary au démarrage; les autres nœuds attendent."""
    return safely(lambda db: start_rollout(db, payload.version, payload.node_ids))


@app.get("/rollouts/{rollout_id}")
def api_get_rollout(rollout_id: int):
    """Expose les étapes et les statuts de chaque nœud."""
    return safely(lambda db: get_rollout(db, rollout_id))


@app.post("/rollouts/{rollout_id}/advance")
def api_advance_rollout(rollout_id: int):
    """Autorise la vague générale après succès confirmé du Canary."""
    return safely(lambda db: advance(db, rollout_id))


@app.post("/rollouts/{rollout_id}/finish")
def api_finish_rollout(rollout_id: int):
    """Marque completed uniquement après confirmation de chaque nœud."""
    return safely(lambda db: finish(db, rollout_id))


@app.post("/deployments/report")
def api_deployment_report(payload: DeploymentReport):
    """Consigne healthy ou rolled_back et arrête une campagne en échec."""
    return safely(
        lambda db: report(db, payload.node_id, payload.version, payload.status, payload.detail)
    )


# Le jeton constant est destiné au réseau privé du laboratoire, pas à la production.
class SyncRequest(BaseModel):
    """Événement JSON borné pour la boîte de réception centrale."""

    event_id: str = Field(min_length=3, max_length=80)
    node_id: str = Field(min_length=3, max_length=80)
    payload: dict


def verify_sync_token(token: str | None) -> None:
    """Rejette les appels sans jeton de démonstration, sans tracer la valeur."""
    expected = os.getenv("SYNC_SHARED_TOKEN", "demo-local-p07-only")
    if not token or not hmac.compare_digest(token, expected):
        raise HTTPException(status_code=401, detail="Accès non autorisé")


@app.post("/sync/events")
def sync_events(payload: SyncRequest, x_lab_token: str | None = Header(default=None)):
    """Retourne un ACK stable, y compris lors de retransmissions."""
    verify_sync_token(x_lab_token)
    return safely(lambda db: sync_ingest(db, payload.event_id, payload.node_id, payload.payload))


@app.get("/sync/events")
def sync_events_list(x_lab_token: str | None = Header(default=None)):
    """Expose les identifiants reçus pour vérifier le scénario de reprise."""
    verify_sync_token(x_lab_token)
    return safely(sync_ids)
