"""Lit une configuration locale commune à VS Code, Spyder et aux futurs services.

IN : chemin éventuel d'un fichier .env et variables d'environnement du processus.
OUT : dataclass LabConfig immuable avec chemins absolus et valeurs validées.
CLI : python -m industrial_edge_lab.common.config
Dépendances : bibliothèque standard Python 3.10+ ; aucune API ni connexion réseau.
Effets : aucune écriture ; affiche la configuration non secrète si invoqué en CLI.

La lecture explicite évite de dépendre du répertoire courant de Spyder.
Pour une clé définie à deux endroits, la variable d'environnement du processus
est prioritaire sur la valeur du fichier .env.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def read_dotenv(path: Path) -> dict[str, str]:
    """Lit les lignes KEY=VALUE sans exécuter de code ni remplacer l'environnement.

    Args:
        path: Emplacement du fichier .env, éventuellement absent.
    Returns:
        Dictionnaire de chaînes nettoyées, sans affichage de valeurs sensibles.
    Raises:
        ValueError: Si une ligne non vide n'a pas la forme KEY=VALUE.
    """
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        if "=" not in text:
            raise ValueError(f"Configuration invalide : {path.name} ligne {number}")
        key, value = text.split("=", 1)
        key = key.strip()
        if not key.isidentifier():
            raise ValueError(f"Nom de variable invalide : ligne {number}")
        # L'exemple de configuration n'utilise pas de valeurs multi-lignes.
        values[key] = value.strip().strip('"').strip("'")
    return values


def resolve_directory(root: Path, value: str) -> Path:
    """Résout un répertoire absolu ou relatif depuis la racine du dépôt."""
    directory = Path(value).expanduser()
    return (directory if directory.is_absolute() else root / directory).resolve()


@dataclass(frozen=True)
class LabConfig:
    """Configuration validée et indépendante du répertoire de travail courant."""

    root: Path
    app_env: str
    log_level: str
    log_dir: Path
    data_dir: Path
    edge_node_count: int


def load_config(env_file: Path | None = None) -> LabConfig:
    """Assemble .env et environnement, puis valide les valeurs nécessaires au P00.

    Args:
        env_file: Fichier alternatif utile aux tests et à Spyder.
    Returns:
        Instance immuable de LabConfig.
    Raises:
        ValueError: Si le nombre de nœuds ou le niveau de log est invalide.
    """
    selected = env_file if env_file is not None else ROOT / ".env"
    file_values = read_dotenv(selected)

    def setting(key: str, fallback: str) -> str:
        """Appliquer la priorité environnement, fichier local, puis valeur par défaut."""
        return os.environ.get(key, file_values.get(key, fallback))

    level = setting("LOG_LEVEL", "DEBUG").upper()
    if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ValueError("LOG_LEVEL doit être DEBUG, INFO, WARNING, ERROR ou CRITICAL")
    try:
        count = int(setting("EDGE_NODE_COUNT", "3"))
    except ValueError as exc:
        raise ValueError("EDGE_NODE_COUNT doit être un entier") from exc
    if count < 1 or count > 100:
        raise ValueError("EDGE_NODE_COUNT doit être compris entre 1 et 100")
    return LabConfig(
        root=ROOT,
        app_env=setting("APP_ENV", "local"),
        log_level=level,
        log_dir=resolve_directory(ROOT, setting("LOG_DIR", "./logs")),
        data_dir=resolve_directory(ROOT, setting("DATA_DIR", "./data")),
        edge_node_count=count,
    )


if __name__ == "__main__":
    config = load_config()
    print(f"APP_ENV={config.app_env}; LOG_LEVEL={config.log_level}")
    print(f"LOG_DIR={config.log_dir}; DATA_DIR={config.data_dir}")
    print(f"EDGE_NODE_COUNT={config.edge_node_count}")
