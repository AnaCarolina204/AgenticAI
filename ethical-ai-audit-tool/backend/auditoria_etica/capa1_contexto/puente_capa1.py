"""Puente entre la Capa 1 (`layer1_context_agent`, RAG + Gemini) y la ficha de contexto (`context_analysis`).

La ficha es el contrato que consumen la Capa 2, el chat, la CLI y los informes (tres hipótesis de sesgo,
categoría normativa, citas). La Capa 1 produce un plan más rico (IDC, proxies, pruebas para la Capa 2); aquí
se traduce de ida (declaración -> `InputAuditRequest`) y de vuelta (plan -> vocabulario de la ficha) SIN
decidir nada: las garantías (piso normativo, evidencia literal, citas verificadas) las aplica `analyzer.py`.
"""
from __future__ import annotations

from typing import Any, Optional

from .agente_capa1 import InputAuditRequest, NivelRiesgoEUAIAct, OutputLayer1AuditPlan, SubtipoSesgo
from ..nucleo.ontologia.enumeraciones import RiskLevel
from ..nucleo.esquema import BiasType, ProblemContextInput

# Subtipo de sesgo de la Capa 1 -> tipo de sesgo que verifica la Capa 2 (encuadre, histórico, selección).
SUBTYPE_TO_BIAS: dict[SubtipoSesgo, BiasType] = {
    SubtipoSesgo.PROXY_SIMPLIFICADO: BiasType.FRAMING,
    SubtipoSesgo.MEDICION_DIFERENCIAL: BiasType.FRAMING,
    SubtipoSesgo.PRECISION_DIFERENCIAL: BiasType.FRAMING,
    SubtipoSesgo.SESGO_HISTORICO: BiasType.HISTORICAL,
    SubtipoSesgo.SESGO_DE_SELECCION: BiasType.SELECTION,
}

# Nivel del Reglamento -> escala de riesgo del proyecto. NO_DETERMINABLE no mueve el piso (devuelve None).
_RISK: dict[NivelRiesgoEUAIAct, Optional[RiskLevel]] = {
    NivelRiesgoEUAIAct.PROHIBIDO: RiskLevel.CRITICAL,
    NivelRiesgoEUAIAct.ALTO: RiskLevel.HIGH,
    NivelRiesgoEUAIAct.LIMITADO: RiskLevel.MEDIUM,
    NivelRiesgoEUAIAct.MINIMO: RiskLevel.LOW,
    NivelRiesgoEUAIAct.NO_DETERMINABLE: None,
}

# Tipo de fuente que esperan los informes (`kind` de las citas) según el archivo de la base de conocimiento.
_KIND_BY_SOURCE = {"ReglamentoIAUE.md": "primary", "NIST.AI.100-1.md": "primary", "HOYOS_2025.md": "academic"}

_NO_DESCRIPTION = "(sin descripción declarada)"


def _names(raw: object) -> list[str]:
    """`sensitive_attribute` y similares llegan como texto, a veces 'a, b'."""
    return [n.strip() for n in str(raw or "").split(",") if n.strip()]


def to_audit_request(inputs: ProblemContextInput) -> InputAuditRequest:
    """Declaración de la ficha -> entrada de la Capa 1. Lanza `ValueError` si la declaración es insuficiente para ella."""
    sensitive = _names(inputs.sensitive_attribute)
    proxies = list(dict.fromkeys(inputs.proxy_feature_columns))
    declared = [inputs.target_column, *sensitive, *proxies, *inputs.quasi_identifiers]
    # Metadata: las columnas del dataset si se pudieron leer; siempre incluye lo declarado, aunque falte en el archivo.
    columns = dict.fromkeys([*inputs.column_types, *declared])
    return InputAuditRequest(
        intencion_usuario_Y_star=f"{inputs.intended_objective} (dominio de aplicación declarado: {inputs.application_domain})",
        columna_objetivo_Y={
            "nombre": inputs.target_column,
            "tipo_dato": inputs.column_types.get(inputs.target_column, "desconocido"),
            "descripcion": inputs.target_description or _NO_DESCRIPTION,
        },
        metadata_columnas=[{"nombre": c, "tipo_dato": inputs.column_types.get(c, "desconocido")} for c in columns],
        atributos_sensibles_A=[{"nombre": n} for n in sensitive],
        variables_proxy_candidatas=[{"nombre": p} for p in proxies] or None,
        resultado_favorable=inputs.favorable_outcome,
        umbral_favorable=inputs.favorable_threshold,
        grupos_referencia=dict(inputs.reference_groups) or None,
    )


def risk_from_plan(plan: OutputLayer1AuditPlan) -> Optional[RiskLevel]:
    return _RISK[plan.clasificacion_riesgo_eu_ai_act.nivel_riesgo]


def detected_biases(plan: OutputLayer1AuditPlan) -> set[BiasType]:
    return {SUBTYPE_TO_BIAS[s] for s in plan.evaluacion_sesgo_medicion.subtipos_sesgo_detectados}


def citation_records(citations: list[dict[str, str]], excerpt: Any) -> list[dict[str, str]]:
    """Citas verificadas de la Capa 1 -> registros con la misma forma que `grounding.citations` del informe."""
    return [
        {
            "chunk_id": f"{c['archivo']} · {c['seccion']}",
            "standard": c["archivo"].removesuffix(".md"),
            "clause": c["seccion"],
            "kind": _KIND_BY_SOURCE.get(c["archivo"], "synthesis"),
            "supports": "Citada en la justificación legal del plan." if c["campo"] == "justificacion_legal" else "Citada en la fundamentación del sesgo de medición.",
            "excerpt": excerpt(c["texto"]),
        }
        for c in citations
    ]


def profiler_instructions(plan: OutputLayer1AuditPlan) -> list[str]:
    """Pruebas que pide la Capa 1 para la Capa 2, como instrucciones legibles."""
    return [
        f"[Capa 1] {t.nombre_prueba} sobre {', '.join(t.variables_involucradas)}: {t.justificacion}"
        for t in plan.instrucciones_para_capa_2.pruebas_estadisticas_solicitadas
    ]
