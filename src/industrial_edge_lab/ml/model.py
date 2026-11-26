"""ML local léger : IN capteurs synthétiques, OUT modèle JSON SHA-256 et métriques.

CLI: python -m industrial_edge_lab.ml.model train data/ml/model.json
CLI: python -m industrial_edge_lab.ml.model predict data/ml/model.json 88 3.1
Dépendances: bibliothèque standard. Aucune désérialisation de code (pickle interdit).
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import sys
from pathlib import Path

FEATURES = ["temperature_c", "vibration_mm_s"]


def samples(seed: int = 205, count: int = 300) -> list[dict]:
    """Produit une série à graine fixe, étiquetée par un oracle de simulation."""
    generator = random.Random(seed)
    rows = []
    for index in range(count):
        temperature = round(generator.uniform(35, 105), 2)
        vibration = round(generator.uniform(0.2, 6.3), 2)
        # L'oracle industriel simulé est connu uniquement pour évaluer le modèle.
        anomaly = temperature > 80 or vibration > 4
        rows.append(
            {
                "id": index,
                "temperature_c": temperature,
                "vibration_mm_s": vibration,
                "label": int(anomaly),
            }
        )
    return rows


def split(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Scinde par identifiant stable pour éviter toute réutilisation train/test."""
    return [r for r in rows if r["id"] % 5], [r for r in rows if r["id"] % 5 == 0]


def infer(model: dict, temperature_c: float, vibration_mm_s: float) -> dict:
    """Applique un modèle sérialisé après validation de données finies et bornées."""
    if not all(
        isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
        for value in (temperature_c, vibration_mm_s)
    ):
        raise ValueError("Capteurs non numériques ou infinis")
    validate(model)
    alert = temperature_c > model["temperature_cut"] or vibration_mm_s > model["vibration_cut"]
    return {
        "anomaly": bool(alert),
        "model_version": model["version"],
        "features": {"temperature_c": temperature_c, "vibration_mm_s": vibration_mm_s},
    }


def validate(model: dict) -> None:
    """Rejette schéma, types, versions et caractéristiques inattendus."""
    if not isinstance(model, dict) or model.get("schema") != 1:
        raise ValueError("Schéma de modèle incorrect")
    if model.get("features") != FEATURES or not isinstance(model.get("version"), str):
        raise ValueError("Features ou version incorrectes")
    for key in ("temperature_cut", "vibration_cut"):
        value = model.get(key)
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
        ):
            raise ValueError(f"Coefficient invalide: {key}")


def score(model: dict, rows: list[dict]) -> dict:
    """Mesure précision et rappel en distinguant TP, TN, FP, FN."""
    tp = tn = fp = fn = 0
    for r in rows:
        p = int(infer(model, r["temperature_c"], r["vibration_mm_s"])["anomaly"])
        y = r["label"]
        tp += p == 1 and y == 1
        tn += p == 0 and y == 0
        fp += p == 1 and y == 0
        fn += p == 0 and y == 1
    return {
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else 0.0,
    }


def train(rows: list[dict], version: str = "ml-v0.5.0") -> tuple[dict, dict]:
    """Apprend deux seuils par recherche sur grille, sans regarder le test."""
    candidates = []
    for temp in range(70, 91, 2):
        for vibration_tenths in range(30, 53, 2):
            model = {
                "schema": 1,
                "version": version,
                "features": FEATURES,
                "temperature_cut": float(temp),
                "vibration_cut": vibration_tenths / 10,
            }
            metrics = score(model, rows)
            denominator = metrics["precision"] + metrics["recall"]
            f1 = 2 * metrics["precision"] * metrics["recall"] / denominator if denominator else 0.0
            candidates.append((f1, -metrics["fp"], -metrics["fn"], model))
    best = max(candidates, key=lambda entry: entry[:3])[3]
    return best, score(best, rows)


def save(path: str | Path, model: dict, metrics: dict) -> dict:
    """Écrit atomiquement une enveloppe JSON incluant un SHA-256 du modèle."""
    validate(model)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    canonical = json.dumps(model, sort_keys=True, separators=(",", ":")).encode()
    envelope = {
        "model": model,
        "sha256": hashlib.sha256(canonical).hexdigest(),
        "metrics": metrics,
        "format": "safe-json-v1",
    }
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(envelope, indent=2, sort_keys=True), encoding="utf-8")
    temporary.replace(target)
    return envelope


def load(path: str | Path) -> dict:
    """Contrôle l'empreinte avant de retourner le modèle (pas de code exécutable)."""
    envelope = json.loads(Path(path).read_text(encoding="utf-8"))
    if envelope.get("format") != "safe-json-v1":
        raise ValueError("Format de fichier inconnu")
    model = envelope["model"]
    validate(model)
    canonical = json.dumps(model, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(canonical).hexdigest() != envelope.get("sha256"):
        raise ValueError("Empreinte du modèle invalide")
    return model


def predict_or_fallback(path: str | Path, temp: float, vib: float) -> dict:
    """Bascule vers les règles P01 si aucun modèle sûr n'est disponible."""
    try:
        return infer(load(path), temp, vib)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        if not all(
            isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
            for x in (temp, vib)
        ):
            raise ValueError("Capteur non valide") from None
        return {
            "anomaly": temp > 80 or vib > 4,
            "model_version": "fallback-rules-p01",
            "features": {"temperature_c": temp, "vibration_mm_s": vib},
        }


def main(argv: list[str]) -> int:
    """Point d'entrée CLI dont le code retour n'affecte pas la console parente."""
    if len(argv) >= 3 and argv[1] == "train":
        training, testing = split(samples())
        model, _ = train(training)
        print(json.dumps(save(argv[2], model, score(model, testing)), indent=2))
        return 0
    if len(argv) == 5 and argv[1] == "predict":
        print(json.dumps(predict_or_fallback(argv[2], float(argv[3]), float(argv[4]))))
        return 0
    print("Usage: train CHEMIN | predict CHEMIN TEMPERATURE VIBRATION")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
