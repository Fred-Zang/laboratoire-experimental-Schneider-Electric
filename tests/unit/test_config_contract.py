"""Contrats de configuration : priorité, chemins et erreurs explicites."""

import pytest

from industrial_edge_lab.common.config import load_config, read_dotenv, resolve_directory


def test_environment_overrides_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("EDGE_NODE_COUNT=2\n", encoding="utf-8")
    monkeypatch.setenv("EDGE_NODE_COUNT", "4")
    assert load_config(env_file).edge_node_count == 4


@pytest.mark.parametrize("line", ["invalid", "bad-key=value"])
def test_malformed_configuration(tmp_path, line):
    env_file = tmp_path / ".env"
    env_file.write_text(line, encoding="utf-8")
    with pytest.raises(ValueError):
        read_dotenv(env_file)


def test_relative_directory_is_resolved(tmp_path):
    assert resolve_directory(tmp_path, "data") == tmp_path / "data"


def test_invalid_log_level(tmp_path, monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "INVALID")
    with pytest.raises(ValueError, match="LOG_LEVEL"):
        load_config(tmp_path / "absent.env")
