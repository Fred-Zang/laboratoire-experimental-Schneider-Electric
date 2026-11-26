"""Modèle déterministe de machines virtuelles; aucune connexion OT réelle.

La simulation distingue volontairement la donnée et son transport OPC UA.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

MACHINE_IDS = ("MOTOR-001", "MOTOR-002", "PUMP-003")
FAULT_MODES = ("normal", "overheat", "vibration")


@dataclass(frozen=True)
class MachineSnapshot:
    """Instantané immuable des mesures et de la qualité simulée d’une machine."""

    machine_id: str
    sequence: int
    temperature_c: float
    vibration_mm_s: float
    speed_rpm: float
    motor_running: bool
    quality: str
    timestamp_utc: str
    fault_mode: str


def snapshot(machine_id: str, sequence: int, fault_mode: str = "normal") -> MachineSnapshot:
    """Retourner une mesure reproductible; l'horodatage n'intervient pas dans les calculs."""
    if machine_id not in MACHINE_IDS:
        raise ValueError("machine_id non reconnu")
    if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0:
        raise ValueError("sequence doit être un entier positif ou nul")
    if fault_mode not in FAULT_MODES:
        raise ValueError("fault_mode non reconnu")
    index = MACHINE_IDS.index(machine_id)
    running = (sequence % 31) != 30
    temperature = 47.0 + index * 3.0 + 2.0 * math.sin(sequence / 4.0 + index)
    vibration = 1.2 + index * 0.3 + 0.16 * math.cos(sequence / 3.0 + index)
    if sequence >= 4 and index == 0 and fault_mode == "overheat":
        temperature += 45.0
    if sequence >= 4 and index == 0 and fault_mode == "vibration":
        vibration += 5.5
    return MachineSnapshot(
        machine_id=machine_id,
        sequence=sequence,
        temperature_c=round(temperature, 2),
        vibration_mm_s=round(vibration, 3),
        speed_rpm=round(1460 + index * 60 + 12 * math.sin(sequence / 5), 1) if running else 0.0,
        motor_running=running,
        quality="SIMULATED_GOOD",
        timestamp_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        fault_mode=fault_mode,
    )
