"""Session interactive locale, sans action OT ni transmission distante."""

from uuid import uuid4

from langgraph.types import Command
from langsmith import tracing_context

from industrial_edge_lab.agentic.workflow import IncidentState, compile_graph


class DiagnosticSession:
    """Un thread isolé par incident ; état conservé en mémoire du processus."""

    def __init__(self) -> None:
        self.graph = compile_graph(interactive=True)
        if self.graph is None:
            raise RuntimeError("LangGraph requis")
        self.config = {"configurable": {"thread_id": uuid4().hex}}
        self.started = False
        self.pending = False

    def start(self, incident: IncidentState) -> dict:
        """Démarrer une seule fois le diagnostic local et mémoriser une éventuelle pause."""
        if self.started:
            raise RuntimeError("Session déjà démarrée")
        self.started = True
        # Ne transmettre que les données autorisées au graphe.
        # Les accès explicites permettent leur vérification statique par Mypy.
        payload: IncidentState = {}
        if "incident_id" in incident:
            payload["incident_id"] = incident["incident_id"]
        if "machine_id" in incident:
            payload["machine_id"] = incident["machine_id"]
        if "events" in incident:
            payload["events"] = incident["events"]
        with tracing_context(enabled=False):
            result = self.graph.invoke(payload, self.config)
        self.pending = bool(result.get("__interrupt__"))
        return result

    def resume(self, approved: bool) -> dict:
        """Reprendre le même thread après une décision booléenne, sans action OT."""
        if not self.pending or type(approved) is not bool:
            raise ValueError("Aucune validation en attente ou décision non booléenne")
        with tracing_context(enabled=False):
            result = self.graph.invoke(Command(resume=approved), self.config)
        self.pending = bool(result.get("__interrupt__"))
        return result
