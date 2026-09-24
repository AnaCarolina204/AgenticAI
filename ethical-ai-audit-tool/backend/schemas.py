"""Modelos Pydantic de request/response de la API -- el contrato exacto
acordado con el frontend React (ver descripción de la tarea de backend).

Cada campo lleva `Field(..., description=...)` (o, para los que no tienen
default, `Field(description=...)`) en vez de solo un comentario, porque
FastAPI vuelca esas descripciones automáticamente en `/docs` (Swagger UI) y
en `/openapi.json` -- documentar aquí es documentación que el frontend y
cualquier cliente HTTP ven directamente en la especificación, no solo quien
lee el código fuente.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class AuditRequest(BaseModel):
    """
    Cuerpo de `POST /api/audit/{dataset_id}`: el mapeo de columnas que el
    usuario configuró en el frontend para el dataset ya subido/registrado
    (identificado por `dataset_id` en la URL, no en este body).
    """

    dataset_metadata: dict[str, Any] = Field(
        ...,
        description=(
            "Mapeo de columnas del dataset a los roles que espera el grafo de "
            "auditoría (atributo sensible, variable objetivo, columnas con PII, "
            "columna de predicción, etc.). Mismo shape que produce "
            "`DEFAULT_CONFIG.to_dataset_metadata()` en config/audit_config.py; "
            "el frontend lo prellena con GET /api/config/defaults y permite "
            "editarlo antes de ejecutar la auditoría."
        ),
    )


class ChatGeneralRequest(BaseModel):
    """
    Cuerpo de `POST /api/chat/general`: una pregunta libre del usuario sobre
    la herramienta en sí, hecha ANTES de tener un `final_report` (por eso no
    lleva ni reporte ni historial -- ver `answer_general_question` en
    `ethical_audit/llm/chat.py`, que no mantiene contexto entre preguntas).
    """

    question: str = Field(
        ...,
        description="Pregunta del usuario sobre qué es o cómo funciona la herramienta (sin reporte todavía cargado).",
    )


class ChatHistoryTurn(BaseModel):
    """
    Un turno de la conversación de chat sobre el reporte, en el shape típico
    de frontends de chat (`{"role": ..., "content": ...}`). El backend es sin
    estado (ver `ethical_audit/llm/chat.ask_about_report`), así que es el
    frontend quien acumula y reenvía la lista completa de turnos en cada
    request a `/api/chat/report`.
    """

    role: Literal["user", "assistant"] = Field(
        ...,
        description="Quién emitió este turno: 'user' (pregunta del usuario) o 'assistant' (respuesta previa del LLM).",
    )
    content: str = Field(..., description="Texto del turno (la pregunta o la respuesta, según `role`).")


class ChatReportRequest(BaseModel):
    """
    Cuerpo de `POST /api/chat/report`: una pregunta nueva sobre un
    `final_report` ya generado, junto con todo el historial previo de la
    conversación -- necesario porque el backend no conserva estado entre
    requests (a diferencia de `ReportChatAgent`, usado por el script de
    terminal `chat_with_report.py`, que sí mantiene una instancia con
    historial interno).
    """

    final_report: dict[str, Any] = Field(
        ...,
        description=(
            "El reporte de auditoría completo devuelto por POST /api/audit/{dataset_id} "
            "(campo `final_report` de esa respuesta), reenviado tal cual para dar "
            "contexto al LLM en cada pregunta."
        ),
    )
    question: str = Field(..., description="La pregunta nueva del usuario sobre el reporte.")
    history: list[ChatHistoryTurn] = Field(
        default=[],
        description=(
            "Historial de turnos previos de esta conversación, en orden cronológico. "
            "Vacío en la primera pregunta sobre un reporte dado."
        ),
    )


class ChatSummaryRequest(BaseModel):
    """
    Cuerpo de `POST /api/chat/summary`: pide el resumen ejecutivo
    plantillado/generado por LLM de un `final_report` ya calculado, para
    publicarlo como primer mensaje del chat tras correr una auditoría (ver
    `generate_report_summary`, que nunca lanza y siempre devuelve texto).
    """

    final_report: dict[str, Any] = Field(
        ...,
        description="El reporte de auditoría completo (mismo shape que en ChatReportRequest) sobre el que se resume.",
    )
