"""Construcción del StateGraph: Orquestación Jerárquica Supervisor-Workers."""
from __future__ import annotations

import logging

from langgraph.graph import END, START, StateGraph

from ..agents.accountability_agent import accountability_agent_node
from ..agents.context_agent import context_agent_node
from ..agents.fairness_agent import fairness_agent_node
from ..agents.privacy_agent import privacy_agent_node
from ..agents.supervisor import consolidate_results_node, route_to_specialists, supervisor_node
from ..agents.transparency_agent import transparency_agent_node
from ..ontology.state import AuditState

logger = logging.getLogger(__name__)

SPECIALIST_NODES = (
    "fairness_agent",
    "transparency_agent",
    "accountability_agent",
    "privacy_agent",
)


def build_audit_graph():
    """
    Construye y compila el grafo dirigido con estado (Stateful Graph).

        Topología end-to-end:
            START -> supervisor -> context_agent   (precondición: Y* vs Y)
            context_agent --(fan-out condicional)--> {fairness, privacy,
                                                     accountability, transparency}_agent
        cada *_agent -> consolidator   (fan-in: LangGraph solo ejecuta
                                         `consolidator` cuando TODOS los
                                         agentes despachados terminaron su
                                         superstep; no requiere sincronización
                                         manual)
        consolidator -> END

        Se usa `add_conditional_edges` (en vez de 4 `add_edge` fijos desde
    supervisor) para que el fan-out esté gobernado por la decisión de
    negocio del Supervisor (`route_to_specialists`) y no hardcodeado en la
    topología -- una auditoría parcial futura (ej. solo Privacy) solo
    requiere cambiar `pending_dimensions`, no el grafo.

        `AuditState.messages` usa `operator.add` como reducer, por lo que los
        cuatro resultados escritos en paralelo se concatenan antes del fan-in.
    """
    graph = StateGraph(AuditState)

    graph.add_node("supervisor", supervisor_node)
    graph.add_node("context_agent", context_agent_node)
    graph.add_node("fairness_agent", fairness_agent_node)
    graph.add_node("transparency_agent", transparency_agent_node)
    graph.add_node("accountability_agent", accountability_agent_node)
    graph.add_node("privacy_agent", privacy_agent_node)
    graph.add_node("consolidator", consolidate_results_node)

    graph.add_edge(START, "supervisor")
    graph.add_edge("supervisor", "context_agent")
    graph.add_conditional_edges("context_agent", route_to_specialists, list(SPECIALIST_NODES))

    for node_name in SPECIALIST_NODES:
        graph.add_edge(node_name, "consolidator")

    graph.add_edge("consolidator", END)

    logger.info("GRAPH: topología compilada con %d nodos especialistas", len(SPECIALIST_NODES))
    return graph.compile()
