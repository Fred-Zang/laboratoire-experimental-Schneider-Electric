"""Worker P07 : outbox SQLite vers HTTP Control Plane; retry borné.

CLI: python -m industrial_edge_lab.sync.worker
IN: SYNC_DB_FILE, FLEET_URL, SYNC_SHARED_TOKEN ; OUT: acked SQLite, logs console.
Le worker ne lit jamais Docker.sock et n'exécute aucune commande distante.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

from industrial_edge_lab.common.http import open_http
from industrial_edge_lab.sync.outbox import acknowledge, attempted, connect, pending, stats


def send_one(url: str, token: str, event: dict, timeout: float = 3.0) -> bool:
    """Un événement a toujours le même event_id lors des retransmissions."""
    data = json.dumps(
        {"event_id": event["event_id"], "node_id": event["node_id"], "payload": event["payload"]}
    ).encode()
    request = urllib.request.Request(
        url.rstrip("/") + "/sync/events",
        data=data,
        headers={"Content-Type": "application/json", "X-Lab-Token": token},
        method="POST",
    )
    try:
        with open_http(request, timeout=timeout) as response:
            ack = json.loads(response.read())
            return (
                response.status == 200
                and ack.get("accepted") is True
                and (ack.get("event_id") == event["event_id"])
            )
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return False


def flush_once(path: str, url: str, token: str) -> dict:
    """Compte les tentatives et n'acquitte qu'après confirmation valide."""
    with connect(path) as db:
        for event in pending(db, limit=30):
            attempted(db, event["event_id"])
            if send_one(url, token, event):
                acknowledge(db, event["event_id"])
        return stats(db)


def main() -> None:
    """Boucle à backoff plafonné, redémarrable sans perte d'information."""
    path = os.getenv("SYNC_DB_FILE", "/app/data/outbox.sqlite")
    url = os.getenv("FLEET_URL", "http://control-plane:8000")
    token = os.getenv("SYNC_SHARED_TOKEN", "demo-local-p07-only")
    wait = 1.0
    while True:
        result = flush_once(path, url, token)
        print(
            f"P07 sync total={result['total']} pending={result['pending']} "
            f"acked={result['acked']} attempts={result['attempts']}",
            flush=True,
        )
        wait = min(wait * 2, 10.0) if result["pending"] else 2.0
        time.sleep(wait)


if __name__ == "__main__":
    main()
