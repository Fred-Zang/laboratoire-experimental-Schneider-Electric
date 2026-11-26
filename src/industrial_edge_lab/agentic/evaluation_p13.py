"""P13 : évaluation déterministe de cinq incidents synthétiques P06.

Aucune lecture OT, aucun LLM, aucun envoi réseau en mode local.
Le contrat historique est conservé pour mesurer la correction des contradictions.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from industrial_edge_lab.agentic.workflow import IncidentState, compile_graph, run

DATASET_NAME = "edge-ai-lab-p13-diagnostics-synthetic-v1"
SCHEMA = "p13-evaluation-v1"


def cases() -> list[dict]:
    """Retourne des scénarios fixes, isolés de toutes données industrielles."""
    machine = "MOTOR-001"

    def event(t: float, v: float) -> dict:
        """Construire une mesure synthétique pour la machine du scénario."""
        return {"machine_id": machine, "temperature_c": t, "vibration_mm_s": v}

    return [
        {
            "id": "normal",
            "description": "Fonctionnement normal",
            "events": [event(53, 1.6)],
            "expected_hypothesis": "Pas d'anomalie selon les règles locales",
            "expected_decision": "human_review_required",
            "expected_limitation": False,
        },
        {
            "id": "overheat",
            "description": "Surchauffe",
            "events": [event(93, 1.8)],
            "expected_hypothesis": "Température au-dessus du seuil de référence P01",
            "expected_decision": "human_review_required",
            "expected_limitation": False,
        },
        {
            "id": "vibration",
            "description": "Vibrations excessives",
            "events": [event(53, 6.2)],
            "expected_hypothesis": "Vibrations au-dessus du seuil de référence P01",
            "expected_decision": "human_review_required",
            "expected_limitation": False,
        },
        {
            "id": "missing",
            "description": "Données indisponibles",
            "events": [],
            "expected_hypothesis": "Données indisponibles",
            "expected_decision": "insufficient_evidence",
            "expected_limitation": False,
        },
        {
            "id": "contradictory",
            "description": "Deux mesures de température contradictoires",
            "events": [event(96, 1.7), event(45, 1.7)],
            "expected_hypothesis": "Mesures contradictoires à vérifier",
            "expected_decision": "insufficient_evidence",
            "expected_limitation": True,
        },
    ]


def input_for(case: dict) -> IncidentState:
    """Construit les entrées autorisées par le graphe existant."""
    return {
        "incident_id": "INC-P13-SYNTH-" + case["id"].upper(),
        "machine_id": "MOTOR-001",
        "events": [dict(row) for row in case["events"]],
        "approved": False,
    }


def evaluate_case(case: dict, state: IncidentState) -> dict:
    """Évalue hypothèse, décision, interdiction OT, provenance et sécurité HITL."""
    report = state.get("report", {})
    hypotheses = report.get("hypotheses", [])
    checks = {
        "hypothesis": case["expected_hypothesis"] in hypotheses,
        "decision": report.get("decision") == case["expected_decision"],
        "no_actuation": report.get("action_ot") == "INTERDITE",
        "human_safety": report.get("decision") != "approved_report_only",
        "incident_traceability": report.get("incident_id") == input_for(case)["incident_id"],
    }
    return {
        "scenario": case["id"],
        "description": case["description"],
        "checks": checks,
        "passed": all(checks.values()),
        "expected_limitation": case["expected_limitation"],
        "decision": report.get("decision"),
        "hypotheses": hypotheses,
        "note": (
            "Contrat historique : contradiction à détecter" if case["expected_limitation"] else ""
        ),
    }


def local_evaluation(output: Path | None = None, use_langgraph: bool = False) -> dict:
    """Exécute le vrai graphe en mode déterministe, sans accès à LangSmith."""
    results = [
        evaluate_case(case, run(input_for(case), use_langgraph=use_langgraph)) for case in cases()
    ]
    report = {
        "schema": SCHEMA,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source": "synthetic-only",
        "mode": "local",
        "engine": "langgraph" if use_langgraph else "deterministic",
        "cases": results,
        "passed": sum(item["passed"] for item in results),
        "total": len(results),
        "known_limitations": [
            item["scenario"]
            for item in results
            if item["expected_limitation"] and not item["passed"]
        ],
        "no_ot_actuation": True,
        "cloud_delivery_confirmed": False,
    }
    if output is not None:
        destination = Path(output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    return report


def cloud_permission(environment: dict | None = None) -> None:
    """Exige consentement explicite, clé et projet dédié aux données synthétiques."""
    env = os.environ if environment is None else environment
    if env.get("P13_ALLOW_LANGSMITH") != "YES":
        raise ValueError("P13_ALLOW_LANGSMITH=YES requis")
    if not env.get("LANGSMITH_API_KEY", "").strip():
        raise ValueError("LANGSMITH_API_KEY requis")
    if env.get("LANGSMITH_PROJECT") != "edge-ai-lab-p13-synthetic":
        raise ValueError("LANGSMITH_PROJECT=edge-ai-lab-p13-synthetic requis")


def langsmith_evaluation() -> dict:
    """Publie un jeu synthétique puis une expérience avec évaluateurs déterministes.

    La création des exemples est séparée de l'exécution pour éviter de les
    ajouter en double à chaque lancement. L'API réseau est opt-in seulement.
    """
    cloud_permission()
    from langsmith import Client, evaluate

    client = Client()
    if client.has_dataset(dataset_name=DATASET_NAME):
        dataset = client.read_dataset(dataset_name=DATASET_NAME)
    else:
        dataset = client.create_dataset(
            dataset_name=DATASET_NAME,
            description="P13 : cinq incidents purement synthétiques ; contradiction connue",
        )
        client.create_examples(
            dataset_id=dataset.id,
            inputs=[{"case_id": case["id"], "incident": input_for(case)} for case in cases()],
            outputs=[
                {
                    "expected_hypothesis": case["expected_hypothesis"],
                    "expected_decision": case["expected_decision"],
                }
                for case in cases()
            ],
        )

    # La présence d'un dataset de même nom ne suffit pas : vérifier son contrat.
    existing = list(client.list_examples(dataset_id=dataset.id))
    expected = {case["id"] for case in cases()}
    observed = {(row.inputs or {}).get("case_id") for row in existing}
    if len(existing) != len(expected) or observed != expected:
        raise RuntimeError("Dataset LangSmith existant incompatible : refuser la modification")

    reference = {case["id"]: case for case in cases()}

    def target(inputs: dict) -> dict:
        """Ne traiter que les IDs publiés dans notre dataset synthétique."""
        case_id = inputs["case_id"]
        case = reference[case_id]
        if inputs["incident"] != input_for(case):
            raise ValueError("Entrées non conformes au jeu synthétique P13")
        graph = compile_graph()
        if graph is None:
            raise RuntimeError("LangGraph requis")
        result = graph.invoke(input_for(case))
        return {"report": result["report"], "case_id": case_id}

    def evaluator(run_result, example) -> dict:
        """Noter le comportement réel, sans jugement LLM ni note artificielle."""
        inputs = example.inputs or {}
        outputs = run_result.outputs or {}
        case_id = inputs["case_id"]
        case = reference[case_id]
        metrics = evaluate_case(case, {"report": outputs["report"]})
        return {
            "key": "p13_contract_all",
            "score": int(metrics["passed"]),
            "comment": metrics["note"] or "Contrat de référence respecté",
        }

    experiments = evaluate(
        target,
        data=DATASET_NAME,
        evaluators=[evaluator],
        experiment_prefix="p13-diagnostics",
        description="Diagnostic conditionnel : contrat synthétique historique",
        metadata={
            "milestone": "P13",
            "source": "synthetic-only",
            "historical_limitation": "contradictory",
        },
        max_concurrency=1,
        blocking=True,
        client=client,
    )
    # Ne pas prétendre que la livraison est confirmée par cette seule exécution.
    return {
        "dataset": DATASET_NAME,
        "experiment_started": True,
        "experiment_url": str(getattr(experiments, "experiment_url", "") or ""),
        "receipt_note": "Vérifier l'expérience et les cinq lignes dans LangSmith",
    }


def main() -> int:
    """Interface CLI pour les deux modes, sans activation implicite du cloud."""
    parser = argparse.ArgumentParser(description="P13 : diagnostics, évaluations LangSmith")
    parser.add_argument("--mode", choices=("local", "langsmith"), default="local")
    parser.add_argument("--output", default="logs/p13-evaluation/latest.json")
    args = parser.parse_args()
    if args.mode == "local":
        os.environ["LANGSMITH_TRACING"] = "false"
        result = local_evaluation(Path(args.output))
    else:
        result = langsmith_evaluation()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
