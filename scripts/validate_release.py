"""Recette finale : conserver chaque résultat, sans publier ni créer de tag."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/R06"
REPORT.mkdir(parents=True, exist_ok=True)
ENV = {**os.environ, "LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false"}
checks = {}


def run(name, command, timeout=300):
    print(f"[TEST] {name}", flush=True)
    with (REPORT / f"{name}.log").open("w", encoding="utf-8") as log:
        try:
            result = subprocess.run(
                command, cwd=ROOT, env=ENV, stdout=log, stderr=subprocess.STDOUT, timeout=timeout
            )
            status = result.returncode
        except (OSError, subprocess.TimeoutExpired) as exc:
            log.write(str(exc))
            status = 1
    checks[name] = status
    print(f"[{status}] {name}", flush=True)
    if status:
        print((REPORT / f"{name}.log").read_text(errors="replace")[-3500:], flush=True)
    return status


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def privacy():
    # Contrôler les chemins de tous les commits accessibles, pas uniquement .gitignore.
    paths = set(git("ls-files", "-z").decode().split("\0"))
    paths.update(
        git("log", "--all", "--format=", "--name-only", "--no-renames").decode().splitlines()
    )
    forbidden = [
        p
        for p in paths
        if p.startswith(("docs/private/", "reports/", "data/runtime", "handoff/", ".venv/"))
        or (Path(p).name.startswith(".env") and Path(p).name != ".env.example")
        or p.endswith((".pem", ".key", ".p12", ".pfx", ".sqlite", ".db"))
    ]
    signatures = re.compile(
        rb"(?:-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|sk-[A-Za-z0-9_-]{30,}|lsv2_[A-Za-z0-9_]{30,}|AKIA[A-Z0-9]{16})"
    )
    hits = []
    for commit in git("rev-list", "--all").decode().splitlines():
        # git grep ne restitue que les noms des fichiers, jamais les secrets détectés.
        for path in git("ls-tree", "-r", "--name-only", "-z", commit).decode().split("\0"):
            if path and signatures.search(git("show", f"{commit}:{path}")):
                hits.append(f"{commit[:8]}:{path}")
    for path in git("ls-files", "-z").decode().split("\0"):
        if path and (ROOT / path).is_file() and signatures.search((ROOT / path).read_bytes()):
            hits.append(f"working:{path}")
    # Les nouveaux fichiers non suivis sont également examinés avant staging.
    for path in git("ls-files", "--others", "--exclude-standard", "-z").decode().split("\0"):
        if path and (ROOT / path).is_file() and signatures.search((ROOT / path).read_bytes()):
            hits.append(f"untracked:{path}")
    (REPORT / "privacy.log").write_text(
        json.dumps({"forbidden_paths": sorted(forbidden), "signature_hits": hits}, indent=2)
    )
    checks["privacy"] = int(bool(forbidden or hits))


def main():
    py = sys.executable
    try:
        privacy()
        for name, cmd in {
            "dependencies": [py, "-m", "pip", "check"],
            "lint": ["make", "lint"],
            "format": ["make", "format-check"],
            "types": ["make", "types-all"],
            "security": ["make", "security"],
            "audit": [py, "-m", "pip_audit", "-f", "json", "-o", str(REPORT / "pip-audit.json")],
            "portal": ["make", "portal"],
            "pytest": [
                py,
                "-m",
                "pytest",
                "-q",
                "--cov=industrial_edge_lab",
                "--cov-report=term-missing",
                "--cov-report=json:reports/R06/coverage.json",
                "--junitxml=reports/R06/junit.xml",
            ],
            "benchmark": ["make", "benchmark"],
            "docker": ["make", "validate-delivery"],
        }.items():
            run(name, cmd, timeout=1800 if name == "docker" else 300)
        suites = ET.parse(REPORT / "junit.xml").getroot()
        suites = [suites] if suites.tag == "testsuite" else list(suites.findall("testsuite"))
        passed = sum(
            int(s.get("tests", "0"))
            - int(s.get("failures", "0"))
            - int(s.get("errors", "0"))
            - int(s.get("skipped", "0"))
            for s in suites
        )
        checks["baseline"] = int(passed < 129)
    except Exception as exc:
        print(f"[ERREUR] {exc}", flush=True)
        checks["execution"] = 1
        passed = 0
    finally:
        summary = {
            "checks": checks,
            "tests_passed": passed,
            "minimum": 129,
            "local_recipe_passed": bool(checks) and not any(checks.values()),
            "license_review": "pending",
            "github_ci": "not_run",
            "github_pages": "not_deployed",
        }
        (REPORT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2), flush=True)
    return int(any(checks.values()))


if __name__ == "__main__":
    raise SystemExit(main())
