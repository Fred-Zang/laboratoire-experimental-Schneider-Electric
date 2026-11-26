"""Serveur OPC UA de démonstration, sans commande d'actionneur ni write utilisateur.

CLI : python -m industrial_edge_lab.opcua.server --host 127.0.0.1 --port 4840
Les valeurs sont générées en mémoire et ne proviennent d'aucun automate Schneider.
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from industrial_edge_lab.opcua.model import FAULT_MODES, MACHINE_IDS, snapshot

NAMESPACE = "urn:industrial-edge-ai-lab:p10:virtual-plc"
OBJECT_NAME = "VirtualPLC"
VARIABLE_NAMES = (
    "Sequence",
    "TemperatureC",
    "VibrationMmS",
    "SpeedRPM",
    "MotorRunning",
    "Quality",
    "TimestampUTC",
    "FaultMode",
)
LOG = logging.getLogger(__name__)


def initial_values(machine_id: str, sequence: int, mode: str) -> dict[str, object]:
    """Isoler le mapping métier → OPC UA pour faciliter la validation des types."""
    point = snapshot(machine_id, sequence, mode)
    return {
        "Sequence": point.sequence,
        "TemperatureC": point.temperature_c,
        "VibrationMmS": point.vibration_mm_s,
        "SpeedRPM": point.speed_rpm,
        "MotorRunning": point.motor_running,
        "Quality": point.quality,
        "TimestampUTC": point.timestamp_utc,
        "FaultMode": point.fault_mode,
    }


async def serve(
    host: str = "127.0.0.1", port: int = 4840, interval: float = 2.0, mode: str = "normal"
) -> None:
    """Exposer les machines en lecture seule; seule la boucle serveur met à jour les tags."""
    if mode not in FAULT_MODES:
        raise ValueError("Mode invalide : normal, overheat, vibration")
    if not 1 <= port <= 65535 or not 0.1 <= interval <= 60:
        raise ValueError("Port ou intervalle hors limites")
    try:
        from asyncua import Server
    except ImportError as exc:
        raise RuntimeError("Bibliothèque absente : bash run_p10.sh bootstrap") from exc

    server = Server()
    await server.init()
    server.set_endpoint(f"opc.tcp://{host}:{port}/edge-ai-lab/p10/")
    server.set_server_name("Industrial Edge AI Lab - Virtual PLC P10")
    ns = await server.register_namespace(NAMESPACE)
    root = await server.nodes.objects.add_object(ns, OBJECT_NAME)
    nodes = {}
    for machine_id in MACHINE_IDS:
        device = await root.add_object(ns, machine_id)
        variables = {}
        for key, value in initial_values(machine_id, 0, mode).items():
            # Ne jamais appeler set_writable : les clients OPC UA restent en lecture seule.
            variables[key] = await device.add_variable(ns, key, value)
        nodes[machine_id] = variables

    LOG.info("Démarrage OPC UA : %s:%s (machines=%s, mode=%s)", host, port, len(MACHINE_IDS), mode)
    async with server:
        sequence = 0
        while True:
            for machine_id in MACHINE_IDS:
                for key, value in initial_values(machine_id, sequence, mode).items():
                    await nodes[machine_id][key].write_value(value)
            await asyncio.sleep(interval)
            sequence += 1


def main() -> None:
    """Valider les paramètres avant d'ouvrir le port OPC UA."""
    parser = argparse.ArgumentParser(description="Automate OPC UA virtuel P10 (lecture seule)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4840)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--mode", choices=FAULT_MODES, default="normal")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        asyncio.run(serve(args.host, args.port, args.interval, args.mode))
    except KeyboardInterrupt:
        LOG.info("Serveur OPC UA arrêté proprement")


if __name__ == "__main__":
    main()
