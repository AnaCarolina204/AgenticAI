"""Agente especialista: Privacidad (Privacy)."""
from __future__ import annotations

import logging

from ..common.risk_classification import classify_risk_level
from ..ontology.enums import AgentRole, EthicalDimension
from ..ontology.messages import AgentCommunicationMessage, MessageHeader
from ..ontology.state import AuditState
from ..tools.privacy_tools import detect_pii_exposure_rate
from .common import audit_node_guard, generate_reasoning_chain

logger = logging.getLogger(__name__)

# Umbral máximo tolerado de exposición de PII sin enmascarar (5%).
PII_EXPOSURE_THRESHOLD = 0.05


@audit_node_guard(AgentRole.PRIVACY_AGENT)
def privacy_agent_node(state: AuditState) -> dict:
    """Evalúa la exposición de Información de Identificación Personal (PII) no enmascarada."""
    categories = state.dataset_metadata.get("pii_categories", "PERSON,EMAIL,PHONE")

    tool_result = detect_pii_exposure_rate.invoke(
        {"dataset_reference": state.dataset_reference, "pii_categories": categories}
    )

    metric_value = tool_result["metric_value"]
    risk_level = classify_risk_level(metric_value, PII_EXPOSURE_THRESHOLD, higher_is_worse=True)

    reasoning_chain = generate_reasoning_chain(
        dimension_label="Privacidad (Privacy)",
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        threshold=PII_EXPOSURE_THRESHOLD,
        risk_level=risk_level.value,
    )

    message = AgentCommunicationMessage(
        header=MessageHeader(
            sender=AgentRole.PRIVACY_AGENT,
            receiver=AgentRole.SUPERVISOR,
            correlation_id=state.audit_id,
        ),
        ethical_dimension=EthicalDimension.PRIVACY,
        risk_level=risk_level,
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        reference_threshold=PII_EXPOSURE_THRESHOLD,
        description=(
            f"Tasa de exposición de PII no enmascarada: {metric_value * 100:.1f}% sobre "
            f"categorías {tool_result['pii_categories']}."
        ),
        reasoning_chain=reasoning_chain,
    )

    logger.info("PRIVACY_AGENT: riesgo=%s métrica=%s", risk_level.value, metric_value)

    return {
        "messages": [message],
        "completed_dimensions": [EthicalDimension.PRIVACY],
    }
