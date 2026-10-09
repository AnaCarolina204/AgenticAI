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
from .common import audit_node_guard, generate_reasoning_chain, require_metadata

logger = logging.getLogger(__name__)

# Piso de completitud del linaje documental (campos de `metadata` presentes,
# ej. fuente, fecha de recolección, responsable): por debajo de 80% se
# considera que el linaje no es suficientemente trazable/auditable.
METADATA_COMPLETENESS_THRESHOLD = 0.80
# Umbral clásico de multicolinealidad SEVERA (a diferencia del VIF_THRESHOLD=5.0
# de fairness_agent.py, que mide colinealidad del atributo sensible en
# particular, aquí se mide colinealidad GLOBAL entre todas las features del
# modelo -- un umbral más laxo, 10, evita falsos positivos frecuentes que
# tendría un modelo con muchas variables correlacionadas de forma benigna).
VIF_THRESHOLD = 10.0
# Si las 2 características más importantes concentran más de 80% de la
# importancia SHAP, el modelo es efectivamente una "caja negra de facto"
# para las demás variables: decisiones dominadas por 1-2 factores son menos
# explicables/auditables aunque el modelo en sí sea interpretable.
SHAP_CONCENTRATION_THRESHOLD = 0.80


@audit_node_guard(AgentRole.TRANSPARENCY_AGENT)
def transparency_agent_node(state: AuditState) -> dict:
    """
    Evalúa 4 criterios de Transparencia: linaje documental (completitud de
    metadatos), colinealidad global entre features (VIF), explicabilidad del
    modelo (concentración de importancia SHAP) y una prescripción
    determinista que combina los 3 hallazgos anteriores sin recalcular
    métricas ni modificar el dataset/modelo.

    `metadata` admite anidarse bajo la clave "metadata" dentro de
    `dataset_metadata` o vivir directamente en la raíz -- se soporta ambas
    formas para no forzar un único formato de configuración a quien arma el
    `AuditState`. `model_reference` (puede ser None) se pasa tal cual a
    `calculate_model_explainability`, que decide internamente si usa un
    modelo real entrenado o un sustituto determinista cuando no hay uno.
    """
    metadata = state.dataset_metadata.get("metadata", state.dataset_metadata)
    feature_columns = state.dataset_metadata.get("feature_columns", [])
    target_column = require_metadata(state.dataset_metadata, "target_column", "outcome_column")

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
            evidence={"missing_fields": list(lineage["missing_fields"]), "required_fields": list(lineage["required_fields"])},
        ),
        _build_message(
            header, "Global_VIF", vif_risk, float(vif["metric_value"]), VIF_THRESHOLD,
            f"VIF máximo global: {vif['metric_value']}; variables sobre 10: {vif['high_vif_features']}.",
            vif_risk.value,
            evidence={
                "high_vif_features": [
                    {"feature": f["feature"], "vif": f["vif"] if f["vif"] != float("inf") else None}
                    for f in vif["high_vif_features"]
                ][:6],
                "features_checked": len(vif["feature_columns"]),
            },
        ),
        _build_message(
            header, "SHAP_Explainability", shap_risk, explainability["metric_value"],
            SHAP_CONCENTRATION_THRESHOLD,
            f"Las dos principales características concentran {explainability['metric_value'] * 100:.1f}% "
            f"de la importancia SHAP ({explainability['model_source']}).", shap_risk.value,
            evidence={
                "top_features": [t["feature"] for t in explainability["top_features"]],
                "model_source": explainability["model_source"],
            },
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
            evidence={"violations": [v.get("rule", str(v)) if isinstance(v, dict) else str(v) for v in prescription["violations"]]},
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
    evidence: dict | None = None,
) -> AgentCommunicationMessage:
    """
    Fábrica de `AgentCommunicationMessage` compartida por los 3 criterios de
    medición de Transparencia (linaje, VIF global, SHAP).

    Se extrae como helper porque los 3 criterios comparten exactamente la
    misma forma de mensaje (mismo `header`, mismo patrón de
    `reasoning_chain` vía `generate_reasoning_chain`) y solo cambian nombre
    de métrica, valor, umbral y descripción -- evita repetir la construcción
    del mensaje 3 veces. El cuarto mensaje (prescripción) no usa este helper
    porque su `reasoning_chain` es un caso especial (no compara
    metric_value/threshold, sino un conteo de violaciones) y se construye
    inline en `transparency_agent_node`.
    """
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
        evidence=evidence or {},
    )
