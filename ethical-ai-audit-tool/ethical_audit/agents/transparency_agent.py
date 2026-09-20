"""Agente especialista: Transparencia (Transparency)."""
from __future__ import annotations

import logging

from ..common.risk_classification import classify_risk_level
from ..ontology.enums import AgentRole, EthicalDimension, RiskLevel
from ..ontology.messages import AgentCommunicationMessage, MessageHeader
from ..ontology.state import AuditState
from ..tools.transparency_tools import (
    calculate_global_vif,
    calculate_model_explainability,
    check_metadata_lineage,
    generate_transparency_prescription,
)
from .common import audit_node_guard, generate_reasoning_chain

logger = logging.getLogger(__name__)

METADATA_COMPLETENESS_THRESHOLD = 0.80
VIF_THRESHOLD = 10.0
SHAP_CONCENTRATION_THRESHOLD = 0.80


@audit_node_guard(AgentRole.TRANSPARENCY_AGENT)
def transparency_agent_node(state: AuditState) -> dict:
    """Evalúa linaje, colinealidad global y explicabilidad SHAP."""
    metadata = state.dataset_metadata.get("metadata", state.dataset_metadata)
    feature_columns = state.dataset_metadata.get("feature_columns", [])
    target_column = state.dataset_metadata.get("target_column", "loan_approved")

    lineage = check_metadata_lineage.invoke({"metadata": metadata})
    vif = calculate_global_vif.invoke(
        {"dataset_path": state.dataset_reference, "feature_columns": feature_columns}
    )
    explainability = calculate_model_explainability.invoke(
        {
            "dataset_path": state.dataset_reference,
            "target_column": target_column,
            "model_path": state.model_reference,
        }
    )
    prescription = generate_transparency_prescription.invoke(
        {
            "lineage_result": lineage,
            "vif_result": vif,
            "explainability_result": explainability,
        }
    )

    header = MessageHeader(
        sender=AgentRole.TRANSPARENCY_AGENT,
        receiver=AgentRole.SUPERVISOR,
        correlation_id=state.audit_id,
    )
    lineage_risk = classify_risk_level(
        lineage["metric_value"], METADATA_COMPLETENESS_THRESHOLD, higher_is_worse=False
    )
    vif_risk = classify_risk_level(vif["metric_value"], VIF_THRESHOLD, higher_is_worse=True)
    shap_risk = classify_risk_level(
        explainability["metric_value"], SHAP_CONCENTRATION_THRESHOLD, higher_is_worse=True
    )
    messages = [
        _build_message(
            header, "Metadata_Lineage", lineage_risk, lineage["metric_value"],
            METADATA_COMPLETENESS_THRESHOLD,
            f"Completitud de metadatos de linaje: {lineage['metric_value'] * 100:.1f}%. "
            f"Campos faltantes: {lineage['missing_fields']}.", lineage_risk.value,
        ),
        _build_message(
            header, "Global_VIF", vif_risk, float(vif["metric_value"]), VIF_THRESHOLD,
            f"VIF máximo global: {vif['metric_value']}; variables sobre 10: {vif['high_vif_features']}.",
            vif_risk.value,
        ),
        _build_message(
            header, "SHAP_Explainability", shap_risk, explainability["metric_value"],
            SHAP_CONCENTRATION_THRESHOLD,
            f"Las dos principales características concentran {explainability['metric_value'] * 100:.1f}% "
            f"de la importancia SHAP ({explainability['model_source']}).", shap_risk.value,
        ),
        AgentCommunicationMessage(
            header=header,
            ethical_dimension=EthicalDimension.TRANSPARENCY,
            risk_level=RiskLevel.LOW if prescription["status"] == "COMPLIANT" else RiskLevel.HIGH,
            metric_name="Transparency_Prescription",
            metric_value=float(len(prescription["violations"])),
            reference_threshold=1.0,
            description=prescription["executive_summary"],
            reasoning_chain=[
                "1. Dimensión ética evaluada: Transparencia y Explicabilidad.",
                "2. Se consolidaron linaje, VIF global y SHAP.",
                f"3. Hallazgos detectados: {len(prescription['violations'])}.",
                f"4. Estado de mitigación: {prescription['status']}.",
            ],
            remediation_recipe=prescription["code_recipe"],
        ),
    ]

    logger.info("TRANSPARENCY_AGENT: mensajes=%d", len(messages))

    return {
        "messages": messages,
        "completed_dimensions": [EthicalDimension.TRANSPARENCY],
    }


def _build_message(
    header: MessageHeader,
    metric_name: str,
    risk_level: RiskLevel,
    metric_value: float,
    threshold: float,
    description: str,
    risk_text: str,
) -> AgentCommunicationMessage:
    return AgentCommunicationMessage(
        header=header,
        ethical_dimension=EthicalDimension.TRANSPARENCY,
        risk_level=risk_level,
        metric_name=metric_name,
        metric_value=metric_value,
        reference_threshold=threshold,
        description=description,
        reasoning_chain=generate_reasoning_chain(
            dimension_label="Transparencia y Explicabilidad",
            metric_name=metric_name,
            metric_value=metric_value,
            threshold=threshold,
            risk_level=risk_text,
        ),
    )
