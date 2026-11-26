#!/usr/bin/env python3
"""Exporter le projet local pour une revue privée, sans modifier ses sources."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRUNED = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".tox",
    ".nox",
    ".cache",
    "node_modules",
    "build",
    "dist",
    ".idea",
    ".vscode",
    ".ipynb_checkpoints",
}
EXCLUDED_NAMES = {
    ".netrc",
    ".pypirc",
    ".npmrc",
    "credentials.json",
    "secrets.json",
    "id_rsa",
    "id_ed25519",
    "id_dsa",
    "id_ecdsa",
}
SECRET_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".jks", ".kdbx"}


def reason(path: Path, args: argparse.Namespace) -> str | None:
    """Écarter les dépendances, secrets usuels et artefacts non pertinents."""
    name = path.name
    if path.is_symlink():
        return "lien symbolique"
    if name in PRUNED or name.endswith((".egg-info", ".dist-info")):
        return "environnement, cache ou métadonnées générées"
    if name in EXCLUDED_NAMES or path.suffix.lower() in SECRET_SUFFIXES:
        return "secret potentiel"
    if (name == ".env" or name.startswith(".env.")) and name not in {
        ".env.example",
        ".env.template",
        ".env.sample",
    }:
        return "configuration potentiellement sensible"
    if name in {"secrets", ".ssh", ".aws", ".gnupg"}:
        return "répertoire sensible"
    if name.endswith((".pyc", ".pyo", ".swp", "~")):
        return "fichier temporaire"
    if name.lower().endswith(".zip") and "handoff" in name.lower():
        return "ancien export handoff"
    if name == "tree.txt" and path.parent == ROOT:
        return "ancien inventaire remplacé"
    if path.parent == ROOT and name == "logs" and not args.include_logs:
        return "journaux locaux (option --include-logs)"
    if path.parent == ROOT and re.fullmatch(r"run_p\d+\.sh", name) and not args.include_legacy:
        return "lanceur historique (option --include-legacy)"
    if path == ROOT / "data" / "portal-dedupe-backups":
        return "sauvegardes historiques du portail"
    if name.endswith(
        (".sqlite-wal", ".sqlite-shm", ".db-wal", ".db-shm", ".sqlite3-wal", ".sqlite3-shm")
    ):
        return "journal SQLite transitoire"
    return None


def inventory(args: argparse.Namespace, output: Path, temporary: Path):
    """Recenser les fichiers locaux, y compris ceux non suivis par Git."""
    files, directories, excluded, lines = [], [], [], [ROOT.name + "/"]

    def walk(folder: Path, prefix: str = "") -> None:
        entries = sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold()))
        for index, path in enumerate(entries):
            last = index == len(entries) - 1
            branch = "└── " if last else "├── "
            rel = path.relative_to(ROOT).as_posix()
            why = "archive en cours" if path in {output, temporary} else reason(path, args)
            if why is None and not (path.is_dir() or path.is_file()):
                why = "fichier spécial"
            label = path.name + ("/" if path.is_dir() and not path.is_symlink() else "")
            lines.append(prefix + branch + label + (f" [EXCLU : {why}]" if why else ""))
            if why:
                excluded.append({"path": rel, "reason": why})
            elif path.is_dir():
                directories.append(rel)
                walk(path, prefix + ("    " if last else "│   "))
            else:
                files.append(path)

    walk(ROOT)
    lines.append("\nLes sous-arbres exclus ne sont pas parcourus.")
    lines.append("tree.txt est généré dans le ZIP, sans modifier le projet local.")
    return files, directories, excluded, "\n".join(lines) + "\n"


def git(*args: str) -> str:
    """Conserver la traçabilité Git sans rendre Git obligatoire."""
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True, timeout=30
        )
        return result.stdout
    except (OSError, subprocess.SubprocessError):
        return "Information Git indisponible.\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Chemin du ZIP de sortie")
    parser.add_argument(
        "--include-legacy", action="store_true", help="Inclure les run_pXX.sh historiques"
    )
    parser.add_argument(
        "--include-logs", action="store_true", help="Inclure les journaux locaux après vérification"
    )
    args = parser.parse_args()
    downloads = Path.home() / "Téléchargements"
    output = (
        (args.output or downloads / f"{ROOT.name}-HANDOFF-{datetime.now():%Y%m%d-%H%M%S-%f}.zip")
        .expanduser()
        .resolve()
    )
    if output.suffix.lower() != ".zip" or output.exists():
        parser.error("Choisir un nouveau fichier de sortie .zip (aucun écrasement).")
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".handoff-", suffix=".zip", dir=output.parent)
    os.close(fd)
    temporary = Path(temp_name)
    try:
        files, directories, excluded, tree = inventory(args, output, temporary)
        manifest = {}
        prefix = ROOT.name + "/"
        # Les empreintes portent sur les octets réellement archivés.
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for directory in directories:
                archive.writestr(prefix + directory + "/", b"")
            for path in files:
                rel = path.relative_to(ROOT).as_posix()
                before = path.stat()
                digest = hashlib.sha256()
                info = zipfile.ZipInfo.from_file(path, prefix + rel)
                info.compress_type = zipfile.ZIP_DEFLATED
                with path.open("rb") as source, archive.open(info, "w", force_zip64=True) as target:
                    # ZipInfo.from_file conserve les permissions Unix des scripts.
                    while chunk := source.read(1024 * 1024):
                        digest.update(chunk)
                        target.write(chunk)
                after = path.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    raise RuntimeError(f"Fichier modifié pendant l’export : {rel}")
                manifest[rel] = digest.hexdigest()
            archive.writestr(prefix + "tree.txt", tree)
            manifest["tree.txt"] = hashlib.sha256(tree.encode()).hexdigest()
            archive.writestr(
                "handoff/SHA256.json", json.dumps(manifest, indent=2, ensure_ascii=False)
            )
            archive.writestr(
                "handoff/EXCLUSIONS.json", json.dumps(excluded, indent=2, ensure_ascii=False)
            )
            archive.writestr("handoff/GIT-STATUS.txt", git("status", "--short", "--branch"))
            archive.writestr(
                "handoff/GIT-HISTORY.txt", git("log", "--oneline", "--decorate", "-25")
            )
            archive.writestr("handoff/GIT-TAGS.txt", git("tag", "-n"))
            archive.writestr(
                "handoff/README.txt",
                "Export privé pour revue, non destiné à publication directe.\nArrêter les services avant export pour stabiliser data/.\nVérifier les secrets, données et noms de fichiers avant partage.\nLes exclusions par nom ne garantissent pas l’absence de secrets.\n",
            )
        with zipfile.ZipFile(temporary) as archive:
            bad = archive.testzip()
            if bad:
                raise RuntimeError(f"Archive corrompue : {bad}")
        # Le lien atomique empêche d’écraser un export existant.
        os.link(temporary, output)
        print(
            f"[OK] {output}\n[OK] {len(files)} fichiers locaux, {len(excluded)} exclusions\n[ATTENTION] Relire le ZIP avant partage : data/ et fichiers locaux inclus."
        )
        for name in (
            "data",
            "portal",
            "vendor",
            ".gitignore",
            "compose.p10.yaml",
            "compose.p11.yaml",
        ):
            if not (ROOT / name).exists():
                print(f"[INFO] Absent du projet local : {name}")
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
