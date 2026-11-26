"""Contrat LangChain Core pour un outil de télémétrie sans accès externe."""

from langchain_core.tools import tool

from industrial_edge_lab.agentic.workflow import IncidentState, read_telemetry


@tool
def telemetry_evidence(machine_id: str, events: list[dict]) -> dict:
    """Sélectionne au plus dix événements fournis pour la machine demandée, en lecture seule."""
    return read_telemetry({"machine_id": machine_id, "events": events})


def read_telemetry_node(state: IncidentState) -> dict:
    """Le graphe appelle explicitement l'outil ; aucun LLM ne choisit ses permissions."""
    result = telemetry_evidence.invoke(
        {"machine_id": state.get("machine_id", ""), "events": state.get("events", [])}
    )
    result["audit"] = state.get("audit", []) + result["audit"]
    return result
