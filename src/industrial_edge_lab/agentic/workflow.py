"""LangGraph : IN incident simulé, OUT diagnostic cité et audit HITL.

CLI: python -m industrial_edge_lab.agentic.workflow
Dépendances: langgraph (recommandé), sqlite3 facultatif. Aucune action OT.
Un exécuteur de secours parcourt les mêmes nœuds de manière déterministe.
"""

from __future__ import annotations

import json
import math
import sys
from copy import deepcopy
from typing import TypedDict, cast

from industrial_edge_lab.ml.model import predict_or_fallback


class IncidentState(TypedDict, total=False):
    """Contrat de données du graphe inspectable et archivable."""

    incident_id: str
    machine_id: str
    events: list[dict]
    model_result: dict
    hypotheses: list[str]
    evidence: list[dict]
    decision: str
    report: dict
    audit: list[str]
    approved: bool
    tool_error: str


def read_telemetry(state: IncidentState) -> dict:
    """Outil en lecture seule : au plus 10 événements, sans accès réseau."""
    rows = state.get("events", [])
    if not isinstance(rows, list) or len(rows) > 10:
        raise ValueError("Événements absents ou dépassement de limite (10)")
    machine = state.get("machine_id", "")
    if not isinstance(machine, str) or len(machine) > 64 or not machine:
        raise ValueError("machine_id non valide")
    valid = [
        dict(row) for row in rows if isinstance(row, dict) and row.get("machine_id") == machine
    ]
    if not valid:
        return {
            "evidence": [],
            "tool_error": "aucune télémétrie valide",
            "audit": state.get("audit", []) + ["telemetry:empty"],
        }
    return {"evidence": valid, "audit": state.get("audit", []) + ["telemetry:read-only"]}


def classify(state: IncidentState) -> dict:
    """Analyse la dernière mesure, sans générer d'hypothèse hors des preuves."""
    evidence = state.get("evidence", [])
    if not evidence:
        return {
            "model_result": {},
            "hypotheses": ["Données indisponibles"],
            "audit": state.get("audit", []) + ["classification:missing"],
        }
    # Des mesures de part et d'autre d'un seuil dans une même fenêtre
    # sans chronologie exploitable nécessitent une vérification humaine.
    try:
        signatures = set()
        for item in evidence:
            t, v = item["temperature_c"], item["vibration_mm_s"]
            if any(
                isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x)
                for x in (t, v)
            ):
                raise ValueError("Mesure non numérique ou non finie")
            signatures.add((t > 80, v > 4))
        if len(signatures) > 1:
            return {
                "model_result": {},
                "hypotheses": ["Mesures contradictoires à vérifier"],
                "tool_error": "mesures incohérentes dans la fenêtre",
                "audit": state.get("audit", []) + ["classification:contradictory"],
            }
    except (KeyError, TypeError, ValueError, OverflowError):
        return {
            "model_result": {},
            "hypotheses": ["Mesure non exploitable"],
            "tool_error": "mesure invalide",
            "audit": state.get("audit", []) + ["classification:invalid"],
        }
    row = evidence[-1]
    try:
        model = predict_or_fallback(
            "data/ml/model-p05.json", row["temperature_c"], row["vibration_mm_s"]
        )
    except (KeyError, TypeError, ValueError):
        return {
            "model_result": {},
            "hypotheses": ["Mesure non exploitable"],
            "audit": state.get("audit", []) + ["classification:invalid"],
        }
    hypotheses = []
    if row["temperature_c"] > 80:
        hypotheses.append("Température au-dessus du seuil de référence P01")
    if row["vibration_mm_s"] > 4:
        hypotheses.append("Vibrations au-dessus du seuil de référence P01")
    if not hypotheses:
        hypotheses.append("Pas d'anomalie selon les règles locales")
    return {
        "model_result": model,
        "hypotheses": hypotheses,
        "audit": state.get("audit", []) + ["classification:deterministic"],
    }


def human_gate(state: IncidentState) -> dict:
    """Garde-fou : un rapport seul peut être approuvé, jamais un acte sur machine."""
    outcome = "approved_report_only" if state.get("approved") else "human_review_required"
    if state.get("tool_error") or not state.get("model_result"):
        outcome = "insufficient_evidence"
    return {"decision": outcome, "audit": state.get("audit", []) + ["hitl:" + outcome]}


def render_report(state: IncidentState) -> dict:
    """Crée un diagnostic traçable sans inventer de source documentaire."""
    report = {
        "incident_id": state.get("incident_id"),
        "machine_id": state.get("machine_id"),
        "hypotheses": state.get("hypotheses", []),
        "sources": [f"synthetic-event:{i}" for i, _ in enumerate(state.get("evidence", []))],
        "model": state.get("model_result", {}).get("model_version", "aucun"),
        "decision": state.get("decision"),
        "action_ot": "INTERDITE",
    }
    return {"report": report, "audit": state.get("audit", []) + ["report:rendered"]}


def route_after_classify(state: IncidentState) -> str:
    """Les preuves insuffisantes ne peuvent jamais être approuvées."""
    return "insufficient" if state.get("tool_error") or not state.get("model_result") else "review"


def insufficient(state: IncidentState) -> dict:
    """Tracer une abstention lorsque les preuves ne permettent pas de conclure."""
    return {
        "decision": "insufficient_evidence",
        "audit": state.get("audit", []) + ["hitl:insufficient_evidence"],
    }


def review_interrupt(state: IncidentState) -> dict:
    """Suspend le graphe avant toute approbation explicite du rapport."""
    from langgraph.types import interrupt

    answer = interrupt(
        {"incident_id": state.get("incident_id"), "hypotheses": state.get("hypotheses", [])}
    )
    decision = "approved_report_only" if answer is True else "human_review_required"
    return {"decision": decision, "audit": state.get("audit", []) + ["hitl:" + decision]}


def compile_graph(interactive: bool = False, checkpointer=None):
    """Construit un vrai StateGraph LangGraph lorsqu'il est disponible."""
    try:
        from langgraph.graph import END, START, StateGraph
    except ImportError:
        return None
    graph = StateGraph(IncidentState)
    from industrial_edge_lab.agentic.tools import read_telemetry_node

    graph.add_node("read_telemetry", read_telemetry_node)
    graph.add_node("classify", classify)
    graph.add_node("human_gate", review_interrupt if interactive else human_gate)
    graph.add_node("insufficient", insufficient)
    graph.add_node("render_report", render_report)
    graph.add_edge(START, "read_telemetry")
    graph.add_edge("read_telemetry", "classify")
    graph.add_conditional_edges(
        "classify", route_after_classify, {"review": "human_gate", "insufficient": "insufficient"}
    )
    graph.add_edge("human_gate", "render_report")
    graph.add_edge("insufficient", "render_report")
    graph.add_edge("render_report", END)
    if interactive and checkpointer is None:
        from langgraph.checkpoint.memory import InMemorySaver

        checkpointer = InMemorySaver()
    return graph.compile(checkpointer=checkpointer)


def run(incident: IncidentState, use_langgraph: bool = True) -> IncidentState:
    """Exécute le graphe typé et conserve une trace indépendante du moteur."""
    # Ne jamais reprendre des décisions ou des preuves fournies par l'appelant.
    state: IncidentState = {
        "incident_id": incident.get("incident_id", ""),
        "machine_id": incident.get("machine_id", ""),
        "events": deepcopy(incident.get("events", [])),
        "approved": incident.get("approved") is True,
        "audit": [],
    }
    graph = compile_graph() if use_langgraph else None
    if use_langgraph and graph is None:
        raise RuntimeError("LangGraph indisponible : utiliser explicitement le mode déterministe")
    if graph is not None:
        from langsmith import tracing_context

        with tracing_context(enabled=False):
            return cast(IncidentState, graph.invoke(state))
    for node in (read_telemetry, classify):
        state.update(cast(IncidentState, node(state)))
    gate = insufficient if route_after_classify(state) == "insufficient" else human_gate
    for node in (gate, render_report):
        state.update(cast(IncidentState, node(state)))
    return state


def main() -> int:
    """Démontre le circuit sans accès au réseau ni aux machines physiques."""
    incident: IncidentState = {
        "incident_id": "INC-P06-001",
        "machine_id": "MOTOR-001",
        "events": [{"machine_id": "MOTOR-001", "temperature_c": 93.0, "vibration_mm_s": 2.0}],
        "approved": False,
    }
    print(json.dumps(run(incident), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
