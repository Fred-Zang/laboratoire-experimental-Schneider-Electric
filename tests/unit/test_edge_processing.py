"""Tests de la validation et classification des messages Edge."""

import pytest

from industrial_edge_lab.edge.processing import classify_message
from industrial_edge_lab.simulator.machines import generate_measurement


def test_normal():
    result = classify_message(generate_measurement("MOTOR-001", 1))
    assert result["status"] == "NORMAL"
    assert result["reasons"] == []


def test_overheat_alert():
    result = classify_message(generate_measurement("MOTOR-001", 3, "overheat"))
    assert result["anomaly"] is True
    assert "OVERHEAT" in result["reasons"]


def test_vibration_alert():
    result = classify_message(generate_measurement("MOTOR-001", 3, "vibration"))
    assert "HIGH_VIBRATION" in result["reasons"]


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True, "90"])
def test_invalid_numeric(bad):
    measure = generate_measurement("MOTOR-001", 1)
    measure["temperature_c"] = bad
    with pytest.raises(ValueError):
        classify_message(measure)


def test_invalid_sequence():
    measure = generate_measurement("MOTOR-001", 1)
    measure["sequence"] = -1
    with pytest.raises(ValueError):
        classify_message(measure)
