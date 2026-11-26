"""Teste la lecture explicite du fichier .env dans un répertoire isolé.

IN : fichier temporaire fourni par pytest.
OUT : assertions sur valeurs de configuration et erreurs attendues.
CLI : .venv/bin/python -m pytest tests/unit/test_config.py -v
Dépendances : pytest ; aucun service externe.
"""

import pytest

from industrial_edge_lab.common.config import load_config, read_dotenv


def test_dotenv_reader(tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("# exemple\nAPP_ENV=test\nEDGE_NODE_COUNT=2\n", encoding="utf-8")
    assert read_dotenv(env_file)["APP_ENV"] == "test"


def test_invalid_count(tmp_path, monkeypatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("EDGE_NODE_COUNT=0\n", encoding="utf-8")
    monkeypatch.delenv("EDGE_NODE_COUNT", raising=False)
    with pytest.raises(ValueError, match="compris"):
        load_config(env_file)
