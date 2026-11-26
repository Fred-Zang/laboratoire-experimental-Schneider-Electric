"""Vérifie que l'archive JSONL contient un événement de test.

IN : répertoire temporaire, configuration locale synthétique.
OUT : assertion sur un objet JSONL archivé.
CLI : .venv/bin/python -m pytest tests/unit/test_logging.py -v
Dépendances : pytest, bibliothèque standard.
"""

import json
from dataclasses import replace

from industrial_edge_lab.common.config import load_config
from industrial_edge_lab.common.logging_setup import configure_logging


def test_jsonl_archiving(tmp_path) -> None:
    config = replace(load_config(), log_dir=tmp_path, log_level="INFO")
    logger = configure_logging("unit-test", config)
    logger.info("vérification", extra={"correlation_id": "t-42"})
    record = json.loads((tmp_path / "unit-test.jsonl").read_text(encoding="utf-8"))
    assert record["correlation_id"] == "t-42"
    assert record["message"] == "vérification"
