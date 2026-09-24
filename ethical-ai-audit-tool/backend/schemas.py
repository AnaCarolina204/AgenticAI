"""Modelos Pydantic de request/response de la API -- el contrato exacto
acordado con el frontend React (ver descripción de la tarea de backend).
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel


class AuditRequest(BaseModel):
    dataset_metadata: dict[str, Any]


class ChatGeneralRequest(BaseModel):
    question: str


class ChatHistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatReportRequest(BaseModel):
    final_report: dict[str, Any]
    question: str
    history: list[ChatHistoryTurn] = []


class ChatSummaryRequest(BaseModel):
    final_report: dict[str, Any]
