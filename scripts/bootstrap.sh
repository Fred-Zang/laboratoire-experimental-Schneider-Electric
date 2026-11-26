#!/usr/bin/env bash
# Installe le laboratoire dans un environnement indépendant ; ne démarre aucun service.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
fi
.venv/bin/python -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ requis"'
# Un fichier de contraintes peut être fourni explicitement pour reproduire une installation.
args=()
if [[ -n "${LAB_CONSTRAINTS:-}" ]]; then
  args=(-c "$LAB_CONSTRAINTS")
fi
.venv/bin/python -m pip install "${args[@]}" -e '.[dev,opcua]'
.venv/bin/python -m pip check
if [[ ! -e .env ]]; then cp .env.example .env; fi
mkdir -p logs data reports/R02
.venv/bin/python --version
