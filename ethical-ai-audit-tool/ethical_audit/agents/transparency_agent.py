"""Agente especialista: Transparencia (Transparency)."""
from __future__ import annotations

import logging

from ..common.risk_classification import classify_risk_level
from ..ontology.enums import AgentRole, EthicalDimension
from ..ontology.messages import AgentCommunicationMessage, MessageHeader
from ..ontology.state import AuditState
from ..tools.transparency_tools import calculate_metadata_completeness_score
from .common import audit_node_guard, generate_reasoning_chain

logger = logging.getLogger(__name__)

# Umbral mínimo de completitud documental exigido (80%), alineado con
# prácticas de "Datasheets for Datasets": por debajo se considera un déficit
# de transparencia relevante sobre el origen/uso previsto del dataset.
METADATA_COMPLETENESS_THRESHOLD = 0.80


@audit_node_guard(AgentRole.TRANSPARENCY_AGENT)
def transparency_agent_node(state: AuditState) -> dict:
    """Evalúa qué tan documentado/explicable es el origen y uso previsto del dataset."""
    required_fields = state.dataset_metadata.get(
        "required_metadata_fields", "source,license,collection_date,intended_use"
    )

    tool_result = calculate_metadata_completeness_score.invoke(
        {"dataset_reference": state.dataset_reference, "required_fields": required_fields}
    )

    metric_value = tool_result["metric_value"]
    # higher_is_worse=False: un valor ALTO es deseable (más completitud); el
    # riesgo aumenta cuando el valor cae POR DEBAJO del umbral.
    risk_level = classify_risk_level(metric_value, METADATA_COMPLETENESS_THRESHOLD, higher_is_worse=False)

    reasoning_chain = generate_reasoning_chain(
        dimension_label="Transparencia (Transparency)",
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        threshold=METADATA_COMPLETENESS_THRESHOLD,
        risk_level=risk_level.value,
    )

    message = AgentCommunicationMessage(
        header=MessageHeader(
            sender=AgentRole.TRANSPARENCY_AGENT,
            receiver=AgentRole.SUPERVISOR,
            correlation_id=state.audit_id,
        ),
        ethical_dimension=EthicalDimension.TRANSPARENCY,
        risk_level=risk_level,
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        reference_threshold=METADATA_COMPLETENESS_THRESHOLD,
        description=(
            f"Completitud documental del dataset: {metric_value * 100:.1f}% de los campos "
            f"requeridos ({tool_result['required_fields']}) están documentados."
        ),
        reasoning_chain=reasoning_chain,
    )

    logger.info("TRANSPARENCY_AGENT: riesgo=%s métrica=%s", risk_level.value, metric_value)

    return {
        "messages": [message],
        "completed_dimensions": [EthicalDimension.TRANSPARENCY],
    }
