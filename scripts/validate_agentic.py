"""Validation locale R03 ; conserver les logs même si un contrôle échoue."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/R03"


def main() -> int:
    REPORT.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k in {"PATH", "HOME", "LANG", "LC_ALL", "TMPDIR"}}
    env.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false")
    checks = {}

    def check(name, args):
        print(f"[TEST] {name}", flush=True)
        try:
            result = subprocess.run(
                [sys.executable, "-m", *args],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=300,
            )
            code, output = result.returncode, result.stdout + result.stderr
        except (OSError, subprocess.TimeoutExpired) as exc:
            code, output = 125, str(exc)
        (REPORT / f"{name}.log").write_text(output, encoding="utf-8")
        checks[name] = code
        print(f"[{code}] {name}", flush=True)
        if code:
            print(output[-4000:], flush=True)
        return output

    check("dependencies", ["pip", "check"])
    check("ruff", ["ruff", "check", "src", "tests", "scripts/validate_agentic.py"])
    check("format", ["ruff", "format", "--check", "src", "tests", "scripts/validate_agentic.py"])
    output = check(
        "pytest",
        [
            "pytest",
            "-q",
            "--cov=industrial_edge_lab",
            "--cov-report=term-missing",
            "--cov-report=json:reports/R03/coverage.json",
            "--junitxml=reports/R03/junit.xml",
        ],
    )
    match = re.search(r"(\d+) passed", output)
    passed = int(match.group(1)) if match else 0
    checks["baseline-count"] = int(passed < 118)
    check("benchmark", ["industrial_edge_lab.agentic.demo", "--benchmark"])
    check("demo", ["industrial_edge_lab.agentic.demo"])
    summary = {
        "checks": checks,
        "tests_passed": passed,
        "minimum": 118,
        "cloud_evaluation": "not_run",
        "historical_benchmark": {"passed": 4, "total": 5},
    }
    (REPORT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return int(any(checks.values()))


if __name__ == "__main__":
    raise SystemExit(main())
