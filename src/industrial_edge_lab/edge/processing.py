"""Valide et classe les messages télémétriques reçus par un runtime Edge.

IN : payload dict JSON contenant schema_version, machine_id, sequence, mesures.
OUT : événement enrichi avec anomalie, motifs et niveau de sévérité.
CLI : python -m industrial_edge_lab.edge.processing
Dépendances : bibliothèque standard uniquement ; aucune connexion au broker.
"""

from __future__ import annotations

import json
import math


def classify_message(payload: dict) -> dict:
    """Vérifie la structure puis détecte des dépassements de seuil locaux.

    Args:
        payload: Mesure industrielle au schéma télémétrique P01.
    Returns:
        Copie de la mesure avec champs anomaly, reasons et status.
    Raises:
        ValueError: Schéma invalide, données non finies ou séquence négative.
    """
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValueError("Version de schéma inconnue")
    machine_id = payload.get("machine_id")
    sequence = payload.get("sequence")
    if not isinstance(machine_id, str) or not machine_id.strip():
        raise ValueError("Identifiant machine invalide")
    if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0:
        raise ValueError("Séquence invalide")
    values = {}
    for name in ("temperature_c", "vibration_mm_s"):
        val = payload.get(name)
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
            raise ValueError(f"Valeur numérique invalide : {name}")
        values[name] = float(val)
    reasons = []
    if values["temperature_c"] > 80.0:
        reasons.append("OVERHEAT")
    if values["vibration_mm_s"] > 7.0:
        reasons.append("HIGH_VIBRATION")
    return {
        **payload,
        "anomaly": bool(reasons),
        "reasons": reasons,
        "status": "ALERTE" if reasons else "NORMAL",
    }


if __name__ == "__main__":
    from industrial_edge_lab.simulator.machines import generate_measurement

    print(
        json.dumps(
            classify_message(generate_measurement("MOTOR-001", 3, "overheat")),
            indent=2,
            ensure_ascii=False,
        )
    )
