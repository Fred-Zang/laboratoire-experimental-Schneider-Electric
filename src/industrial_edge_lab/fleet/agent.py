"""Agent Edge simulé de réconciliation en sortie HTTPS/HTTP local (laboratoire).

CLI: python -m industrial_edge_lab.fleet.agent
Dépendances: stdlib urllib/json. IN: FLEET_URL, EDGE_NODE_ID, AGENT_STATE_FILE.
OUT: heartbeats vers le Control Plane, état JSON durable et logs dans stdout.
P04 vérifie et installe uniquement des manifestes JSON; aucun binaire exécuté.
"""

from __future__ import annotations

import json
import logging
import os
import signal
import threading
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request

from industrial_edge_lab.common.http import open_http
from industrial_edge_lab.fleet.ota import install_release

LOGGER = logging.getLogger("edge_lab.fleet_agent")


def request_json(base: str, route: str, method: str = "GET", payload: dict | None = None) -> dict:
    """Échange un JSON avec l'API centrale en appliquant un timeout réseau."""
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(base.rstrip("/") + route, data=data, method=method)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    with open_http(request, timeout=3) as response:
        return json.load(response)


def load_state(path: Path) -> dict:
    """Charge l'état local durable ou initialise une version symbolique."""
    if not path.exists():
        return {"actual_version": "v0.2.0", "sequence": 0}
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state.get("sequence"), int) or not isinstance(
        state.get("actual_version"), str
    ):
        raise ValueError("État local invalide")
    return state


def save_state(path: Path, state: dict) -> None:
    """Sauvegarde l'état de façon atomique pour résister aux redémarrages."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temporary.replace(path)


def reconcile_step(
    base: str, node_id: str, state: dict, auto_apply: bool = True, transport=request_json
) -> dict:
    """Effectue un cycle : inscription, heartbeat, comparaison et simulation.

    Args:
        base: URL réseau du Control Plane.
        node_id: identifiant stable de l'Edge simulé.
        state: état mutable du nœud avec sequence et actual_version.
        auto_apply: autorise la réconciliation SYMBOLIQUE uniquement.
        transport: client HTTP injectable pour tests et Spyder.
    Returns:
        État enrichi, contenant la dernière décision de réconciliation.
    """
    transport(base, "/nodes/register", "POST", {"node_id": node_id})
    state["sequence"] += 1
    remote = transport(
        base,
        f"/nodes/{node_id}/heartbeat",
        "POST",
        {"actual_version": state["actual_version"], "sequence": state["sequence"]},
    )
    desired = remote["desired_version"]
    if desired != state["actual_version"] and auto_apply:
        LOGGER.info(
            "SIMULATION réconciliation %s: %s -> %s", node_id, state["actual_version"], desired
        )
        state["actual_version"] = desired
        state["decision"] = "simulated_apply"
        state["sequence"] += 1
        transport(
            base,
            f"/nodes/{node_id}/heartbeat",
            "POST",
            {"actual_version": desired, "sequence": state["sequence"]},
        )
    else:
        state["decision"] = "already_converged" if desired == state["actual_version"] else "pending"
    return state


def main() -> None:
    """Exécute en continu un agent simulé, sans commande destructive sur l'hôte."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
    )
    base = os.getenv("FLEET_URL", "http://127.0.0.1:8003")
    node_id = os.getenv("EDGE_NODE_ID", "EDGE-001")
    path = Path(os.getenv("AGENT_STATE_FILE", "data/fleet-agent-state.json"))
    interval = max(1.0, float(os.getenv("FLEET_HEARTBEAT_SECONDS", "3")))
    state = load_state(path)
    artifact_path = path.with_name("active-release.json")
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda _sig, _frame: stop.set())
    LOGGER.info("Démarrage %s: %s, Control Plane=%s", node_id, path, base)
    while not stop.is_set():
        try:
            # P04 désactive l'application symbolique de P03 : seule la release vérifiée
            # peut changer la version locale et chaque résultat est signalé au serveur.
            reconcile_step(base, node_id, state, auto_apply=False)
            remote = request_json(base, f"/nodes/{node_id}")
            desired = remote["desired_version"]
            if desired != state["actual_version"] and desired != state.get("failed_version"):
                try:
                    release = request_json(base, f"/releases/{desired}")
                except HTTPError as exc:
                    if exc.code != 404:
                        raise
                    LOGGER.info("Pas de release P04 pour %s, aucune installation", desired)
                else:
                    outcome = install_release(release, artifact_path, state["actual_version"])
                    if outcome["status"] == "healthy":
                        state["actual_version"] = desired
                        state.pop("failed_version", None)
                        state["sequence"] += 1
                        request_json(
                            base,
                            f"/nodes/{node_id}/heartbeat",
                            "POST",
                            {"actual_version": desired, "sequence": state["sequence"]},
                        )
                    else:
                        state["failed_version"] = desired
                    request_json(
                        base,
                        "/deployments/report",
                        "POST",
                        {
                            "node_id": node_id,
                            "version": desired,
                            "status": outcome["status"],
                            "detail": outcome["reason"],
                        },
                    )
                    LOGGER.info("OTA simulée %s: version=%s résultat=%s", node_id, desired, outcome)
            # Le verrou d'échec est levé lorsqu'une autre cible est définie.
            if desired == state["actual_version"]:
                state.pop("failed_version", None)
            save_state(path, state)
            LOGGER.info(
                "heartbeat %s seq=%d actual=%s decision=%s",
                node_id,
                state["sequence"],
                state["actual_version"],
                state["decision"],
            )
        except (HTTPError, URLError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            LOGGER.warning("Control Plane indisponible/état invalide : %s", exc)
        stop.wait(interval)
    LOGGER.info("Agent %s arrêté sans fermer le terminal parent", node_id)


if __name__ == "__main__":
    main()
