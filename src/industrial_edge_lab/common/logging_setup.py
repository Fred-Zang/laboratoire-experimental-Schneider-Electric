"""Configure l'affichage terminal et l'archivage JSONL rotatif des événements.

IN : nom du composant, LabConfig, identifiant de corrélation facultatif.
OUT : logger Python actif ; stdout et fichier logs/<component>.jsonl.
CLI : python -m industrial_edge_lab.common.logging_setup
Dépendances : bibliothèque standard ; LabConfig local.
Effets : crée logs/, écrit un événement de démonstration, sans fermer le terminal.

Aucun secret ou payload industriel réel ne doit être placé dans les messages.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler

from industrial_edge_lab.common.config import LabConfig, load_config


class JsonLineFormatter(logging.Formatter):
    """Rend chaque événement comme un objet JSON exploitable par des outils externes."""

    def format(self, record: logging.LogRecord) -> str:
        """Sérialiser le journal et son identifiant de corrélation au format JSON."""
        payload = {
            "time": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "correlation_id": getattr(record, "correlation_id", "-"),
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(component: str, config: LabConfig | None = None) -> logging.Logger:
    """Crée deux handlers sans les dupliquer lors des exécutions Spyder répétées.

    Args:
        component: Identifiant stable utilisé comme nom du fichier journal.
        config: Configuration facultative ; défaut = lecture du .env local.
    Returns:
        Logger avec sortie console et archive JSONL de 1 Mio, 3 sauvegardes.
    Raises:
        ValueError: Si le nom du composant n'est pas sûr pour un chemin.
    """
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", component):
        raise ValueError("Nom de composant invalide")
    effective = config if config is not None else load_config()
    effective.log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(f"edge_lab.{component}")
    logger.setLevel(getattr(logging, effective.log_level))
    logger.propagate = False
    # Démonter les handlers précédents pour éviter les doublons dans Spyder.
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    )
    archive = RotatingFileHandler(
        effective.log_dir / f"{component}.jsonl",
        maxBytes=1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    archive.setFormatter(JsonLineFormatter())
    logger.addHandler(console)
    logger.addHandler(archive)
    return logger


if __name__ == "__main__":
    configure_logging("p00").info(
        "Démonstration des logs console + JSONL", extra={"correlation_id": "p00-cli"}
    )
