"""Tests unitaires sans réseau de la règle thermique du P00.

IN : fonctions publiques du module measurements.
OUT : assertions pytest, succès ou rapport d'échec.
CLI : .venv/bin/python -m pytest tests/unit -v
Dépendances : pytest (extra dev).
"""

import pytest

from industrial_edge_lab.common.measurements import analyze_temperature


def test_anomaly_detected() -> None:
    result = analyze_temperature("MOTOR-001", 92.0)
    assert result["anomaly"] is True
    assert result["status"] == "ALERTE"


def test_equal_to_threshold_is_normal() -> None:
    result = analyze_temperature("MOTOR-001", 80.0)
    assert result["anomaly"] is False


def test_reject_invalid_measurement() -> None:
    with pytest.raises(ValueError, match="finis"):
        analyze_temperature("MOTOR-001", float("nan"))
