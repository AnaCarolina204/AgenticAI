"""Nodo Supervisor/Orquestador y nodo de consolidación (fan-in)."""
from __future__ import annotations

import logging

from ..ontology.enums import AuditStatus, EthicalDimension, RiskLevel
from ..ontology.messages import AgentCommunicationMessage
from ..ontology.state import AuditState

logger = logging.getLogger(__name__)

# Todas las dimensiones que el marco de Hoyos (2025) exige evaluar. Se
# define como constante de módulo (no como default mutable en la firma de
# una función) para que sea trivial de testear/importar desde otros módulos.
ALL_DIMENSIONS: list[EthicalDimension] = [
    EthicalDimension.FAIRNESS,
    EthicalDimension.TRANSPARENCY,
    EthicalDimension.ACCOUNTABILITY,
    EthicalDimension.PRIVACY,
]

# Mapa Dimensión -> nombre de nodo LangGraph. Vive junto al supervisor (y no
# en graph/build_graph.py) porque es el propio Supervisor quien "conoce" a
# sus workers en el patrón de Orquestación Jerárquica; el grafo solo cablea
# la topología, no decide el ruteo.
_NODE_BY_DIMENSION: dict[EthicalDimension, str] = {
    EthicalDimension.FAIRNESS: "fairness_agent",
    EthicalDimension.TRANSPARENCY: "transparency_agent",
    EthicalDimension.ACCOUNTABILITY: "accountability_agent",
    EthicalDimension.PRIVACY: "privacy_agent",
}

_RISK_ORDER: dict[RiskLevel, int] = {
    RiskLevel.LOW: 0,
    RiskLevel.MEDIUM: 1,
    RiskLevel.HIGH: 2,
    RiskLevel.CRITICAL: 3,
}


def supervisor_node(state: AuditState) -> dict:
    """
    Nodo Orquestador (Hierarchical Orchestration - Supervisor).

    Responsabilidad única: recibir el dataset de prueba y decidir QUÉ
    dimensiones éticas se auditan en esta ejecución. No calcula ninguna
    métrica él mismo (Separation of Concerns) -- ese conocimiento de
    dominio vive exclusivamente en cada agente especialista, que es
    reemplazable/testeable de forma independiente.
    """
    logger.info(
        "SUPERVISOR: dataset='%s' audit_id=%s -> distribuyendo tarea a %d dimensiones",
        state.dataset_reference,
        state.audit_id,
        len(ALL_DIMENSIONS),
    )

    return {
        "status": AuditStatus.IN_PROGRESS,
        "pending_dimensions": ALL_DIMENSIONS,
    }


def route_to_specialists(state: AuditState) -> list[str]:
    """
    Conditional edge: traduce `pending_dimensions` (decisión de negocio) a
    nombres de nodo (decisión de topología del grafo).

    Devolver una LISTA de nodos hace que LangGraph los despache a todos en
    el mismo superstep (fan-out paralelo real, no secuencial), lo que
    materializa el patrón Supervisor-Workers. Dejarlo condicionado a
    `pending_dimensions` -- en vez de hardcodear los 4 nodos en el grafo --
    permite en el futuro auditorías parciales (ej. solo Privacy) sin tocar
    la topología, solo la decisión del Supervisor.
    """
    return [_NODE_BY_DIMENSION[dimension] for dimension in state.pending_dimensions]


def consolidate_results_node(state: AuditState) -> dict:
    """
    Nodo de consolidación (fan-in).

    LangGraph solo ejecuta este nodo cuando TODOS los workers conectados a
    él han terminado su superstep (sincronización automática del modelo de
    ejecución de LangGraph, inspirado en Pregel/BSP), por lo que aquí es
    seguro asumir que `state.messages` ya contiene el mensaje de cada
    dimensión que fue despachada -- no se requiere polling ni locks
    manuales para esperar a los 4 agentes.
    """
    overall_risk = _determine_overall_risk(state.messages)
    context = state.context_analysis
    if context is not None:
        # El riesgo del dominio/encuadre también puede invalidar la auditoría.
        context_risk = RiskLevel(context["risk_level"])
        if _RISK_ORDER[context_risk] > _RISK_ORDER[overall_risk]:
            overall_risk = context_risk
    risk_by_dimension = _group_risk_by_dimension(state.messages)

    report = {
        "audit_id": str(state.audit_id),
        "dataset_reference": state.dataset_reference,
        # Se deriva de `completed_dimensions` (ya deduplicado por su propio
        # reducer) y no de `messages`, porque un agente podrá a futuro
        # reportar VARIOS mensajes para la misma dimensión (ej. Fairness
        # evaluando Equidad, No Discriminación y Reducción de Prejuicios
        # como hallazgos separados) sin que eso duplique la dimensión aquí.
        "dimensions_evaluated": [d.value for d in state.completed_dimensions],
        "overall_risk_level": overall_risk.value,
        "risk_by_dimension": risk_by_dimension,
        "context": context,
        "findings": [m.model_dump(mode="json") for m in state.messages],
        "errors": list(state.error_log),
    }

    # Versión en palabras simples (determinista, a partir de las cifras reales de los hallazgos).
    from ..explain import build_plain_report

    report["plain_language"] = build_plain_report(report)

    logger.info(
        "CONSOLIDATOR: audit_id=%s riesgo_global=%s hallazgos=%d errores=%d",
        state.audit_id, overall_risk.value, len(state.messages), len(state.error_log),
    )

    return {
        "status": AuditStatus.COMPLETED,
        "final_report": report,
    }


def _determine_overall_risk(messages: list[AgentCommunicationMessage]) -> RiskLevel:
    """El riesgo global de la auditoría es el máximo entre las 4 dimensiones:
    una sola dimensión CRITICAL invalida el dataset aunque las otras 3 sean LOW."""
    if not messages:
        return RiskLevel.LOW
    return max((m.risk_level for m in messages), key=lambda level: _RISK_ORDER[level])


def _group_risk_by_dimension(messages: list[AgentCommunicationMessage]) -> dict[str, str]:
    """
    Riesgo máximo por dimensión (en vez de un único riesgo global).

    Hoy cada agente emite un solo mensaje por dimensión, así que esto es
    equivalente a leer `risk_level` directamente. Pero en cuanto un agente
    reporte varios criterios de una misma dimensión como mensajes separados
    (ej. Fairness: Equidad + No Discriminación + Reducción de Prejuicios),
    el riesgo de "Fairness" debe ser el máximo entre esos hallazgos, igual
    que `_determine_overall_risk` lo es entre dimensiones -- este grupo por
    dimensión evita tener que rehacer esa lógica de agregación cuando eso
    ocurra.
    """
    grouped: dict[str, RiskLevel] = {}
    for message in messages:
        dimension = message.ethical_dimension.value
        current = grouped.get(dimension)
        if current is None or _RISK_ORDER[message.risk_level] > _RISK_ORDER[current]:
            grouped[dimension] = message.risk_level
    return {dimension: risk.value for dimension, risk in grouped.items()}
