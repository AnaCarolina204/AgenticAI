"""Agente conversacional OPCIONAL para responder preguntas sobre un `final_report` ya generado.

A diferencia de `narrative.py` (que se degrada silenciosamente a `None` si
el LLM no está disponible, porque enriquece un pipeline determinista que
debe seguir funcionando sin él), este módulo es una característica
explícitamente invocada por el usuario (`chat_with_report.py`) -- si no hay
`ANTHROPIC_API_KEY`, lo correcto es fallar con un mensaje claro en vez de
fingir que la conversación funcionó.
"""
from __future__ import annotations

import json

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from .client import get_llm, is_llm_available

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

        Lanza `RuntimeError` si no hay `ANTHROPIC_API_KEY` configurada: a
        diferencia de `generate_llm_narrative`, esta es una característica
        explícitamente invocada por el usuario, así que debe fallar de
        forma clara en vez de degradarse en silencio.
        """
        if not is_llm_available():
            raise RuntimeError(
                "El chat sobre el reporte requiere ANTHROPIC_API_KEY configurada "
                "en tu archivo .env (copia .env.example a .env y completa el valor)."
            )

        human_message = HumanMessage(content=question)
        messages: list[BaseMessage] = [self._system_message, *self._history, human_message]

        response = get_llm().invoke(messages)
        answer = response.content if isinstance(response, AIMessage) else str(response)

        self._history.append(human_message)
        self._history.append(AIMessage(content=answer))

        return answer
