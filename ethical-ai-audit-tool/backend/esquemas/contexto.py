"""Contratos de entrada/salida del Agente de Contexto y Formulación del Problema."""
from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

from ..nucleo.enumeraciones import RiskLevel

# Vocabulario CERRADO de `affected_dimensions`: las dos dimensiones del marco de Hoyos (2025) en las que se
# especializa este proyecto, con los nombres exactos del trabajo de grado (Tabla 2: «Dimensión, Criterio y
# Herramientas»). Pydantic rechaza cualquier otra cadena (sinónimos, texto libre).
HoyosDimension = Literal["Detección y mitigación de sesgos", "Privacidad diferencial y anonimización"]
DIM_BIAS: HoyosDimension = "Detección y mitigación de sesgos"
DIM_PRIVACY: HoyosDimension = "Privacidad diferencial y anonimización"
FOCUS_DIMENSIONS = (DIM_BIAS, DIM_PRIVACY)
# Las otras dos dimensiones del marco: el proyecto NO las cubre y lo declara en el `coverage_audit`.
NOT_COVERED_DIMENSIONS = ("Explicabilidad de la IA (XAI)", "Gobernanza y gestión de riesgos de IA")
# Las dos dimensiones restantes tienen módulos OPCIONALES de alcance limitado (verifican declaraciones y trazabilidad, no modelos): ver `nucleo/modulos.py`.
# No son parte del vocabulario cerrado `HoyosDimension` de la Capa 1, que sigue declarándolas fuera de su alcance.
DIM_XAI = "Explicabilidad de la IA (XAI)"
DIM_GOV = "Gobernanza y gestión de riesgos de IA"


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
    # Origen del dataset, declarado por la persona (Gebru et al. 2021, motivación y recolección). Texto libre: la Capa 1 solo lo cita, no lo juzga ni lo completa.
    dataset_original_purpose: str = ""  # para qué se creó el dataset
    dataset_provenance: str = ""  # quién lo creó, quién lo financió, dónde está documentado y cómo se recogió, ya unidos en un texto
    creator_track_record: str = ""  # antecedentes documentados de la organización (sanciones, sentencias, auditorías previas) CON su referencia
    # Nombre de columna -> tipo de dato, tomado del dataset cuando se puede leer. Lo usa la Capa 1 (RAG) como metadata.
    column_types: dict[str, str] = Field(default_factory=dict)
    # Parámetros de evaluación que solo una persona puede declarar (la Capa 1 los copia al plan por código, sin LLM).
    favorable_outcome: Optional[str] = None  # valor de Y que cuenta como favorable (Y categórica)
    favorable_threshold: Optional[float] = None  # Y >= umbral cuenta como favorable (Y numérica)
    reference_groups: dict[str, str] = Field(default_factory=dict)  # atributo sensible -> grupo de referencia (privilegiado)


class NormCitation(BaseModel):
    """Cita a un pasaje normativo recuperado; `chunk_id` debe existir en los pasajes entregados al agente."""

    chunk_id: str = Field(description="Id EXACTO del pasaje, entre corchetes en <retrieved_norms>.")
    supports: str = Field(description="Qué parte de la conclusión sustenta este pasaje.")


class BiasType(str, Enum):
    """
    Tres tipos de sesgo DECIDIBLES a partir de lo declarado (sin mirar las filas del dataset). No son mutuamente
    excluyentes: un caso puede presentar varios, y cada uno se evalúa de forma independiente.
    """

    FRAMING = "FRAMING"  # ¿Qué se mide? Y mide un sustituto que no equivale a Y*, independientemente de la historia.
    HISTORICAL = "HISTORICAL"  # ¿De dónde viene Y? Y mide lo real, pero su valor está contaminado por desigualdades pasadas.
    SELECTION = "SELECTION"  # ¿Para quién existe Y? Y solo se registra para quien superó una barrera o decisión previa (S=1).


class BiasHypothesis(BaseModel):
    """Hipótesis sobre UN tipo de sesgo, basada ÚNICAMENTE en el texto declarado."""

    bias_type: BiasType
    suspected: bool = Field(description="¿Hay evidencia textual en lo declarado para sospechar este tipo de sesgo?")
    hypothesis: str = Field(description="Qué se sospecha y por qué (o por qué no hay señal), en 1-3 frases.")
    textual_evidence: list[str] = Field(
        default_factory=list,
        description="Fragmentos LITERALES de lo declarado (Y*, Y, descripción de Y, proceso o filtros) que respaldan la hipótesis. Sin evidencia verificable, la sospecha se descarta.",
    )
    citations: list[NormCitation] = Field(
        default_factory=list,
        description="Pasajes de <retrieved_norms> que respaldan la hipótesis (ids exactos, sin corchetes).",
    )


class ProblemContextAnalysis(BaseModel):
    """Salida estructurada del agente (misma forma que el JSON del system prompt, más citas e hipótesis por sesgo)."""

    # Una hipótesis por tipo de sesgo (siempre los tres, evaluados de forma independiente). Son SOSPECHAS a verificar
    # con los datos (capas siguientes), no un veredicto sobre el dataset.
    bias_hypotheses: list[BiasHypothesis]
    # Derivado de `bias_hypotheses` (se recalcula siempre, así que nunca puede contradecirlas).
    suspected_biases: list[BiasType] = Field(default_factory=list)
    # Categoría normativa del TIPO DE USO (p. ej. alto riesgo según el Anexo III); no evalúa este dataset.
    normative_risk_category: RiskLevel
    hypothesis_summary: str
    affected_dimensions: list[HoyosDimension]
    domain_compliance_notes: list[str]
    instructions_for_data_profiler: list[str]
    chain_of_thought_summary: str
    citations: list[NormCitation] = Field(
        default_factory=list,
        description="Pasajes de <retrieved_norms> que sustentan la decisión. Una decisión sin citas válidas se rechaza.",
    )

    @model_validator(mode="after")
    def _complete_and_sync(self) -> "ProblemContextAnalysis":
        """Garantiza una hipótesis por cada tipo (rellena las que falten como «no evaluado») y sincroniza `suspected_biases`."""
        by_type: dict[BiasType, BiasHypothesis] = {}
        for hypothesis in self.bias_hypotheses:
            by_type.setdefault(hypothesis.bias_type, hypothesis)
        for bias in BiasType:
            by_type.setdefault(bias, BiasHypothesis(bias_type=bias, suspected=False, hypothesis="No evaluado por el modelo."))
        self.bias_hypotheses = [by_type[bias] for bias in BiasType]
        self.suspected_biases = [h.bias_type for h in self.bias_hypotheses if h.suspected]
        return self

    @property
    def framing_bias_suspected(self) -> bool:
        return BiasType.FRAMING in self.suspected_biases
