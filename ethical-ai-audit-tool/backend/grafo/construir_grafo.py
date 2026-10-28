"""Grafo del sistema: hoy, un único nodo (el Agente de Contexto)."""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from ..capa1_contexto.agente import context_agent_node
from ..capa2_verificadores.sesgos.orquestador import CHECK_NODES, bias_consolidator_node, bias_planner_node, route_checks
from ..capa2_verificadores.sesgos.condicionada.agente import conditional_disparity_agent_node
from ..capa2_verificadores.sesgos.disparidad_tasas.agente import disparity_agent_node
from ..capa2_verificadores.sesgos.mitigacion.agente import mitigation_agent_node
from ..capa2_verificadores.sesgos.disparidad_errores.agente import error_disparity_agent_node
from ..capa2_verificadores.privacidad.minimizacion.agente import minimization_agent_node
from ..capa2_verificadores.privacidad.sensibilidad_qi.agente import qi_sensitivity_agent_node
from ..capa2_verificadores.privacidad.diversidad_l.agente import l_diversity_agent_node
from ..capa2_verificadores.privacidad.simulacion_anonimizacion.agente import anonymization_simulation_agent_node
from ..capa3_dictamen.agente import governance_reporter_node, start_clock_node
from ..capa2_verificadores.sesgos.faltantes.agente import missingness_agent_node
from ..capa2_verificadores.cuantitativa.agente import quantitative_evaluator_node
from ..capa2_verificadores.privacidad.reidentificacion.agente import reidentification_agent_node
from ..capa2_verificadores.explicabilidad.agente import explainability_agent_node
from ..capa2_verificadores.gobernanza.agente import governance_risk_agent_node
from ..orquestador_raiz.orquestador import root_orchestrator_node
from ..orquestador_raiz.planificador import audit_planner_node
from .cronometro import timed
from .estado import AuditState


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
    START -> context_agent -> bias_planner -> [disparity_agent | conditional_disparity_agent | missingness_agent | error_disparity_agent] (en paralelo) -> bias_consolidator, y en paralelo reidentification_agent, minimization_agent y quantitative_evaluator; y explainability_agent (módulo opcional); mitigation_agent corre después de bias_consolidator (módulo opcional); las cinco ramas confluyen en governance_risk_agent (módulo opcional) -> root_orchestrator -> governance_reporter -> END.

    Capa 1 (contexto, sin mirar datos) y dimensión de sesgos de la Capa 2 (verificadores con los datos). El orquestador
    planifica, y al final contrasta lo que sospechaba la Capa 1 con lo que midieron los verificadores. Los verificadores
    corren aunque el agente de contexto se omita o falle: no dependen de que la Capa 1 acierte.
    """
    graph = StateGraph(AuditState)
    graph.add_node("start_clock", timed("start_clock", start_clock_node))
    graph.add_node("audit_planner", timed("audit_planner", audit_planner_node))
    graph.add_node("context_agent", timed("context_agent", context_agent_node))
    graph.add_node("bias_planner", timed("bias_planner", bias_planner_node))
    graph.add_node("disparity_agent", timed("disparity_agent", disparity_agent_node))
    graph.add_node("conditional_disparity_agent", timed("conditional_disparity_agent", conditional_disparity_agent_node))
    graph.add_node("missingness_agent", timed("missingness_agent", missingness_agent_node))
    graph.add_node("error_disparity_agent", timed("error_disparity_agent", error_disparity_agent_node))
    graph.add_node("bias_consolidator", timed("bias_consolidator", bias_consolidator_node))
    graph.add_node("reidentification_agent", timed("reidentification_agent", reidentification_agent_node))
    graph.add_node("minimization_agent", timed("minimization_agent", minimization_agent_node))
    graph.add_node("quantitative_evaluator", timed("quantitative_evaluator", quantitative_evaluator_node))
    graph.add_node("explainability_agent", timed("explainability_agent", explainability_agent_node))  # módulo opcional (nucleo/modulos.py)
    graph.add_node("mitigation_agent", timed("mitigation_agent", mitigation_agent_node))  # módulo opcional: propone reponderar si hay brecha
    graph.add_node("qi_sensitivity_agent", timed("qi_sensitivity_agent", qi_sensitivity_agent_node))  # módulos opcionales de privacidad: corren en paralelo con la reidentificación
    graph.add_node("l_diversity_agent", timed("l_diversity_agent", l_diversity_agent_node))
    graph.add_node("anonymization_simulation_agent", timed("anonymization_simulation_agent", anonymization_simulation_agent_node))
    graph.add_node("governance_risk_agent", timed("governance_risk_agent", governance_risk_agent_node))  # módulo opcional: corre después de las demás ramas
    graph.add_node("root_orchestrator", timed("root_orchestrator", root_orchestrator_node))
    graph.add_node("governance_reporter", timed("governance_reporter", governance_reporter_node))
    graph.add_edge(START, "start_clock")  # la latencia se mide desde aquí, antes de la Capa 1
    graph.add_edge("start_clock", "audit_planner")  # el plan previo: qué se puede evaluar con lo declarado
    graph.add_edge("audit_planner", "context_agent")
    graph.add_edge("context_agent", "bias_planner")
    graph.add_edge("context_agent", "reidentification_agent")  # dimensión de privacidad, en paralelo con la de sesgos
    graph.add_edge("context_agent", "minimization_agent")
    graph.add_edge("context_agent", "qi_sensitivity_agent")  # módulos opcionales de privacidad, en paralelo
    graph.add_edge("context_agent", "l_diversity_agent")
    graph.add_edge("context_agent", "anonymization_simulation_agent")
    graph.add_edge("context_agent", "explainability_agent")  # módulo opcional de explicabilidad, en paralelo
    graph.add_conditional_edges("bias_planner", route_checks, CHECK_NODES)
    for node in CHECK_NODES:
        graph.add_edge(node, "bias_consolidator")
    graph.add_edge("context_agent", "quantitative_evaluator")  # ejecuta con los datos el plan de la Capa 1 (si lo hay)
    # Orquestador raíz y Capa 3: confluencia de las ramas (espera a TODAS, así la latencia que mide cubre toda la auditoría).
    graph.add_edge("bias_consolidator", "mitigation_agent")  # la mitigación va después de la disparidad condicionada: si la brecha se explica por factores legítimos, lo dice
    graph.add_edge(["mitigation_agent", "reidentification_agent", "minimization_agent", "quantitative_evaluator", "explainability_agent", "qi_sensitivity_agent", "l_diversity_agent", "anonymization_simulation_agent"], "governance_risk_agent")
    graph.add_edge("governance_risk_agent", "root_orchestrator")  # gobernanza arma el registro de riesgos con los hallazgos de todas las ramas
    graph.add_edge("root_orchestrator", "governance_reporter")
    graph.add_edge("governance_reporter", END)
    return graph.compile()
