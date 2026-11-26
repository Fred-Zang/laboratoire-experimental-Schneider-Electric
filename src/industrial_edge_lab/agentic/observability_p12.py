"""P12 : traces locales contrôlées d'un vrai graphe LangGraph P06.

Le mode cloud est EXPLICITE, exclusivement sur données synthétiques.
Cette démonstration n'accède ni à l'automate OPC UA ni au réseau OT.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from industrial_edge_lab.agentic.workflow import compile_graph

TRACE_MODES = ("local", "langsmith")


def synthetic_incident() -> dict:
    """Fournit l'incident fixe et public qui est le seul scénario accepté."""
    return {
        "incident_id": "INC-P12-SYNTH-001",
        "machine_id": "MOTOR-001",
        "events": [{"machine_id": "MOTOR-001", "temperature_c": 93.0, "vibration_mm_s": 2.1}],
        "approved": False,
    }


def allow_langsmith(mode: str, environment: dict | None = None) -> None:
    """Refuse le cloud sans double validation et clé LangSmith existante."""
    if mode not in TRACE_MODES:
        raise ValueError("Mode de traçage non reconnu")
    settings = os.environ if environment is None else environment
    if mode == "langsmith":
        if settings.get("P12_ALLOW_LANGSMITH") != "YES":
            raise ValueError("Activer explicitement P12_ALLOW_LANGSMITH=YES")
        if not settings.get("LANGSMITH_API_KEY", "").strip():
            raise ValueError("LANGSMITH_API_KEY absent")


def _safe_node(name: str) -> str:
    """Empêche qu'un nom inattendu entre dans le rapport de traces."""
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,48}", name):
        raise ValueError("Nom de nœud invalide")
    return name


def trace_demo(mode: str = "local", output: Path | None = None) -> dict:
    """Exécute les vrais nœuds LangGraph ; journalise des métadonnées seules."""
    allow_langsmith(mode)
    if mode == "local":
        # Une variable d'environnement préexistante ne peut activer le cloud.
        os.environ["LANGSMITH_TRACING"] = "false"
    else:
        # Seul le mode LangSmith explicitement demandé autorise la télémétrie SDK.
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ.setdefault("LANGSMITH_PROJECT", "edge-ai-lab-p12-synthetic")
    graph = compile_graph()
    if graph is None:
        raise RuntimeError("LangGraph requis : graphe P06 indisponible")

    from langsmith import tracing_context

    incident = synthetic_incident()
    steps = []
    start = time.perf_counter()
    # 'updates' renvoie les vrais résultats des nœuds du graphe P06.
    # On n'archive jamais les entrées ni les preuves brutes localement.
    with tracing_context(enabled=(mode == "langsmith")):
        for update in graph.stream(incident, stream_mode="updates"):
            for name in update:
                steps.append(
                    {
                        "node": _safe_node(name),
                        "elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
                    }
                )
    report = {
        "schema": "p12-observability-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "incident_id": incident["incident_id"],
        "source": "synthetic-only",
        "mode": mode,
        "nodes": steps,
        "elapsed_total_ms": round((time.perf_counter() - start) * 1000, 2),
        "cloud_trace_requested": mode == "langsmith",
        "cloud_delivery_confirmed": False,
        "note": "L'envoi asynchrone ne constitue pas une preuve de réception LangSmith.",
        "no_ot_actuation": True,
    }
    if output is not None:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    """Commande CLI, sortie par défaut confinée dans logs/ (non versionnée)."""
    parser = argparse.ArgumentParser(description="P12 : observabilité LangGraph")
    parser.add_argument("--mode", choices=TRACE_MODES, default="local")
    parser.add_argument("--output", default="logs/p12-observability/latest.json")
    args = parser.parse_args()
    result = trace_demo(args.mode, Path(args.output))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
