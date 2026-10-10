"""Estado global del grafo (`AuditState`) -- Stateful Graph Architecture."""
from __future__ import annotations

import operator
import uuid
from datetime import datetime, timezone
from typing import Annotated, Any, Optional

from pydantic import BaseModel, Field

from .enums import AuditStatus


class AuditState(BaseModel):
    """
    Estado compartido por los nodos del grafo.

    `error_log` lleva el reducer `operator.add` porque `audit_node_guard` escribe ahí los fallos de
    un nodo sin tumbar el grafo; así sigue siendo seguro cuando se añadan más nodos en paralelo.
    El resto de campos los escribe un único nodo, por lo que la sobreescritura simple es correcta.
    """

    audit_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    dataset_reference: str
    # Lo que el auditor declara sobre el dataset (dominio, Y*, Y, descripción de Y, atributo protegido, ...).
    dataset_metadata: dict[str, Any] = Field(default_factory=dict)

    status: AuditStatus = AuditStatus.PENDING
    error_log: Annotated[list[str], operator.add] = Field(default_factory=list)

    # Análisis de contexto/encuadre (Y* vs Y) producido por `context_agent`. None si el metadato no
    # declara `application_domain` (nodo omitido) o si el agente se detuvo con un error.
    context_analysis: Optional[dict[str, Any]] = None

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
