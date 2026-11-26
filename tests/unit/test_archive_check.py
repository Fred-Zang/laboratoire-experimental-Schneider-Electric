"""Tests des contrôles d'archive P01, exécutables via pytest."""

import json

import pytest

from industrial_edge_lab.common.archive_check import ArchiveInvalid, event_count, main


def test_absent_before_start(tmp_path):
    """Une archive absente avant démarrage donne un état initial nul."""
    assert event_count(tmp_path / "absent.jsonl", allow_missing=True) == 0
    assert main(["check", str(tmp_path / "absent.jsonl"), "0"]) == 2


def test_valid_archive(tmp_path):
    """Le compteur reconnaît un événement réel et une nouvelle mesure."""
    path = tmp_path / "events.jsonl"
    path.write_text(
        json.dumps({"machine_id": "MOTOR-001", "sequence": 1, "status": "ALERTE"}) + "\n"
    )
    assert event_count(path) == 1
    assert main(["check", str(path), "0"]) == 0
    assert main(["check", str(path), "1"]) == 1


def test_invalid_json_is_rejected(tmp_path):
    """Un fichier présent mais illisible ne peut plus produire un faux PASS."""
    path = tmp_path / "events.jsonl"
    path.write_text("{invalid-json}\n")
    with pytest.raises(ArchiveInvalid):
        event_count(path)
    assert main(["check", str(path), "0"]) == 2


def test_invalid_schema_is_rejected(tmp_path):
    """Une ligne JSON ne compte pas si elle ne contient pas les champs requis."""
    path = tmp_path / "events.jsonl"
    path.write_text('{"message": "ok"}\n')
    with pytest.raises(ArchiveInvalid):
        event_count(path)
