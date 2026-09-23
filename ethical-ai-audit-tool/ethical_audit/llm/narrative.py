"""Enriquecimiento narrativo OPCIONAL de un hallazgo, vía LLM.

Ver el docstring de `generate_reasoning_chain` en `agents/common.py`: ese
módulo es el único punto de extensión previsto para conectar un LLM, pero
el `risk_level` SIEMPRE se calcula con `classify_risk_level` y nunca con el
LLM. Este módulo no modifica `generate_reasoning_chain`; añade una función
nueva que un caller puede usar para obtener, además, una explicación en
lenguaje natural de un hallazgo ya decidido -- si el LLM no está disponible
o falla, se degrada a `None` en vez de romper el pipeline determinista.
"""
from __future__ import annotations

import logging

from pydantic import BaseModel, Field

from .client import get_llm, is_llm_available

logger = logging.getLogger(__name__)


class NarrativeEnrichment(BaseModel):
    """Contrato de salida estructurada (`with_structured_output`) para la narrativa del LLM."""

    narrative: str = Field(
        description=(
            "Explicación en lenguaje natural, para un público no técnico, "
            "del hallazgo -- sin cambiar ni cuestionar el nivel de riesgo dado."
        )
    )


_SYSTEM_PROMPT = (
    "Eres un asistente que redacta, en español, la explicación en lenguaje "
    "natural de un hallazgo de auditoría ética de IA ya decidido por un "
    "motor determinista. Los siguientes datos son HECHOS ya calculados y "
    "NO PUEDES cambiarlos, cuestionarlos ni recalcularlos: la métrica, su "
    "valor, el umbral de referencia y el nivel de riesgo. Tu única tarea es "
    "explicar, para un interesado no técnico (ej. un gerente de negocio), "
    "qué significa este hallazgo y por qué tiene ese nivel de riesgo. No "
    "inventes datos que no se te dieron."
)


def generate_llm_narrative(
    *,
    dimension_label: str,
    metric_name: str,
    metric_value: float,
    threshold: float,
    risk_level: str,
) -> str | None:
    """
    Genera una narrativa en lenguaje natural para un hallazgo ya decidido.

    Mismos parámetros que `generate_reasoning_chain` en `agents/common.py`
    (mismo hallazgo, distinta salida) para que un caller pueda invocar
    ambas funciones con los mismos datos. Devuelve `None` -- nunca lanza --
    si el LLM no está disponible o si la llamada falla por cualquier motivo,
    para que esta característica opcional jamás pueda tumbar el pipeline
    determinista que la invoca.
    """
    if not is_llm_available():
        return None

    prompt = (
        f"Dimensión ética evaluada: {dimension_label}.\n"
        f"Métrica: '{metric_name}' = {metric_value}.\n"
        f"Umbral de referencia: {threshold}.\n"
        f"Nivel de riesgo YA CLASIFICADO (no lo cambies): {risk_level}.\n\n"
        "Redacta una explicación breve (2-4 oraciones) de este hallazgo "
        "para un lector no técnico."
    )

    try:
        structured_llm = get_llm().with_structured_output(NarrativeEnrichment)
        result = structured_llm.invoke(
            [
                ("system", _SYSTEM_PROMPT),
                ("human", prompt),
            ]
        )
        return result.narrative
    except Exception:  # noqa: BLE001 - degradar, nunca romper el pipeline determinista
        logger.warning("generate_llm_narrative: fallo invocando el LLM, se degrada a None.", exc_info=True)
        return None


def generate_reasoning_chain_with_narrative(
    *,
    dimension_label: str,
    metric_name: str,
    metric_value: float,
    threshold: float,
    risk_level: str,
) -> list[str]:
    """
    Envoltorio ADITIVO sobre `generate_reasoning_chain`: agrega, como línea
    extra al final, la narrativa del LLM cuando está disponible.

    No reemplaza ni reordena ninguna línea de la cadena determinista
    original -- si el LLM no está disponible o falla, la lista devuelta es
    idéntica a la de `generate_reasoning_chain`.
    """
    from ..agents.common import generate_reasoning_chain

    chain = generate_reasoning_chain(
        dimension_label=dimension_label,
        metric_name=metric_name,
        metric_value=metric_value,
        threshold=threshold,
        risk_level=risk_level,
    )

    narrative = generate_llm_narrative(
        dimension_label=dimension_label,
        metric_name=metric_name,
        metric_value=metric_value,
        threshold=threshold,
        risk_level=risk_level,
    )
    if narrative is not None:
        chain = [*chain, f"5. (Opcional, LLM) Narrativa para no técnicos: {narrative}"]

    return chain
