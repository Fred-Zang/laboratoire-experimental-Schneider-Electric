"""Souscrit aux mesures MQTT et archive les diagnostics localement.

IN : broker MQTT, messages JSON sur industrial/v1/+/telemetry, EDGE_NODE_ID.
OUT : logs Edge JSONL, data/edge-events.jsonl et data/edge-events.sqlite.
CLI : python -m industrial_edge_lab.edge.subscriber
Dépendances : paho-mqtt>=2.1 ; processing.py pour classifier les mesures.
Politique : aucun contrôle d'automate industriel ; lecture seule.
"""

from __future__ import annotations

import json
import os
import signal
import sqlite3
import threading
from pathlib import Path

import paho.mqtt.client as mqtt

from industrial_edge_lab.common.logging_setup import configure_logging
from industrial_edge_lab.edge.processing import classify_message
from industrial_edge_lab.edge.store import insert_event, open_store
from industrial_edge_lab.ml.model import predict_or_fallback


def append_event(path: Path, event: dict) -> None:
    """Archive un événement sur une ligne JSON UTF-8 avec flush immédiat."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, ensure_ascii=False) + "\n")
        stream.flush()


def run() -> None:
    """Souscrit au topic industriel et conserve chaque message valide reçu."""
    logger = configure_logging("edge_consumer")
    node = os.getenv("EDGE_NODE_ID", "EDGE-001")
    host = os.getenv("MQTT_HOST", "127.0.0.1")
    port = int(os.getenv("MQTT_PORT", "1883"))
    archive = Path(os.getenv("EDGE_EVENT_FILE", "data/edge-events.jsonl"))
    database = Path(os.getenv("EDGE_DB_FILE", "data/edge-events.sqlite"))
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda _sig, _frame: stop.set())
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"edge-lab-{node}")
    client.reconnect_delay_set(min_delay=1, max_delay=10)

    def on_connect(client, _userdata, _flags, reason_code, _properties):
        """Souscrire aux mesures industrielles après une connexion MQTT réussie."""
        if reason_code.is_failure:
            logger.error("Connexion MQTT refusée : %s", reason_code)
            return
        client.subscribe("industrial/v1/+/telemetry", qos=1)
        logger.info("Connecté au broker et abonné : industrial/v1/+/telemetry")

    def on_message(_client, _userdata, msg):
        """Valider, classifier et persister la télémétrie reçue du broker."""
        try:
            event = classify_message(json.loads(msg.payload.decode("utf-8")))
            event["ml_inference"] = predict_or_fallback(
                os.getenv("EDGE_MODEL_FILE", "data/ml/model-p05.json"),
                event["temperature_c"],
                event["vibration_mm_s"],
            )
            event["edge_node_id"] = node
            event["topic"] = msg.topic
            # La boucle réseau MQTT utilise son propre thread. Une connexion
            # SQLite courte vit entièrement dans le thread du callback.
            # Cela évite de partager une connexion entre threads Python.
            connection = open_store(database)
            try:
                inserted = insert_event(connection, event)
            finally:
                connection.close()
            if not inserted:
                logger.info(
                    "Doublon MQTT ignoré : %s seq=%s", event["machine_id"], event["sequence"]
                )
                return
            append_event(archive, event)
            level = logger.warning if event["anomaly"] else logger.info
            level(
                "RX machine=%s seq=%s statut=%s raisons=%s",
                event["machine_id"],
                event["sequence"],
                event["status"],
                event["reasons"],
            )
        except (ValueError, KeyError, UnicodeDecodeError, TypeError) as exc:
            logger.error("Message MQTT rejeté : %s", exc)
        except (OSError, sqlite3.Error):
            logger.exception("Échec de persistance Edge")

    client.on_connect = on_connect
    client.on_message = on_message
    logger.info("Démarrage noeud %s et archive %s", node, archive)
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
    try:
        while not stop.wait(1):
            pass
    finally:
        client.disconnect()
        client.loop_stop()
        logger.info("Noeud Edge arrêté proprement")


if __name__ == "__main__":
    run()
