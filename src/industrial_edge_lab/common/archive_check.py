"""Contrôle strict d'une archive JSONL pour les essais Docker P01.

IN : chemin du fichier JSONL, nombre de lignes avant démarrage et mode de contrôle.
OUT : nombre d'événements (snapshot) ou nombre de nouveaux événements (check).
CLI : python -m industrial_edge_lab.common.archive_check snapshot CHEMIN
      python -m industrial_edge_lab.common.archive_check check CHEMIN BASELINE
Dépendances : bibliothèque standard Python, aucune bibliothèque extérieure.
Codes retour : 0 succès, 1 attente (aucun nouvel événement), 2 erreur de lecture/schéma.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


class ArchiveInvalid(ValueError):
    """Signale une archive illisible ou contenant un événement invalide."""


def event_count(path: Path, *, allow_missing: bool = False) -> int:
    """Valide les lignes JSON et compte les événements effectivement archivés.

    Args:
        path: Archive durable partagée entre Docker et le poste hôte.
        allow_missing: Autorise l'absence initiale avant le premier démarrage.
    Returns:
        Nombre de lignes non vides contenant des événements valides.
    Raises:
        ArchiveInvalid: Fichier absent inattendu, erreur E/S ou JSON invalide.
    """
    if not path.is_file():
        if allow_missing and not path.exists():
            return 0
        raise ArchiveInvalid(f"Archive absente ou non régulière : {path}")

    count = 0
    try:
        with path.open(encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, 1):
                if not line.strip():
                    raise ArchiveInvalid(f"Ligne vide dans {path}, numéro {line_number}")
                try:
                    event = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ArchiveInvalid(f"JSON invalide ligne {line_number} : {exc}") from exc
                if not isinstance(event, dict):
                    raise ArchiveInvalid(f"Événement non-objet ligne {line_number}")
                if not isinstance(event.get("machine_id"), str) or not event["machine_id"]:
                    raise ArchiveInvalid(f"machine_id manquant ligne {line_number}")
                if isinstance(event.get("sequence"), bool) or not isinstance(
                    event.get("sequence"), int
                ):
                    raise ArchiveInvalid(f"sequence invalide ligne {line_number}")
                if event.get("status") not in ("NORMAL", "ALERTE"):
                    raise ArchiveInvalid(f"status invalide ligne {line_number}")
                count += 1
    except OSError as exc:
        raise ArchiveInvalid(f"Lecture impossible de {path} : {exc}") from exc
    return count


def main(argv: list[str] | None = None) -> int:
    """Fournit une interface CLI déterministe pour le script de test Bash."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("snapshot", "check"))
    parser.add_argument("archive", type=Path)
    parser.add_argument("baseline", type=int, nargs="?", default=0)
    args = parser.parse_args(argv)
    if args.baseline < 0:
        print("[ERREUR] Baseline négative", file=sys.stderr)
        return 2
    try:
        count = event_count(args.archive, allow_missing=args.action == "snapshot")
    except ArchiveInvalid as exc:
        print(f"[ERREUR] {exc}", file=sys.stderr)
        return 2
    if args.action == "snapshot":
        print(count)
        return 0
    difference = count - args.baseline
    if difference <= 0:
        return 1
    print(difference)
    return 0


if __name__ == "__main__":
    sys.exit(main())
