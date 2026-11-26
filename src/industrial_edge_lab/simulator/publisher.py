"""Publie les mesures synthétiques via MQTT avec reprise sur déconnexion.

IN : MQTT_HOST, MQTT_PORT, SIM_MACHINE_IDS, SIM_FAULT_MODE, SIM_INTERVAL_SECONDS.
OUT : messages MQTT qos=1 sur industrial/v1/<machine_id>/telemetry et logs JSONL.
CLI : python -m industrial_edge_lab.simulator.publisher
Dépendances : paho-mqtt>=2.1, package industrial_edge_lab.
Arrêt : Ctrl+C ou signal Docker ; le terminal parent reste ouvert.
"""

from __future__ import annotations

import json
import os
import signal
import threading
from uuid import uuid4

import paho.mqtt.client as mqtt

from industrial_edge_lab.common.logging_setup import configure_logging
from industrial_edge_lab.simulator.machines import VALID_FAULTS, generate_measurement


def run() -> None:
    """Démarre un producteur MQTT et publie les capteurs jusqu'à arrêt demandé."""
    logger = configure_logging("simulator")
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda _sig, _frame: stop.set())
    host = os.getenv("MQTT_HOST", "127.0.0.1")
    port = int(os.getenv("MQTT_PORT", "1883"))
    machines = [
        x.strip()
        for x in os.getenv("SIM_MACHINE_IDS", "MOTOR-001,MOTOR-002,PUMP-003").split(",")
        if x.strip()
    ]
    interval = max(0.2, float(os.getenv("SIM_INTERVAL_SECONDS", "2")))
    fault = os.getenv("SIM_FAULT_MODE", "overheat").strip().lower()
    if not machines or fault not in VALID_FAULTS:
        raise ValueError("SIM_MACHINE_IDS ou SIM_FAULT_MODE invalide")
    run_id = uuid4().hex
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="edge-lab-simulator")
    client.reconnect_delay_set(min_delay=1, max_delay=10)
    connected = threading.Event()

    def on_connect(_client, _userdata, _flags, reason_code, _properties):
        """Autoriser la publication uniquement après une connexion MQTT réussie."""
        if not reason_code.is_failure:
            connected.set()
            logger.info("MQTT connecté à %s:%s", host, port)
        else:
            connected.clear()
            logger.error("MQTT connexion refusée : %s", reason_code)

    def on_disconnect(_client, _userdata, _flags, _reason_code, _properties):
        """Suspendre la publication en attendant la reconnexion automatique."""
        connected.clear()
        logger.warning("MQTT déconnecté ; tentative de reconnexion automatique")

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    logger.info("Démarrage simulateur : machines=%s fault=%s", machines, fault)
    while not stop.is_set():
        try:
            client.connect(host, port, keepalive=30)
            break
        except OSError as exc:
            logger.warning("Broker indisponible : %s", exc)
            stop.wait(2)
    if stop.is_set():
        logger.info("Arrêt propre avant connexion")
        return
    client.loop_start()
    count = 0
    try:
        while not stop.is_set():
            if connected.is_set():
                for machine_id in machines:
                    measure = generate_measurement(machine_id, count, fault)
                    measure["run_id"] = run_id
                    topic = f"industrial/v1/{machine_id}/telemetry"
                    result = client.publish(topic, json.dumps(measure), qos=1)
                    if result.rc == mqtt.MQTT_ERR_SUCCESS:
                        logger.info(
                            "PUB %s #%d T=%.1f°C vib=%.1f",
                            machine_id,
                            count,
                            measure["temperature_c"],
                            measure["vibration_mm_s"],
                        )
                    else:
                        logger.warning("Publication non confirmée (%s) : %s", result.rc, topic)
                count += 1
            else:
                logger.warning("Broker non connecté ; cycle de publication suspendu")
            stop.wait(interval)
    finally:
        client.disconnect()
        client.loop_stop()
        logger.info("Simulation arrêtée après %d cycles", count)


if __name__ == "__main__":
    run()
