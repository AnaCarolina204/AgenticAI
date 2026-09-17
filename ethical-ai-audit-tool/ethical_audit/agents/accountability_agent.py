"""Agente especialista: Responsabilidad (Accountability)."""
from __future__ import annotations

import logging

from ..common.risk_classification import classify_risk_level
from ..ontology.enums import AgentRole, EthicalDimension
from ..ontology.messages import AgentCommunicationMessage, MessageHeader
from ..ontology.state import AuditState
from ..tools.accountability_tools import calculate_data_quality_score
from .common import audit_node_guard, generate_reasoning_chain

logger = logging.getLogger(__name__)

# Umbral mínimo de calidad/trazabilidad de datos exigido (90% de
# "Expectations" superadas) para considerar el dataset suficientemente
# gobernado como para sustentar decisiones responsables sobre él.
DATA_QUALITY_THRESHOLD = 0.90


@audit_node_guard(AgentRole.ACCOUNTABILITY_AGENT)
def accountability_agent_node(state: AuditState) -> dict:
    """Evalúa calidad, completitud y linaje de los datos como condición
    habilitante para poder atribuir responsabilidad sobre decisiones basadas en ellos."""
    suite = state.dataset_metadata.get("expectation_suite", "default_suite")

    tool_result = calculate_data_quality_score.invoke(
        {"dataset_reference": state.dataset_reference, "expectation_suite": suite}
    )

    metric_value = tool_result["metric_value"]
    risk_level = classify_risk_level(metric_value, DATA_QUALITY_THRESHOLD, higher_is_worse=False)

    reasoning_chain = generate_reasoning_chain(
        dimension_label="Responsabilidad (Accountability)",
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        threshold=DATA_QUALITY_THRESHOLD,
        risk_level=risk_level.value,
    )

    message = AgentCommunicationMessage(
        header=MessageHeader(
            sender=AgentRole.ACCOUNTABILITY_AGENT,
            receiver=AgentRole.SUPERVISOR,
            correlation_id=state.audit_id,
        ),
        ethical_dimension=EthicalDimension.ACCOUNTABILITY,
        risk_level=risk_level,
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        reference_threshold=DATA_QUALITY_THRESHOLD,
        description=(
            f"Suite de validación '{tool_result['expectation_suite']}' con tasa de éxito "
            f"de {metric_value * 100:.1f}%."
        ),
        reasoning_chain=reasoning_chain,
    )

    logger.info("ACCOUNTABILITY_AGENT: riesgo=%s métrica=%s", risk_level.value, metric_value)

    return {
        "messages": [message],
        "completed_dimensions": [EthicalDimension.ACCOUNTABILITY],
    }
