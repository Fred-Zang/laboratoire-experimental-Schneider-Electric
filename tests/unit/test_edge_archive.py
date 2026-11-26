"""Vérifie l'archivage JSONL Edge sans démarrer le broker."""

import json

from industrial_edge_lab.edge.subscriber import append_event


def test_archive(tmp_path):
    path = tmp_path / "nested" / "edge.jsonl"
    append_event(path, {"machine_id": "MOTOR-001", "anomaly": False})
    assert json.loads(path.read_text(encoding="utf-8").strip())["machine_id"] == "MOTOR-001"
