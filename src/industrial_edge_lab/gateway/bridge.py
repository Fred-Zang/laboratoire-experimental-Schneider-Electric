"""Acquisition OPC UA P10 puis transport MQTT au schéma P01.

Aucune écriture OPC UA, aucune commande de machine, aucun accès OT réel.
Les erreurs de qualité, de valeur et de fraîcheur bloquent la publication.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import os
import signal
from datetime import datetime, timezone
from uuid import uuid4

from industrial_edge_lab.opcua.client import read_snapshot
from industrial_edge_lab.opcua.model import MACHINE_IDS

LOG = logging.getLogger(__name__)
TOPIC_PREFIX = "industrial/v1"


def normalize(
    snapshot: dict, sequence: int, run_id: str, now: datetime | None = None, max_age_s: float = 30.0
) -> dict:
    """Convertir une lecture OPC UA en télémétrie validée P01.

    `sequence` et `run_id` identifient la publication de la passerelle, tandis
    que `opcua_sequence` documente la génération de la source simulée.
    """
    if type(sequence) is not int or sequence < 0 or not run_id:
        raise ValueError("Identifiant de publication invalide")
    machine_id = snapshot.get("machine_id")
    tags = snapshot.get("tags")
    if machine_id not in MACHINE_IDS or not isinstance(tags, dict):
        raise ValueError("Machine ou tags OPC UA invalides")
    if snapshot.get("source") != "OPC_UA_SIMULATED":
        raise ValueError("Source OPC UA non autorisée")
    if tags.get("Quality") != "SIMULATED_GOOD":
        raise ValueError("Qualité OPC UA non valide")
    opcua_sequence = tags.get("Sequence")
    if type(opcua_sequence) is not int or opcua_sequence < 0:
        raise ValueError("Séquence OPC UA invalide")
    values = {}
    for field, tag in (("temperature_c", "TemperatureC"), ("vibration_mm_s", "VibrationMmS")):
        value = tags.get(tag)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"Tag numérique invalide : {tag}")
        values[field] = float(value)
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ValueError("Horloge de référence sans fuseau")
    timestamp = tags.get("TimestampUTC")
    if not isinstance(timestamp, str):
        raise ValueError("Horodatage OPC UA invalide")
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Horodatage OPC UA non analysable") from exc
    if parsed.tzinfo is None:
        raise ValueError("Horodatage OPC UA sans fuseau")
    age = (current - parsed).total_seconds()
    if age < -5 or age > max_age_s:
        raise ValueError(f"Mesure OPC UA périmée ou future : {age:.1f}s")
    return {
        "schema_version": 1,
        "machine_id": machine_id,
        "sequence": sequence,
        "run_id": run_id,
        "timestamp": parsed.isoformat(),
        **values,
        "source": "opcua_p11_simulated",
        "opcua_sequence": opcua_sequence,
        "opcua_quality": tags["Quality"],
        "opcua_fault_mode": tags.get("FaultMode"),
    }


async def collect(url: str, sequence: int, run_id: str) -> list[dict]:
    """Lire en lecture seule les trois machines ; rejeter un cycle incomplet."""
    records = []
    for machine_id in MACHINE_IDS:
        reading = await read_snapshot(url, machine_id)
        records.append(normalize(reading, sequence, run_id))
    return records


async def run(url: str, mqtt_host: str, mqtt_port: int, interval: float) -> None:
    """Publier les snapshots sur Mosquitto avec QoS 1 et reconnexion réseau."""
    import paho.mqtt.client as mqtt

    if not (0.3 <= interval <= 60) or not (1 <= mqtt_port <= 65535):
        raise ValueError("Intervalle ou port invalide")
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2, client_id=f"p11-opcua-bridge-{uuid4().hex[:10]}"
    )
    connected = asyncio.Event()

    def on_connect(_client, _userdata, _flags, reason_code, _properties):
        """Signaler la connexion MQTT à la boucle asyncio de manière thread-safe."""
        if not reason_code.is_failure:
            loop.call_soon_threadsafe(connected.set)
        else:
            LOG.error("Connexion MQTT refusée : %s", reason_code)

    def on_disconnect(_client, _userdata, _flags, _reason_code, _properties):
        """Réinitialiser le signal de connexion depuis le thread MQTT."""
        loop.call_soon_threadsafe(connected.clear)

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.reconnect_delay_set(min_delay=1, max_delay=10)
    run_id = f"p11-{uuid4().hex}"
    sequence = 0
    try:
        # La connexion initiale est retentée ; le client gère ensuite les reconnexions.
        while not stop.is_set():
            try:
                await asyncio.to_thread(client.connect, mqtt_host, mqtt_port, 30)
                break
            except OSError as exc:
                LOG.warning("Broker indisponible : %s", exc)
                try:
                    await asyncio.wait_for(stop.wait(), timeout=2)
                except TimeoutError:
                    continue
        if stop.is_set():
            return
        client.loop_start()
        while not stop.is_set():
            if not connected.is_set():
                LOG.warning("MQTT hors ligne : aucune publication")
            else:
                try:
                    records = await collect(url, sequence, run_id)
                    # La lecture doit réussir pour toutes les machines avant de publier.
                    for item in records:
                        topic = f"{TOPIC_PREFIX}/{item['machine_id']}/telemetry"
                        info = client.publish(topic, json.dumps(item, allow_nan=False), qos=1)
                        if info.rc != mqtt.MQTT_ERR_SUCCESS:
                            raise RuntimeError(f"Publication MQTT échouée : {info.rc}")
                        await asyncio.to_thread(info.wait_for_publish, 5)
                        if not info.is_published():
                            raise RuntimeError("ACK MQTT non reçu")
                        LOG.info("PUB %s seq=%s T=%.2f", topic, sequence, item["temperature_c"])
                    sequence += 1
                except (OSError, ValueError, RuntimeError, TimeoutError) as exc:
                    LOG.warning("Cycle ignoré ou partiel : %s", exc)
            try:
                await asyncio.wait_for(stop.wait(), timeout=interval)
            except TimeoutError:
                pass
    finally:
        client.disconnect()
        client.loop_stop()
        LOG.info("Passerelle arrêtée")


def main() -> None:
    """Démarrer la passerelle avec des paramètres réseau explicites."""
    parser = argparse.ArgumentParser(description="P11 : lecture OPC UA vers MQTT")
    parser.add_argument(
        "--url", default=os.getenv("P11_OPCUA_URL", "opc.tcp://127.0.0.1:4840/edge-ai-lab/p10/")
    )
    parser.add_argument("--mqtt-host", default=os.getenv("MQTT_HOST", "127.0.0.1"))
    parser.add_argument("--mqtt-port", type=int, default=int(os.getenv("MQTT_PORT", "1883")))
    parser.add_argument("--interval", type=float, default=2.5)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(run(args.url, args.mqtt_host, args.mqtt_port, args.interval))


if __name__ == "__main__":
    main()
