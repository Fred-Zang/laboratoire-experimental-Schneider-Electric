"""Pilotage Docker Compose, sans toucher au projet historique."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "laboratoire-edge-ai"
DIRECTORIES = (
    "docker-edge",
    "fleet-control",
    "fleet-edge-1",
    "fleet-edge-2",
    "fleet-edge-3",
    "sync-edge",
    "logs/docker-edge",
    "logs/docker-simulator",
)


def environment(runtime: Path) -> dict[str, str]:
    """Prépare les volumes avec les droits de l'utilisateur Linux courant."""
    for directory in DIRECTORIES:
        (runtime / directory).mkdir(parents=True, exist_ok=True)
    return {
        **os.environ,
        "LAB_RUNTIME_DIR": str(runtime.resolve()),
        "LOCAL_UID": str(os.getuid()),
        "LOCAL_GID": str(os.getgid()),
    }


def command(project: str, *args: str) -> list[str]:
    return ["docker", "compose", "-f", str(ROOT / "compose.yaml"), "-p", project, *args]


def fetch(port: int, endpoint: str):
    with urlopen(f"http://127.0.0.1:{port}{endpoint}", timeout=5) as response:
        return json.load(response)


def wait_for_data(source: str | None = None, timeout: float = 120) -> dict:
    """Attend des événements réels, une anomalie et trois agents inscrits."""
    deadline = time.monotonic() + timeout
    last = "services en démarrage"
    while time.monotonic() < deadline:
        try:
            events = fetch(8002, "/events?limit=100")
            nodes = fetch(8003, "/nodes")
            dashboard = fetch(8008, "/api/snapshot")
            matching = [e for e in events if source is None or e.get("source") == source]
            ids = {e["machine_id"] for e in matching}
            if (
                {"MOTOR-001", "MOTOR-002", "PUMP-003"} <= ids
                and any(e["status"] == "ALERTE" for e in matching)
                and any(
                    e.get("ml_inference", {}).get("model_version")
                    not in (None, "fallback-rules-p01")
                    for e in matching
                )
                and len(nodes) == 3
                and dashboard["status"] == "ok"
                and dashboard["actions_enabled"] is False
            ):
                return {
                    "source": source,
                    "events": len(matching),
                    "machines": sorted(ids),
                    "fleet_nodes": len(nodes),
                    "dashboard": dashboard["status"],
                    "actions_enabled": False,
                    "sample": matching[0],
                }
            last = f"events={len(matching)} machines={ids} nodes={len(nodes)} dashboard={dashboard['status']}"
        except (OSError, ValueError, KeyError) as exc:
            last = str(exc)
        time.sleep(2)
    raise RuntimeError(f"Données attendues indisponibles : {last}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["up", "down", "status", "demo"])
    parser.add_argument("--profile", choices=["mqtt", "opcua"], default="mqtt")
    args = parser.parse_args()
    env = environment(ROOT / "data/runtime")
    if args.action == "demo":
        print(json.dumps(wait_for_data(), indent=2, ensure_ascii=False))
        return 0
    if args.action == "up":
        # Évite que deux producteurs alimentent simultanément le même Edge.
        other = ["opcua-plc", "opcua-gateway"] if args.profile == "mqtt" else ["simulator"]
        subprocess.run(
            command(PROJECT, "--profile", "*", "stop", *other), env=env, cwd=ROOT, check=True
        )
        # Construire une seule fois avant de démarrer les consommateurs de l’image.
        subprocess.run(
            command(PROJECT, "--profile", args.profile, "build", "edge"),
            env=env,
            cwd=ROOT,
            check=True,
        )
        params = ["--profile", args.profile, "up", "-d", "--no-build"]
    else:
        params = ["--profile", "*", "down" if args.action == "down" else "ps"]
    return subprocess.run(command(PROJECT, *params), env=env, cwd=ROOT).returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"[ERREUR] {exc}")
        raise SystemExit(1)
