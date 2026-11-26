"""Recette R04 : deux sources réelles, volumes neufs et nettoyage garanti."""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

from lab_compose import ROOT, command, environment, wait_for_data

REPORT = ROOT / "reports/R04"


def main() -> int:
    REPORT.mkdir(parents=True, exist_ok=True)
    (REPORT / "junit.xml").unlink(missing_ok=True)
    checks = {}
    evidence = {}

    def run(name, args, env=None, timeout=900):
        print(f"[TEST] {name}", flush=True)
        try:
            result = subprocess.run(
                args, cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout
            )
            code, output = result.returncode, result.stdout + result.stderr
        except (OSError, subprocess.TimeoutExpired) as exc:
            code, output = 125, str(exc)
        (REPORT / f"{name}.log").write_text(output, encoding="utf-8")
        checks[name] = code
        print(f"[{code}] {name}", flush=True)
        if code:
            print(output[-5000:], flush=True)
        return code

    def scenario(profile, source):
        project = "laboratoire-r04-" + uuid.uuid4().hex[:10]
        # Aucun ancien fichier SQLite ni ancien conteneur ne peut valider cette recette.
        runtime_parent = ROOT / "data/runtime-validation"
        runtime_parent.mkdir(parents=True, exist_ok=True)
        temporary = Path(tempfile.mkdtemp(prefix="r04-", dir=runtime_parent))
        env = environment(temporary)
        env.update(SIM_FAULT_MODE="overheat", P10_FAULT_MODE="overheat")
        try:
            if run(
                f"{profile}-config",
                command(project, "--profile", profile, "config", "--quiet"),
                env,
            ):
                return
            # La construction et le démarrage sont deux étapes distinctes et journalisées.
            if run(
                f"{profile}-build", command(project, "--profile", profile, "build", "edge"), env
            ):
                return
            if run(
                f"{profile}-up",
                command(project, "--profile", profile, "up", "-d", "--no-build"),
                env,
            ):
                return
            try:
                evidence[profile] = wait_for_data(source)
                checks[f"{profile}-e2e"] = 0
            except (RuntimeError, OSError, ValueError, KeyError) as exc:
                checks[f"{profile}-e2e"] = 1
                print(f"[ERREUR] {exc}", flush=True)
                (REPORT / f"{profile}-e2e.log").write_text(str(exc), encoding="utf-8")
        finally:
            run(
                f"{profile}-logs",
                command(project, "--profile", "*", "logs", "--no-color", "--tail=100"),
                env,
                60,
            )
            run(
                f"{profile}-down",
                command(project, "--profile", "*", "down", "--remove-orphans"),
                env,
                120,
            )
            run(
                f"{profile}-remaining",
                ["docker", "ps", "-aq", "--filter", f"label=com.docker.compose.project={project}"],
                env,
                30,
            )
            if (REPORT / f"{profile}-remaining.log").read_text().strip():
                checks[f"{profile}-remaining"] = 1
            if checks[f"{profile}-remaining"] == 0 and checks[f"{profile}-down"] == 0:
                shutil.rmtree(temporary)
            else:
                print(f"[ERREUR] Données de recette conservées : {temporary}; projet {project}")

    try:
        python = sys.executable
        run("dependencies", [python, "-m", "pip", "check"])
        run(
            "ruff",
            [
                python,
                "-m",
                "ruff",
                "check",
                "src",
                "tests",
                "scripts/lab_compose.py",
                "scripts/validate_delivery.py",
            ],
        )
        run(
            "format",
            [
                python,
                "-m",
                "ruff",
                "format",
                "--check",
                "src",
                "tests",
                "scripts/lab_compose.py",
                "scripts/validate_delivery.py",
            ],
        )
        run(
            "pytest",
            [python, "-m", "pytest", "-q", "--junitxml=reports/R04/junit.xml"],
            {
                **environment(ROOT / "data/runtime"),
                "LANGSMITH_TRACING": "false",
                "LANGCHAIN_TRACING_V2": "false",
            },
        )
        tree = ET.parse(REPORT / "junit.xml").getroot() if (REPORT / "junit.xml").exists() else None
        suites = (
            []
            if tree is None
            else ([tree] if tree.tag == "testsuite" else list(tree.findall("testsuite")))
        )
        passed = sum(
            int(s.get("tests", 0))
            - int(s.get("failures", 0))
            - int(s.get("errors", 0))
            - int(s.get("skipped", 0))
            for s in suites
        )
        checks["baseline-count"] = int(passed < 118)
        evidence["tests_passed"] = passed
        run(
            "benchmark",
            [python, "-m", "industrial_edge_lab.agentic.demo", "--benchmark"],
            {**os.environ, "LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false"},
        )
        if run("docker", ["docker", "compose", "version"]):
            return 1
        try:
            for port in (1883, 4840, 8002, 8003, 8008):
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1", port))
            checks["ports"] = 0
        except OSError as exc:
            checks["ports"] = 1
            print(
                f"[ERREUR] Port occupé : {port} ({exc}) ; arrêter le service concerné manuellement."
            )
            return 1
        scenario("mqtt", "synthetic")
        if checks.get("mqtt-remaining") == 0:
            scenario("opcua", "opcua_p11_simulated")
        for profile in ("mqtt", "opcua"):
            checks.setdefault(f"{profile}-e2e", 1)
        return int(any(checks.values()))
    finally:
        (REPORT / "summary.json").write_text(
            json.dumps({"checks": checks, "evidence": evidence}, indent=2, ensure_ascii=False)
            + "\n",
            encoding="utf-8",
        )
        print(f"Rapports : {REPORT}", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
