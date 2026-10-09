"""Contratos de entrada/salida del Agente de Contexto y Formulación del Problema."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ..ontology.enums import RiskLevel

# Vocabulario de `affected_dimensions` en español, tal como lo exige el
# prompt del agente; se mapea a `EthicalDimension` solo si un consumidor lo
# necesita (el contexto no es una dimensión más, ver `AuditState.context_analysis`).
HoyosDimension = Literal["equidad", "transparencia", "responsabilidad", "privacidad"]


class ProblemContextInput(BaseModel):
    """
    Lo que el auditor humano declara ANTES de ver los datos: qué se quiere
    lograr (Y*) y qué variable se registró para medirlo (Y). Sin esta
    declaración no existe brecha Y* vs Y que auditar.
    """

    application_domain: str = Field(description="Clave de dominio (ej. 'credit', 'employment', 'health').")
    intended_objective: str = Field(description="Y*: concepto real que el negocio quiere predecir/decidir.")
    target_column: str = Field(description="Y: columna del dataset usada como variable objetivo.")
    target_description: str = ""
    sensitive_attribute: str = ""
    proxy_feature_columns: list[str] = Field(default_factory=list)
    quasi_identifiers: list[str] = Field(default_factory=list)
    organizational_values: list[str] = Field(default_factory=list)


class NormCitation(BaseModel):
    """Cita a un pasaje normativo recuperado; `chunk_id` debe existir en los pasajes entregados al agente."""

    chunk_id: str = Field(description="Id EXACTO del pasaje, entre corchetes en <retrieved_norms>.")
    supports: str = Field(description="Qué parte de la conclusión sustenta este pasaje.")


class ProblemContextAnalysis(BaseModel):
    """Salida estructurada del agente (misma forma que el JSON del system prompt, más citas)."""

    framing_bias_detected: bool
    risk_level: RiskLevel
    framing_bias_explanation: str
    affected_dimensions: list[HoyosDimension]
    domain_compliance_notes: list[str]
    instructions_for_data_profiler: list[str]
    chain_of_thought_summary: str
    citations: list[NormCitation] = Field(
        default_factory=list,
        description="Pasajes de <retrieved_norms> que sustentan la decisión. Una decisión sin citas válidas se rechaza.",
    )
