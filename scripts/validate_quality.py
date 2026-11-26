"""Exécute les contrôles R02 et conserve les preuves sans masquer les échecs."""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/R02"
PYTHON = sys.executable


def main() -> int:
    REPORT.mkdir(parents=True, exist_ok=True)
    # Ne pas transmettre de clés API ni activer la télémétrie distante pendant les tests.
    env = {
        k: v
        for k, v in os.environ.items()
        if k
        in {
            "PATH",
            "HOME",
            "LANG",
            "LC_ALL",
            "TMPDIR",
            "SYSTEMROOT",
            "HTTPS_PROXY",
            "HTTP_PROXY",
            "NO_PROXY",
            "SSL_CERT_FILE",
            "REQUESTS_CA_BUNDLE",
        }
    }
    env.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false")
    checks = {}

    def check(name: str, args: list[str], required: bool = True, timeout: int = 300) -> str:
        print(f"[TEST] {name}", flush=True)
        try:
            result = subprocess.run(
                [PYTHON, "-m", *args],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            code, output = result.returncode, result.stdout + result.stderr
        except (OSError, subprocess.TimeoutExpired) as exc:
            code, output = 125, str(exc)
        (REPORT / f"{name}.log").write_text(output, encoding="utf-8")
        checks[name] = {"code": code, "required": required}
        print(f"[{code}] {name}", flush=True)
        return output

    check("dependencies", ["pip", "check"])
    check("compile", ["compileall", "-q", "src", "tests", "scripts/validate_quality.py"])
    check("ruff", ["ruff", "check", "src", "tests", "scripts/validate_quality.py"])
    check("format", ["ruff", "format", "--check", "src", "tests", "scripts/validate_quality.py"])
    check(
        "mypy-core",
        [
            "mypy",
            "src/industrial_edge_lab/common/config.py",
            "src/industrial_edge_lab/common/logging_setup.py",
        ],
    )
    # La couverture est mesurée avant de définir un seuil réaliste, sans inventer de cible.
    output = check(
        "pytest",
        [
            "pytest",
            "-q",
            "--cov=industrial_edge_lab",
            "--cov-report=term-missing",
            "--cov-report=json:reports/R02/coverage.json",
            "--junitxml=reports/R02/junit.xml",
        ],
    )
    match = re.search(r"(\d+) passed", output)
    passed = int(match.group(1)) if match else 0
    checks["baseline-count"] = {
        "code": 0 if passed >= 102 else 1,
        "required": True,
        "passed": passed,
        "minimum": 102,
    }
    # Les audits exploratoires restent distincts des contrôles bloquants de R02.
    check("mypy-all", ["mypy", "src"], False)
    check(
        "bandit",
        ["bandit", "-r", "src", "-ll", "-ii", "-f", "json", "-o", "reports/R02/bandit.json"],
        False,
    )
    check(
        "pip-audit",
        [
            "pip_audit",
            "--skip-editable",
            "--format",
            "json",
            "--output",
            "reports/R02/pip-audit.json",
            "--progress-spinner",
            "off",
            "--timeout",
            "10",
        ],
        False,
    )
    freeze = check("freeze", ["pip", "freeze", "--exclude-editable"])
    # Cette photographie est spécifique à l'environnement, pas un verrou multiplateforme certifié.
    (REPORT / "constraints-local.txt").write_text(freeze, encoding="utf-8")
    summary = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "checks": checks,
    }
    (REPORT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0 if all(v["code"] == 0 for v in checks.values() if v["required"]) else 2


if __name__ == "__main__":
    sys.exit(main())
