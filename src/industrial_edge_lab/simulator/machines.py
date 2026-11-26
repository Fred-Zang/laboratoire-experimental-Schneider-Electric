"""Génère des mesures industrielles synthétiques et des anomalies reproductibles.

IN : identifiant machine, index de mesure, scénario normal|overheat|vibration.
OUT : dictionnaire JSON sérialisable avec timestamp UTC, températures, vibrations.
CLI : python -m industrial_edge_lab.simulator.machines
Dépendances : bibliothèque standard, aucun broker nécessaire.
Conventions : aucune mesure industrielle réelle ; algorithme déterministe pour les tests.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

VALID_FAULTS = {"normal", "overheat", "vibration"}


def generate_measurement(machine_id: str, index: int, fault: str = "normal") -> dict:
    """Crée une mesure stable permettant de rejouer exactement un scénario.

    Args:
        machine_id: Identifiant non vide de l'équipement simulé.
        index: Numéro de la mesure, positif ou nul.
        fault: Scénario de défaut à injecter.
    Returns:
        Mesure structurée, dont les températures sont exprimées en degrés Celsius.
    Raises:
        ValueError: Pour un paramètre hors du domaine autorisé.
    """
    if not machine_id or not machine_id.strip() or index < 0 or fault not in VALID_FAULTS:
        raise ValueError("Paramètre machine_id/index/fault invalide")
    temperature = round(52.0 + (index % 7) * 0.7, 2)
    vibration = round(1.0 + (index % 5) * 0.1, 2)
    if fault == "overheat" and index >= 2:
        temperature = round(91.0 + (index % 3) * 1.5, 2)
    if fault == "vibration" and index >= 2:
        vibration = round(8.5 + (index % 3) * 0.5, 2)
    return {
        "schema_version": 1,
        "machine_id": machine_id,
        "sequence": index,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "temperature_c": temperature,
        "vibration_mm_s": vibration,
        "source": "synthetic",
    }


if __name__ == "__main__":
    print(json.dumps(generate_measurement("MOTOR-001", 3, "overheat"), indent=2))
