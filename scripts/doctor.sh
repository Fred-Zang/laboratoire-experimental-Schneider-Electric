#!/usr/bin/env bash
# Distingue les prérequis obligatoires des outils réservés à la recette Docker.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
for cmd in python3 git make; do command -v "$cmd"; done
python3 --version
if [[ -x .venv/bin/python ]]; then .venv/bin/python --version; fi
if command -v docker >/dev/null; then docker compose version || true; else echo 'Docker : facultatif pour R02'; fi
