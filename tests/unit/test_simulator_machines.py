"""Tests hors réseau du simulateur P01."""

import pytest

from industrial_edge_lab.simulator.machines import generate_measurement


def test_normal_measurement():
    measure = generate_measurement("MOTOR-001", 1)
    assert measure["temperature_c"] < 80
    assert measure["source"] == "synthetic"


def test_heat_fault_after_initial_cycles():
    assert generate_measurement("MOTOR-001", 1, "overheat")["temperature_c"] < 80
    assert generate_measurement("MOTOR-001", 3, "overheat")["temperature_c"] > 80


def test_invalid_fault():
    with pytest.raises(ValueError):
        generate_measurement("MOTOR-001", 0, "unknown")
