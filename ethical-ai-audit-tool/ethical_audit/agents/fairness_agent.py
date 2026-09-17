"""Agente especialista: Equidad (Fairness)."""
from __future__ import annotations

import logging

from ..common.risk_classification import classify_risk_level
from ..ontology.enums import AgentRole, EthicalDimension
from ..ontology.messages import AgentCommunicationMessage, MessageHeader
from ..ontology.state import AuditState
from ..tools.fairness_tools import calculate_demographic_parity_difference
from .common import audit_node_guard, generate_reasoning_chain

logger = logging.getLogger(__name__)

# Umbral de referencia habitual en literatura de Fairlearn: por encima de
# 0.10 (10 p.p.) de diferencia de paridad demográfica se considera indicio
# de sesgo relevante entre subgrupos del atributo sensible.
DEMOGRAPHIC_PARITY_THRESHOLD = 0.10


@audit_node_guard(AgentRole.FAIRNESS_AGENT)
def fairness_agent_node(state: AuditState) -> dict:
    """
    Materializa el patrón Tool Use / Function Calling: en vez de que un LLM
    "calcule" la métrica -- lo cual sería no determinista y no auditable --
    se invoca una herramienta Python determinista y el agente se limita a
    interpretar/narrar su resultado (ver `generate_reasoning_chain`).
    """
    sensitive_attribute = state.dataset_metadata.get("sensitive_attribute", "gender")

    tool_result = calculate_demographic_parity_difference.invoke(
        {"dataset_reference": state.dataset_reference, "sensitive_attribute": sensitive_attribute}
    )

    metric_value = tool_result["metric_value"]
    risk_level = classify_risk_level(metric_value, DEMOGRAPHIC_PARITY_THRESHOLD, higher_is_worse=True)

    reasoning_chain = generate_reasoning_chain(
        dimension_label="Equidad (Fairness)",
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        threshold=DEMOGRAPHIC_PARITY_THRESHOLD,
        risk_level=risk_level.value,
    )

    message = AgentCommunicationMessage(
        header=MessageHeader(
            sender=AgentRole.FAIRNESS_AGENT,
            receiver=AgentRole.SUPERVISOR,
            correlation_id=state.audit_id,
        ),
        ethical_dimension=EthicalDimension.FAIRNESS,
        risk_level=risk_level,
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        reference_threshold=DEMOGRAPHIC_PARITY_THRESHOLD,
        description=(
            f"Diferencia de paridad demográfica de {metric_value} respecto al atributo "
            f"sensible '{sensitive_attribute}'."
        ),
        reasoning_chain=reasoning_chain,
    )

    logger.info("FAIRNESS_AGENT: riesgo=%s métrica=%s", risk_level.value, metric_value)

    return {
        "messages": [message],
        "completed_dimensions": [EthicalDimension.FAIRNESS],
    }
