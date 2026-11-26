"""Calcule une mesure thermique déterministe pour les premiers tests et Spyder.

IN : identifiant machine, température en degrés Celsius, seuil facultatif.
OUT : dictionnaire inspectable (machine, température, seuil, anomalie, état).
CLI : python -m industrial_edge_lab.common.measurements
Dépendances : bibliothèque standard ; aucun capteur ni modèle requis.
Effets : aucun, hormis l'affichage du résultat en exécution directe.
"""

from __future__ import annotations

from math import isfinite


def analyze_temperature(machine_id: str, temperature_c: float, threshold_c: float = 80.0) -> dict:
    """Classe un échantillon simple, sans confondre règle de test et modèle IA.

    Args:
        machine_id: Identifiant non vide d'une machine simulée.
        temperature_c: Température en degrés Celsius, valeur finie.
        threshold_c: Seuil strict de déclenchement, valeur finie.
    Returns:
        Dictionnaire de diagnostic déterministe pour inspection dans Spyder.
    Raises:
        ValueError: Identifiant vide ou température/seuil non finis.
    """
    if not machine_id.strip():
        raise ValueError("machine_id doit être non vide")
    if not isfinite(temperature_c) or not isfinite(threshold_c):
        raise ValueError("La température et le seuil doivent être finis")
    anomaly = temperature_c > threshold_c
    return {
        "machine_id": machine_id,
        "temperature_c": temperature_c,
        "threshold_c": threshold_c,
        "anomaly": anomaly,
        "status": "ALERTE" if anomaly else "NORMAL",
    }


if __name__ == "__main__":
    print(analyze_temperature("MOTOR-001", 92.0))
