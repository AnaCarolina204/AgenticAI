"""Grafo del sistema: hoy, un único nodo (el Agente de Contexto)."""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from ..capa1_contexto.agente import context_agent_node
from ..capa2_verificacion.sesgos.orquestador import CHECK_NODES, bias_consolidator_node, bias_planner_node, route_checks
from ..capa2_verificacion.sesgos.condicionada.agente import conditional_disparity_agent_node
from ..capa2_verificacion.sesgos.disparidad.agente import disparity_agent_node
from ..capa2_verificacion.sesgos.disparidad_errores.agente import error_disparity_agent_node
from ..capa2_verificacion.privacidad.minimizacion.agente import minimization_agent_node
from ..capa3_gobernanza.agente import governance_reporter_node, start_clock_node
from ..capa2_verificacion.sesgos.faltantes.agente import missingness_agent_node
from ..capa2_verificacion.cuantitativa.agente import quantitative_evaluator_node
from ..capa2_verificacion.privacidad.reidentificacion.agente import reidentification_agent_node
from ..nucleo.ontologia.estado import AuditState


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


def build_audit_graph():
    """
    START -> context_agent -> bias_planner -> [disparity_agent | conditional_disparity_agent | missingness_agent | error_disparity_agent] (en paralelo) -> bias_consolidator, y en paralelo reidentification_agent, minimization_agent y quantitative_evaluator; las cuatro ramas confluyen en governance_reporter -> END.

    Capa 1 (contexto, sin mirar datos) y dimensión de sesgos de la Capa 2 (verificadores con los datos). El orquestador
    planifica, y al final contrasta lo que sospechaba la Capa 1 con lo que midieron los verificadores. Los verificadores
    corren aunque el agente de contexto se omita o falle: no dependen de que la Capa 1 acierte.
    """
    graph = StateGraph(AuditState)
    graph.add_node("start_clock", start_clock_node)
    graph.add_node("context_agent", context_agent_node)
    graph.add_node("bias_planner", bias_planner_node)
    graph.add_node("disparity_agent", disparity_agent_node)
    graph.add_node("conditional_disparity_agent", conditional_disparity_agent_node)
    graph.add_node("missingness_agent", missingness_agent_node)
    graph.add_node("error_disparity_agent", error_disparity_agent_node)
    graph.add_node("bias_consolidator", bias_consolidator_node)
    graph.add_node("reidentification_agent", reidentification_agent_node)
    graph.add_node("minimization_agent", minimization_agent_node)
    graph.add_node("quantitative_evaluator", quantitative_evaluator_node)
    graph.add_node("governance_reporter", governance_reporter_node)
    graph.add_edge(START, "start_clock")  # la latencia se mide desde aquí, antes de la Capa 1
    graph.add_edge("start_clock", "context_agent")
    graph.add_edge("context_agent", "bias_planner")
    graph.add_edge("context_agent", "reidentification_agent")  # dimensión de privacidad, en paralelo con la de sesgos
    graph.add_edge("context_agent", "minimization_agent")
    graph.add_conditional_edges("bias_planner", route_checks, CHECK_NODES)
    for node in CHECK_NODES:
        graph.add_edge(node, "bias_consolidator")
    graph.add_edge("context_agent", "quantitative_evaluator")  # ejecuta con los datos el plan de la Capa 1 (si lo hay)
    # Capa 3: confluencia de las tres ramas (espera a TODAS, así la latencia que mide cubre toda la auditoría).
    graph.add_edge(["bias_consolidator", "reidentification_agent", "minimization_agent", "quantitative_evaluator"], "governance_reporter")
    graph.add_edge("governance_reporter", END)
    return graph.compile()
