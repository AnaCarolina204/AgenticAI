"""Grafo del sistema: hoy, un único nodo (el Agente de Contexto)."""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from ..agents.context_agent import context_agent_node
from ..ontology.state import AuditState


def build_context_graph():
    """
    START -> context_agent -> END.

    El agente de contexto es la primera capa: audita la formulación del problema (Y* vs Y) y clasifica
    el riesgo del dominio. Las capas siguientes se añadirán como nodos después de este.
    """
    graph = StateGraph(AuditState)
    graph.add_node("context_agent", context_agent_node)
    graph.add_edge(START, "context_agent")
    graph.add_edge("context_agent", END)
    return graph.compile()
