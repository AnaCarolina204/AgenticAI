"""Agente conversacional OPCIONAL para responder preguntas sobre un `final_report` ya generado.

A diferencia de `narrative.py` (que se degrada silenciosamente a `None` si
el LLM no está disponible, porque enriquece un pipeline determinista que
debe seguir funcionando sin él), este módulo es una característica
explícitamente invocada por el usuario (`chat_with_report.py`) -- si no hay
`GOOGLE_API_KEY`, lo correcto es fallar con un mensaje claro en vez de
fingir que la conversación funcionó.
"""
from __future__ import annotations

import json
import logging

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from .client import get_llm, is_llm_available

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT_TEMPLATE = """\
Eres el asistente conversacional de una herramienta de auditoría ética de
IA. Tu única función es responder preguntas SOBRE EL SIGUIENTE REPORTE de
auditoría, ya generado por un pipeline determinista (métricas de fairness,
privacidad, transparencia y accountability). Reglas estrictas:

1. Responde SOLO con base en los datos de este reporte. Si la pregunta
   pide algo que el reporte no cubre, dilo explícitamente en vez de
   inventar datos.
2. Esta herramienta es "Auditor, no Corrector": nunca sugieras que puedes
   modificar, corregir o re-entrenar el dataset o el modelo auditado -- tu
   rol es explicar hallazgos ya calculados, no actuar sobre ellos.
3. No cambies ni cuestiones los niveles de riesgo (`risk_level`) del
   reporte: fueron calculados por un motor determinista, no por ti.

Responde en español, de forma clara y concisa.

--- REPORTE DE AUDITORÍA (resumen) ---
{report_summary}
--- FIN DEL REPORTE ---
"""


def _extract_text(content: object) -> str:
    """
    Normaliza `AIMessage.content` a texto plano.

    Algunos modelos (ej. Gemini 3.x vía `langchain-google-genai`) devuelven
    `content` como una lista de bloques estructurados (`{"type": "text",
    "text": ..., "extras": {...}}`, con metadata de firma/razonamiento en
    "extras" que no es texto de respuesta) en vez de un string plano -- sin
    esta normalización, `ReportChatAgent.ask()` devolvería ese objeto crudo
    en vez de la respuesta legible.
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        if parts:
            return "".join(parts)
    return str(content)


def _summarize_report(final_report: dict) -> str:
    """
    Formatea `final_report` como un resumen compacto (no el JSON crudo
    completo) para mantener el prompt dentro de un tamaño razonable incluso
    cuando `findings` tiene muchos elementos -- se conservan los campos
    relevantes de cada hallazgo, no el árbol Pydantic completo.
    """
    findings_summary = []
    for finding in final_report.get("findings", []):
        findings_summary.append(
            {
                "dimension": finding.get("ethical_dimension"),
                "metric_name": finding.get("metric_name"),
                "metric_value": finding.get("metric_value"),
                "reference_threshold": finding.get("reference_threshold"),
                "risk_level": finding.get("risk_level"),
                "description": finding.get("description"),
                "remediation_recipe": finding.get("remediation_recipe"),
            }
        )

    summary = {
        "audit_id": final_report.get("audit_id"),
        "dataset_reference": final_report.get("dataset_reference"),
        "dimensions_evaluated": final_report.get("dimensions_evaluated"),
        "overall_risk_level": final_report.get("overall_risk_level"),
        "risk_by_dimension": final_report.get("risk_by_dimension"),
        "findings": findings_summary,
        "errors": final_report.get("errors", []),
    }
    return json.dumps(summary, indent=2, ensure_ascii=False)


class ReportChatAgent:
    """
    Envuelve un `final_report` (el dict que produce `consolidate_results_node`
    en `agents/supervisor.py`) para permitir preguntas conversacionales
    sobre él, manteniendo historial entre turnos dentro de una misma
    instancia (una sesión de chat).
    """

    def __init__(self, final_report: dict) -> None:
        self._final_report = final_report
        self._system_message = SystemMessage(
            content=_SYSTEM_PROMPT_TEMPLATE.format(report_summary=_summarize_report(final_report))
        )
        # El historial NO incluye el system message -- se antepone en cada
        # llamada a `ask()` para no depender de que el proveedor soporte
        # mutar un system message ya enviado.
        self._history: list[BaseMessage] = []

    def ask(self, question: str) -> str:
        """
        Envía `question` junto con el reporte (como contexto de sistema) y
        el historial de la conversación al LLM, y devuelve la respuesta.

        Lanza `RuntimeError` si no hay `GOOGLE_API_KEY` configurada: a
        diferencia de `generate_llm_narrative`, esta es una característica
        explícitamente invocada por el usuario, así que debe fallar de
        forma clara en vez de degradarse en silencio.
        """
        if not is_llm_available():
            raise RuntimeError(
                "El chat sobre el reporte requiere GOOGLE_API_KEY configurada "
                "en tu archivo .env (copia .env.example a .env y completa el valor)."
            )

        human_message = HumanMessage(content=question)
        messages: list[BaseMessage] = [self._system_message, *self._history, human_message]

        response = get_llm().invoke(messages)
        answer = _extract_text(response.content) if isinstance(response, AIMessage) else str(response)

        self._history.append(human_message)
        self._history.append(AIMessage(content=answer))

        return answer


_SUMMARY_SYSTEM_PROMPT = """\
Eres el asistente conversacional de una herramienta de auditoría ética de
IA ("Auditor, no Corrector"). Un pipeline determinista (nunca tú) acaba de
calcular el siguiente reporte de auditoría. Tu única tarea es redactar,
en español y para un interesado NO técnico, un resumen ejecutivo breve
(4-6 oraciones u una lista corta) que cubra:

1. El riesgo global del dataset.
2. El riesgo por pilar (fairness, privacidad, accountability, transparencia).
3. Los 2-3 hallazgos más severos, en lenguaje claro.

Reglas estrictas: no inventes datos que no estén en el reporte, no cambies
ni cuestiones ningún `risk_level` (son HECHOS ya calculados), y nunca
sugieras que esta herramienta puede modificar/corregir el dataset o el
modelo -- solo diagnostica y explica.

--- REPORTE DE AUDITORÍA (resumen) ---
{report_summary}
--- FIN DEL REPORTE ---
"""


def _deterministic_report_summary(final_report: dict) -> str:
    """
    Resumen ejecutivo plantillado, sin LLM, construido directamente de
    `final_report`.

    Es el resumen que SIEMPRE debe poder mostrarse en el chat -- a
    diferencia de `generate_llm_narrative` (que enriquece opcionalmente un
    hallazgo ya explicado por `generate_reasoning_chain`), aquí el chat es
    la interfaz principal y no puede quedar vacío tras correr una
    auditoría, con o sin `GOOGLE_API_KEY` configurada.
    """
    overall = final_report.get("overall_risk_level", "N/A")
    risk_by_dimension = final_report.get("risk_by_dimension", {}) or {}
    findings = final_report.get("findings", []) or []

    lines = [f"**Riesgo global del dataset: {overall}.**", ""]

    if risk_by_dimension:
        lines.append("**Riesgo por pilar:**")
        for dim, level in risk_by_dimension.items():
            lines.append(f"- {str(dim).title()}: {level}")
        lines.append("")

    severity_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    top_findings = sorted(
        findings,
        key=lambda f: severity_order.get(str(f.get("risk_level", "")).upper(), 99),
    )[:3]

    if top_findings:
        lines.append("**Hallazgos más severos:**")
        for f in top_findings:
            lines.append(
                f"- [{f.get('risk_level', 'N/A')}] {f.get('ethical_dimension', 'N/A')} "
                f"— {f.get('metric_name', 'N/A')}: {f.get('description', 'Sin descripción.')}"
            )
    else:
        lines.append("No se generaron hallazgos de riesgo.")

    lines.append("")
    lines.append(
        "Recuerda: esta herramienta es Auditor, no Corrector -- diagnostica y "
        "explica, pero no modifica el dataset ni el modelo. Puedes ver el "
        "detalle completo en el panel de abajo, o preguntarme lo que quieras "
        "sobre este reporte."
    )
    return "\n".join(lines)


def generate_report_summary(final_report: dict) -> str:
    """
    Resumen ejecutivo del `final_report`, para publicarlo automáticamente
    como primer mensaje del asistente en el chat tras correr una auditoría.

    Intenta usar el LLM (mismo patrón de degradación que
    `generate_llm_narrative`: nunca lanza, se degrada en caso de fallo)
    pero, a diferencia de esa función, SIEMPRE devuelve un string no vacío
    -- si el LLM no está disponible o falla, cae a
    `_deterministic_report_summary`, porque el chat es ahora la interfaz
    principal y no puede quedar sin resumen tras una auditoría exitosa.
    """
    if is_llm_available():
        try:
            prompt = _SUMMARY_SYSTEM_PROMPT.format(report_summary=_summarize_report(final_report))
            response = get_llm().invoke(
                [
                    SystemMessage(content=prompt),
                    HumanMessage(content="Redacta el resumen ejecutivo según las instrucciones anteriores."),
                ]
            )
            text = _extract_text(response.content) if isinstance(response, AIMessage) else str(response)
            if text and text.strip():
                return text
        except Exception:  # noqa: BLE001 - degradar al resumen plantillado, nunca romper el chat
            logger.warning("generate_report_summary: fallo invocando el LLM, se degrada a plantilla.", exc_info=True)

    return _deterministic_report_summary(final_report)
