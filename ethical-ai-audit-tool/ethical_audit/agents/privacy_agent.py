"""Agente especialista: Privacidad (Privacy)."""
from __future__ import annotations

import logging
from typing import Any

from ..common.risk_classification import classify_risk_level
from ..ontology.enums import AgentRole, EthicalDimension, RiskLevel
from ..ontology.messages import AgentCommunicationMessage, MessageHeader
from ..ontology.state import AuditState
from ..tools.privacy_tools import (
    calculate_k_anonymity,
    detect_pii_entities,
    generate_privacy_prescription,
)
from .common import audit_node_guard, generate_reasoning_chain, not_evaluated, require_metadata

logger = logging.getLogger(__name__)

# Mismo umbral que el PoC original: por encima de 5% de filas con PII
# detectada sin enmascarar se considera indicio de riesgo relevante.
PII_EXPOSURE_THRESHOLD = 0.05

# Estándar de la literatura de k-anonimidad (Sweeney, 2002): k < 5 se
# considera insuficiente para prevenir reidentificación por cruce con
# fuentes externas.
K_ANONYMITY_THRESHOLD = 5.0

# Riesgo del criterio "Privacy Prescription" según cuántas de las 2 reglas
# incumple (PII sin enmascarar, k-anonimidad insuficiente). Con solo 2
# reglas posibles se escala directo a HIGH desde la primera violación (a
# diferencia de Fairness/3 reglas, que pasa por MEDIUM): una sola violación
# de privacidad ya implica exposición real de datos personales o riesgo de
# reidentificación, no un indicio estadístico parcial.
_PRESCRIPTION_RISK_BY_VIOLATION_COUNT: dict[int, RiskLevel] = {
    0: RiskLevel.LOW,
    1: RiskLevel.HIGH,
}
_PRESCRIPTION_RISK_DEFAULT = RiskLevel.CRITICAL  # 2 violaciones (ambas reglas incumplidas)


@audit_node_guard(AgentRole.PRIVACY_AGENT)
def privacy_agent_node(state: AuditState) -> dict:
    """
    Evalúa 3 criterios de Privacidad (Pre-modelo): detección de PII
    (Presidio), k-anonimidad (pandas) y una prescripción determinista que
    NO modifica el dataset -- solo diagnostica los 2 hallazgos anteriores y
    prescribe una receta de mitigación si aplica.

    Cada criterio se reporta como un `AgentCommunicationMessage`
    independiente: `messages` tiene reducer `operator.add`, así que los 3
    se acumulan en el estado sin pisarse entre sí ni con los mensajes de los
    otros 3 agentes que corren en paralelo en el mismo superstep.
    """
    metadata = state.dataset_metadata
    notes: list[str] = []
    pii_message = pii_result = k_anonymity_message = k_result = None

    if metadata.get("pii_text_columns"):
        pii_message, pii_result = _evaluate_pii_detection(state)
    else:
        notes.append(not_evaluated(AgentRole.PRIVACY_AGENT, "pii_detection", "no se declaró pii_text_columns."))
    if metadata.get("quasi_identifiers"):
        k_anonymity_message, k_result = _evaluate_k_anonymity(state)
    else:
        notes.append(not_evaluated(AgentRole.PRIVACY_AGENT, "k_anonymity", "no se declaró quasi_identifiers."))

    if pii_result is None and k_result is None:
        # Sin ningún insumo no hay nada que diagnosticar: no se marca la dimensión como evaluada.
        return {"error_log": notes}

    # La prescripción exige ambos resultados: el criterio omitido se sustituye por uno neutro (sin hallazgo).
    prescription_message = _evaluate_privacy_prescription(
        state,
        pii_result or {"metric_value": 0.0, "entities_by_column": {}},
        k_result or {"metric_value": float("inf"), "quasi_identifiers": [], "quasi_identifier_dtypes": {}},
    )

    findings = [m for m in (pii_message, k_anonymity_message, prescription_message) if m is not None]

    for message in findings:
        logger.info(
            "PRIVACY_AGENT: criterio=%s riesgo=%s métrica=%s",
            message.metric_name, message.risk_level.value, message.metric_value,
        )

    update: dict = {"messages": findings, "completed_dimensions": [EthicalDimension.PRIVACY]}
    if notes:
        update["error_log"] = notes
    return update


def _evaluate_pii_detection(state: AuditState) -> tuple[AgentCommunicationMessage, dict[str, Any]]:
    """
    Criterio: PII_Detection -- exposición de información personal identificable
    sin enmascarar, detectada con Presidio (modelo `es_core_news_lg`).

    `text_columns` (default a columnas típicas de identidad) son las
    columnas de texto libre que se escanean en busca de entidades PII
    (nombres, correos, teléfonos, documentos de identidad). El umbral
    `PII_EXPOSURE_THRESHOLD=0.05` proviene del PoC original del proyecto:
    más de 5% de filas con PII detectada ya se considera indicio relevante
    de exposición, dado que en un dataset bien anonimizado ese porcentaje
    debería ser prácticamente cero. Devuelve el mensaje y el `tool_result`
    crudo, reutilizado por `_evaluate_privacy_prescription`.
    """
    text_columns = require_metadata(state.dataset_metadata, "pii_text_columns")

    tool_result = detect_pii_entities.invoke(
        {"dataset_reference": state.dataset_reference, "text_columns": text_columns}
    )

    metric_value = tool_result["metric_value"]
    risk_level = classify_risk_level(metric_value, PII_EXPOSURE_THRESHOLD, higher_is_worse=True)

    reasoning_chain = generate_reasoning_chain(
        dimension_label="Privacidad (PII Detection)",
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        threshold=PII_EXPOSURE_THRESHOLD,
        risk_level=risk_level.value,
    )
    reasoning_chain.append(
        f"5. Entidades detectadas por columna (Presidio, es_core_news_lg): "
        f"{tool_result['entities_by_column']}."
    )

    message = AgentCommunicationMessage(
        header=MessageHeader(
            sender=AgentRole.PRIVACY_AGENT, receiver=AgentRole.SUPERVISOR, correlation_id=state.audit_id
        ),
        ethical_dimension=EthicalDimension.PRIVACY,
        risk_level=risk_level,
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        reference_threshold=PII_EXPOSURE_THRESHOLD,
        description=(
            f"{tool_result['rows_with_pii']} de {tool_result['rows_scanned']} filas "
            f"({metric_value * 100:.1f}%) tienen al menos 1 entidad PII detectada en "
            f"{text_columns} ({tool_result['total_entities_detected']} entidades en total)."
        ),
        reasoning_chain=reasoning_chain,
        evidence={
            "text_columns": list(text_columns), "rows_scanned": tool_result["rows_scanned"],
            "rows_with_pii": tool_result["rows_with_pii"],
            "entities_by_column": tool_result["entities_by_column"],
        },
    )
    return message, tool_result


def _evaluate_k_anonymity(state: AuditState) -> tuple[AgentCommunicationMessage, dict[str, Any]]:
    """
    Criterio: k_Anonymity -- riesgo de reidentificación por cruce de
    cuasi-identificadores (Sweeney, 2002).

    `quasi_identifiers` (default a atributos demográficos típicos) son las
    columnas que, combinadas, podrían identificar a un individuo aunque
    ninguna por separado sea PII directa (ej. edad + género + código postal).
    `K_ANONYMITY_THRESHOLD=5.0` es el mínimo tamaño de grupo de equivalencia
    aceptado en la literatura de k-anonimidad. Devuelve el mensaje y el
    `tool_result` crudo, reutilizado por `_evaluate_privacy_prescription`.
    """
    quasi_identifiers = require_metadata(state.dataset_metadata, "quasi_identifiers")

    tool_result = calculate_k_anonymity.invoke(
        {
            "dataset_reference": state.dataset_reference,
            "quasi_identifiers": quasi_identifiers,
            "k_threshold": int(K_ANONYMITY_THRESHOLD),
        }
    )

    metric_value = tool_result["metric_value"]
    # higher_is_worse=False: un k_min GRANDE es deseable (más anonimato); el
    # riesgo aumenta cuando el grupo de equivalencia más pequeño cae por
    # debajo del umbral. A diferencia de Disparate Impact, aquí no hay un
    # lado "demasiado alto" igual de malo, así que no hace falta la
    # clasificación logarítmica simétrica usada en Fairness.
    risk_level = classify_risk_level(metric_value, K_ANONYMITY_THRESHOLD, higher_is_worse=False)

    reasoning_chain = generate_reasoning_chain(
        dimension_label="Privacidad (k-Anonymity)",
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        threshold=K_ANONYMITY_THRESHOLD,
        risk_level=risk_level.value,
    )
    reasoning_chain.append(
        f"5. Grupo de equivalencia más pequeño definido por {tool_result['smallest_group_values']} "
        f"-- {tool_result['violating_records']} de {tool_result['total_records']} registros "
        f"pertenecen a grupos con k < {tool_result['k_threshold']}."
    )

    message = AgentCommunicationMessage(
        header=MessageHeader(
            sender=AgentRole.PRIVACY_AGENT, receiver=AgentRole.SUPERVISOR, correlation_id=state.audit_id
        ),
        ethical_dimension=EthicalDimension.PRIVACY,
        risk_level=risk_level,
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        reference_threshold=K_ANONYMITY_THRESHOLD,
        description=(
            f"k_min={int(metric_value)} sobre cuasi-identificadores {quasi_identifiers} "
            f"-- {tool_result['violating_records']} registros en grupos por debajo de "
            f"k={tool_result['k_threshold']}."
        ),
        reasoning_chain=reasoning_chain,
        evidence={
            "quasi_identifiers": list(quasi_identifiers), "k_threshold": tool_result["k_threshold"],
            "total_records": tool_result["total_records"], "violating_records": tool_result["violating_records"],
            "equivalence_class_count": tool_result["equivalence_class_count"],
        },
    )
    return message, tool_result


def _evaluate_privacy_prescription(
    state: AuditState, pii_result: dict[str, Any], k_result: dict[str, Any]
) -> AgentCommunicationMessage:
    """
    Criterio: Privacy_Prescription -- motor de PRESCRIPCIÓN determinista, no
    de medición: no reanonimiza ni modifica el dataset, solo diagnostica
    `pii_result` y `k_result` contra las 2 reglas normativas y arma una
    recomendación + receta de mitigación cuando corresponde.

    El riesgo se resuelve con la tabla `_PRESCRIPTION_RISK_BY_VIOLATION_COUNT`
    (no con `classify_risk_level`, que exige una razón metric_value/threshold
    y aquí el insumo es un conteo de violaciones 0-2). A diferencia de
    Fairness (3 reglas, escala gradual), con solo 2 reglas posibles ya la
    primera violación se clasifica HIGH: una sola violación de privacidad
    implica exposición real de datos personales o riesgo de reidentificación
    concreto, no un indicio estadístico parcial.
    """
    prescription = generate_privacy_prescription.invoke({"pii_result": pii_result, "k_result": k_result})

    violation_count = len(prescription["violaciones"])
    risk_level = _PRESCRIPTION_RISK_BY_VIOLATION_COUNT.get(violation_count, _PRESCRIPTION_RISK_DEFAULT)

    reasoning_chain = [
        "1. Dimensión ética evaluada: Privacy Prescription -- motor de prescripción, "
        "no de medición: no reanoniza ni toca el dataset.",
        "2. Insumos: los 2 hallazgos ya calculados (PII Detection, k-Anonymity).",
        "3. Reglas evaluadas: PII detectada sin enmascarar (tolerancia cero), "
        "k_min < 5 (Sweeney, 2002).",
        f"4. Violaciones detectadas: {violation_count} -> "
        f"{[v['regla'] for v in prescription['violaciones']]}.",
        f"5. Estado='{prescription['status']}' -> nivel de riesgo clasificado: {risk_level.value}.",
    ]

    return AgentCommunicationMessage(
        header=MessageHeader(
            sender=AgentRole.PRIVACY_AGENT, receiver=AgentRole.SUPERVISOR, correlation_id=state.audit_id
        ),
        ethical_dimension=EthicalDimension.PRIVACY,
        risk_level=risk_level,
        metric_name="privacy_prescription_violation_count",
        metric_value=float(violation_count),
        reference_threshold=0.0,
        description=prescription["recomendacion_ejecutiva"],
        reasoning_chain=reasoning_chain,
        remediation_recipe=prescription["code_recipe"],
        evidence={
            "violations": [v["regla"] for v in prescription["violaciones"]],
            "checks_evaluated": int(bool(pii_result["entities_by_column"] or pii_result["metric_value"]))
            + int(k_result["metric_value"] != float("inf")),
        },
    )
