"""Agente especialista: Responsabilidad (Accountability)."""
from __future__ import annotations

import logging

from ..common.risk_classification import classify_risk_level
from ..ontology.enums import AgentRole, EthicalDimension, RiskLevel
from ..ontology.messages import AgentCommunicationMessage, MessageHeader
from ..ontology.state import AuditState
from ..tools.accountability_tools import (
    check_data_completeness,
    check_data_integrity,
    generate_accountability_prescription,
    run_expectation_suite,
)
from .common import audit_node_guard, generate_reasoning_chain

logger = logging.getLogger(__name__)

# Tasa máxima de nulos/duplicados tolerada antes de considerar el dataset
# deficiente en gobierno de datos. 5% es un umbral conservador consistente
# con el usado para PII (`PII_EXPOSURE_THRESHOLD` en privacy_agent.py):
# basta un indicio moderado de descuido documental para señalarlo.
COMPLETENESS_THRESHOLD = 0.05
INTEGRITY_THRESHOLD = 0.05
# Piso de éxito exigido a la suite de Great Expectations (contrato de
# esquema): por debajo de 95% de expectativas cumplidas, el dataset no
# respeta el contrato declarado en `dataset_metadata`.
GE_SUCCESS_RATE_THRESHOLD = 0.95


@audit_node_guard(AgentRole.ACCOUNTABILITY_AGENT)
def accountability_agent_node(state: AuditState) -> dict:
    """
    Evalúa 4 criterios de Responsabilidad (Accountability): completitud de
    datos, integridad (duplicados/consistencia), cumplimiento de un contrato
    de esquema declarado (Great Expectations) y una prescripción determinista
    que combina las alertas de completitud e integridad -- esta última NO
    recalcula métricas ni modifica el dataset, solo diagnostica y prescribe.

    A diferencia de Fairness/Privacy/Transparency, aquí el riesgo de cada
    criterio se calcula inline en este mismo nodo (no en funciones
    `_evaluate_*` separadas) porque las 4 evaluaciones son más cortas y
    comparten un único `header`/lista de mensajes; se mantiene igual la
    invariante de reportar cada criterio como un `AgentCommunicationMessage`
    independiente, acumulados vía el reducer `operator.add` de `messages`.
    """
    completeness = check_data_completeness.invoke({"dataset_path": state.dataset_reference})
    integrity = check_data_integrity.invoke({"dataset_path": state.dataset_reference})
    expected_columns = state.dataset_metadata.get("expected_columns")
    ge_suite = run_expectation_suite.invoke(
        {"dataset_path": state.dataset_reference, "expected_columns": expected_columns}
    )
    prescription = generate_accountability_prescription.invoke(
        {"completeness_result": completeness, "integrity_result": integrity}
    )

    completeness_rate = float(completeness.get("metric_value", 1.0))
    missing_rate = 1.0 - completeness_rate
    completeness_risk = classify_risk_level(
        missing_rate, COMPLETENESS_THRESHOLD, higher_is_worse=True
    )
    integrity_risk = (
        classify_risk_level(
            integrity.get("duplicate_rate", 0.0), INTEGRITY_THRESHOLD, higher_is_worse=True
        )
        if not integrity.get("alerts")
        else RiskLevel.HIGH
    )
    prescription_risk = RiskLevel.LOW if prescription["status"] == "COMPLIANT" else RiskLevel.HIGH

    ge_success_rate = float(ge_suite["metric_value"])
    ge_risk = classify_risk_level(
        ge_success_rate, GE_SUCCESS_RATE_THRESHOLD, higher_is_worse=False
    )

    header = MessageHeader(
        sender=AgentRole.ACCOUNTABILITY_AGENT,
        receiver=AgentRole.SUPERVISOR,
        correlation_id=state.audit_id,
    )
    messages = [
        AgentCommunicationMessage(
            header=header,
            ethical_dimension=EthicalDimension.ACCOUNTABILITY,
            risk_level=completeness_risk,
            metric_name="Data_Completeness",
            metric_value=float(completeness_rate),
            reference_threshold=1.0 - COMPLETENESS_THRESHOLD,
            description=(
                f"Completitud global de {completeness_rate * 100:.2f}%; "
                f"{len(completeness['alerts'])} columna(s) superan 5% de nulos."
            ),
            reasoning_chain=generate_reasoning_chain(
                dimension_label="Responsabilidad (Completitud de datos)",
                metric_name="Data_Completeness",
                metric_value=completeness_rate,
                threshold=1.0 - COMPLETENESS_THRESHOLD,
                risk_level=completeness_risk.value,
            ),
            evidence={
                "columns_scanned": completeness.get("columns_scanned"), "rows_scanned": completeness.get("rows_scanned"),
                "missing_rates": {c: r for c, r in completeness.get("missing_rates", {}).items() if r > 0},
                "worst_column_missing_rate": missing_rate,
            },
        ),
        AgentCommunicationMessage(
            header=header,
            ethical_dimension=EthicalDimension.ACCOUNTABILITY,
            risk_level=integrity_risk,
            metric_name="Data_Integrity",
            metric_value=float(integrity["duplicate_rate"]),
            reference_threshold=INTEGRITY_THRESHOLD,
            description=(
                f"Tasa de duplicados de {integrity['duplicate_rate'] * 100:.2f}%; "
                f"{len(integrity['alerts'])} alerta(s) de integridad detectada(s)."
            ),
            reasoning_chain=generate_reasoning_chain(
                dimension_label="Responsabilidad (Integridad de datos)",
                metric_name="Data_Integrity",
                metric_value=float(integrity["duplicate_rate"]),
                threshold=INTEGRITY_THRESHOLD,
                risk_level=integrity_risk.value,
            ),
            evidence={
                "duplicate_rows": integrity.get("duplicate_rows"), "duplicate_rate": integrity["duplicate_rate"],
                "rows_scanned": completeness.get("rows_scanned"),
                "problem_columns": [str(a) for a in integrity.get("alerts", [])][:5],
            },
        ),
        AgentCommunicationMessage(
            header=header,
            ethical_dimension=EthicalDimension.ACCOUNTABILITY,
            risk_level=ge_risk,
            metric_name=ge_suite["metric_name"],
            metric_value=ge_success_rate,
            reference_threshold=GE_SUCCESS_RATE_THRESHOLD,
            description=(
                f"Suite de Great Expectations: {ge_suite['successful_expectations']}/"
                f"{ge_suite['evaluated_expectations']} expectativas cumplidas "
                f"({ge_success_rate * 100:.2f}%); {len(ge_suite['failed_expectations'])} "
                "incumplida(s)."
            ),
            reasoning_chain=generate_reasoning_chain(
                dimension_label="Responsabilidad (Contrato de esquema, Great Expectations)",
                metric_name=ge_suite["metric_name"],
                metric_value=ge_success_rate,
                threshold=GE_SUCCESS_RATE_THRESHOLD,
                risk_level=ge_risk.value,
            ),
            evidence={
                "evaluated": ge_suite["evaluated_expectations"], "successful": ge_suite["successful_expectations"],
                "failed": [
                    {"type": f.get("expectation_type"), "column": (f.get("kwargs") or {}).get("column")}
                    for f in ge_suite["failed_expectations"]
                ][:5],
            },
        ),
        AgentCommunicationMessage(
            header=header,
            ethical_dimension=EthicalDimension.ACCOUNTABILITY,
            risk_level=prescription_risk,
            metric_name="Accountability_Prescription",
            metric_value=float(len(prescription["violations"])),
            reference_threshold=0.0,
            description=prescription["executive_summary"],
            reasoning_chain=[
                "1. Dimensión ética evaluada: Responsabilidad (prescripción de gobierno de datos).",
                "2. Se combinaron las alertas de Data_Completeness y Data_Integrity.",
                f"3. Violaciones detectadas: {len(prescription['violations'])}.",
                f"4. Estado de mitigación: {prescription['status']}.",
            ],
            remediation_recipe=prescription["code_recipe"],
            evidence={"violations": [v.get("rule", str(v)) if isinstance(v, dict) else str(v) for v in prescription["violations"]]},
        ),
    ]

    logger.info("ACCOUNTABILITY_AGENT: mensajes=%d", len(messages))

    return {
        "messages": messages,
        "completed_dimensions": [EthicalDimension.ACCOUNTABILITY],
    }
