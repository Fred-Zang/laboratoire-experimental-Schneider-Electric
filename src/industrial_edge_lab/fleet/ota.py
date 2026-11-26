"""Installation OTA simulée et vérification SHA-256, avec rollback atomique.

CLI: importé par fleet.agent ; démonstration via les commandes Makefile.
Dépendances: stdlib uniquement. IN: manifeste JSON HTTP, état local, chemin de release.
OUT: release JSON locale atomique, décision healthy/rolled_back, logs du caller.
AUCUN téléchargement ni exécution de binaire ou accès Docker : simulation contrôlée.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def install_release(release: dict, target: Path, previous_version: str) -> dict:
    """Vérifie le hash et le healthcheck avant de remplacer l'artefact actif.

    La vérification précède le remplacement : une release refusée laisse la version
    précédente et le fichier installé inchangés. Un renommage remplace le JSON atomiquement.
    IN: release contenant payload/sha256, chemin writable, version actuelle.
    OUT: {status,actual_version,reason}. Un échec ne lève pas d'exception métier.
    """
    version = release.get("version", "")
    payload = release.get("payload", "")
    checksum = release.get("sha256", "")
    if not isinstance(payload, str) or not isinstance(checksum, str):
        return {
            "status": "rolled_back",
            "actual_version": previous_version,
            "reason": "bad_manifest",
        }
    if hashlib.sha256(payload.encode("utf-8")).hexdigest() != checksum:
        return {
            "status": "rolled_back",
            "actual_version": previous_version,
            "reason": "sha256_mismatch",
        }
    try:
        content = json.loads(payload)
    except json.JSONDecodeError:
        return {
            "status": "rolled_back",
            "actual_version": previous_version,
            "reason": "invalid_json",
        }
    if (
        not isinstance(content, dict)
        or content.get("schema_version") != 1
        or content.get("application") != "industrial-edge-runtime"
        or content.get("version") != version
    ):
        return {
            "status": "rolled_back",
            "actual_version": previous_version,
            "reason": "incompatible_artifact",
        }
    if content.get("healthcheck_pass") is not True:
        return {
            "status": "rolled_back",
            "actual_version": previous_version,
            "reason": "healthcheck_failed",
        }
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.with_suffix(target.suffix + ".staging")
    staging.write_text(payload, encoding="utf-8")
    staging.replace(target)
    return {"status": "healthy", "actual_version": version, "reason": "verified_and_installed"}
