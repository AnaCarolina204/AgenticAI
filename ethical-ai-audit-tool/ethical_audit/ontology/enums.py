"""Vocabulario cerrado (Enums) compartido por toda la ontología de comunicación."""
from __future__ import annotations

from enum import Enum


class EthicalDimension(str, Enum):
    """Las 4 dimensiones del marco de Hoyos (2025)."""

    FAIRNESS = "FAIRNESS"
    TRANSPARENCY = "TRANSPARENCY"
    ACCOUNTABILITY = "ACCOUNTABILITY"
    PRIVACY = "PRIVACY"


class RiskLevel(str, Enum):
    """Escala ordinal de severidad. Hereda de `str` para serializar como
    texto plano en JSON sin necesitar un encoder custom."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AgentRole(str, Enum):
    """Identidades válidas como sender/receiver en `MessageHeader`."""

    SUPERVISOR = "SUPERVISOR"
    CONTEXT_AGENT = "CONTEXT_AGENT"
    FAIRNESS_AGENT = "FAIRNESS_AGENT"
    TRANSPARENCY_AGENT = "TRANSPARENCY_AGENT"
    ACCOUNTABILITY_AGENT = "ACCOUNTABILITY_AGENT"
    PRIVACY_AGENT = "PRIVACY_AGENT"


class AuditStatus(str, Enum):
    """Ciclo de vida de una ejecución de auditoría (`AuditState.status`)."""

    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
