"""Vocabulario cerrado (Enums) compartido por el agente de contexto."""
from __future__ import annotations

from enum import Enum


class RiskLevel(str, Enum):
    """Escala ordinal de severidad. Hereda de `str` para serializar como
    texto plano en JSON sin necesitar un encoder custom."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AgentRole(str, Enum):
    """Identidad del agente (se usa en los registros de error de `audit_node_guard`)."""

    CONTEXT_AGENT = "CONTEXT_AGENT"
    DISPARITY_AGENT = "DISPARITY_AGENT"
    CONDITIONAL_DISPARITY_AGENT = "CONDITIONAL_DISPARITY_AGENT"
    MISSINGNESS_AGENT = "MISSINGNESS_AGENT"
    ERROR_DISPARITY_AGENT = "ERROR_DISPARITY_AGENT"
    BIAS_ORCHESTRATOR = "BIAS_ORCHESTRATOR"
    REIDENTIFICATION_AGENT = "REIDENTIFICATION_AGENT"
    MINIMIZATION_AGENT = "MINIMIZATION_AGENT"
    QUANTITATIVE_EVALUATOR = "QUANTITATIVE_EVALUATOR"
    EXPLAINABILITY_AGENT = "EXPLAINABILITY_AGENT"
    GOVERNANCE_RISK_AGENT = "GOVERNANCE_RISK_AGENT"
    MITIGATION_AGENT = "MITIGATION_AGENT"
    QI_SENSITIVITY_AGENT = "QI_SENSITIVITY_AGENT"
    L_DIVERSITY_AGENT = "L_DIVERSITY_AGENT"
    ANONYMIZATION_SIMULATION_AGENT = "ANONYMIZATION_SIMULATION_AGENT"
    ROOT_ORCHESTRATOR = "ROOT_ORCHESTRATOR"
    GOVERNANCE_REPORTER = "GOVERNANCE_REPORTER"


class AuditStatus(str, Enum):
    """Ciclo de vida de una ejecución (`AuditState.status`)."""

    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
