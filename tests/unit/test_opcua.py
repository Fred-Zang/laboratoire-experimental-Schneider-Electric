"""Contrats P10 isolés : aucune dépendance réseau ou asyncua pour les tests unitaires."""

import pytest

from industrial_edge_lab.opcua.model import MACHINE_IDS, snapshot
from industrial_edge_lab.opcua.server import VARIABLE_NAMES, initial_values


def test_machine_snapshots_deterministic():
    one = snapshot("MOTOR-001", 10, "normal")
    again = snapshot("MOTOR-001", 10, "normal")
    assert one.temperature_c == again.temperature_c
    assert one.vibration_mm_s == again.vibration_mm_s
    assert len(MACHINE_IDS) == 3
    assert one.quality == "SIMULATED_GOOD"


def test_fault_transition_and_no_actuation_tag():
    before = initial_values("MOTOR-001", 2, "overheat")
    after = initial_values("MOTOR-001", 5, "overheat")
    assert after["TemperatureC"] > 80
    assert before["TemperatureC"] < 80
    assert set(after) == set(VARIABLE_NAMES)
    assert not any("command" in key.lower() for key in VARIABLE_NAMES)


def test_vibration_fault_and_stopped_motor():
    fault = snapshot("MOTOR-001", 6, "vibration")
    stopped = snapshot("PUMP-003", 30)
    assert fault.vibration_mm_s > 4
    assert stopped.speed_rpm == 0
    assert stopped.motor_running is False


@pytest.mark.parametrize(
    "machine,sequence,mode",
    [
        ("UNKNOWN", 1, "normal"),
        ("MOTOR-001", -1, "normal"),
        ("MOTOR-001", True, "normal"),
        ("MOTOR-001", 1, "invalid"),
    ],
)
def test_invalid_input_rejected(machine, sequence, mode):
    with pytest.raises(ValueError):
        snapshot(machine, sequence, mode)
