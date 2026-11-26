"""Régression SQLite/MQTT : stockage ouvert dans le thread utilisateur.

IN : base temporaire et événements synthétiques ; OUT : deux insertions persistées
     et une tentative de doublon ignorée, sans ProgrammingError.
CLI : python -m pytest -q tests/unit/test_sqlite_threading.py
Dépendances : Python standard, pytest ; aucune connexion Docker nécessaire.
"""

from concurrent.futures import ThreadPoolExecutor

from industrial_edge_lab.edge.store import counts, insert_event, open_store


def test_sqlite_connection_lifetime_within_worker_thread(tmp_path):
    """Vérifie le motif du callback MQTT avec des connexions indépendantes."""
    db_path = tmp_path / "threaded.sqlite"

    def persist(sequence: int) -> bool:
        # Simule le callback Paho exécuté dans son thread réseau.
        connection = open_store(db_path)
        try:
            event = {
                "edge_node_id": "EDGE-001",
                "machine_id": "MOTOR-001",
                "run_id": "test-p02-fix",
                "sequence": sequence,
                "status": "NORMAL",
                "anomaly": False,
            }
            return insert_event(connection, event)
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=1) as executor:
        assert executor.submit(persist, 1).result() is True
        assert executor.submit(persist, 1).result() is False
        assert executor.submit(persist, 2).result() is True

    # La lecture depuis le thread principal emploie une autre connexion.
    connection = open_store(db_path)
    try:
        assert counts(connection)["total"] == 2
    finally:
        connection.close()
