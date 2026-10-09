"""Esquema del estado global del grafo (AuditState) -- Stateful Graph Architecture."""
from __future__ import annotations

import operator
import uuid
from datetime import datetime, timezone
from typing import Annotated, Any, Optional

from pydantic import BaseModel, Field

from .enums import AuditStatus, EthicalDimension
from .messages import AgentCommunicationMessage


def _merge_unique_dimensions(
    left: list[EthicalDimension], right: list[EthicalDimension]
) -> list[EthicalDimension]:
    """
    Reducer personalizado para `completed_dimensions`.

    Se usa un merge por conjunto (en vez de `operator.add`) para que, ante
    un reintento/re-ejecución del mismo nodo worker, la dimensión no quede
    duplicada en la lista -- `operator.add` simplemente concatenaría y
    permitiría duplicados.
    """
    merged = list(left)
    for item in right:
        if item not in merged:
            merged.append(item)
    return merged


class AuditState(BaseModel):
    """
    Estado global compartido por todos los nodos del grafo.

    Decisión de diseño clave: los campos `messages`, `completed_dimensions`
    y `error_log` están anotados con `Annotated[Tipo, reducer]`. Esto NO es
    cosmético: los 4 agentes especialistas se ejecutan en paralelo dentro
    del MISMO superstep de LangGraph y todos escriben en estos 3 campos. Un
    canal de estado sin reducer solo admite una escritura por superstep
    (semántica "last write wins"); con 4 escrituras concurrentes, LangGraph
    lanzaría `InvalidUpdateError` si no se declara cómo fusionarlas. Los
    demás campos (status, pending_dimensions, final_report, ...) los
    escribe siempre un único nodo (Supervisor o Consolidador), por lo que
    no necesitan reducer: la sobreescritura simple es correcta ahí.
    """

    audit_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    dataset_reference: str
    dataset_metadata: dict[str, Any] = Field(default_factory=dict)

    # Referencia opcional a un artefacto de modelo entrenado (ej. ruta a un
    # .pkl/.onnx o URI de un model registry). Las 4 métricas actuales solo
    # necesitan el dataset, pero las herramientas de explicabilidad de
    # modelo previstas a futuro (LIME, SHAP, InterpretML) requieren un
    # modelo entrenado sobre el que generar explicaciones -- sin este campo
    # no hay forma de pasarle un modelo real a TransparencyAgent.
    model_reference: Optional[str] = None

    status: AuditStatus = AuditStatus.PENDING
    pending_dimensions: list[EthicalDimension] = Field(default_factory=list)

    completed_dimensions: Annotated[list[EthicalDimension], _merge_unique_dimensions] = Field(
        default_factory=list
    )
    messages: Annotated[list[AgentCommunicationMessage], operator.add] = Field(default_factory=list)
    error_log: Annotated[list[str], operator.add] = Field(default_factory=list)

    # Análisis de contexto/encuadre (Y* vs Y) producido por `context_agent`
    # ANTES de los especialistas. Lo escribe un único nodo -> sin reducer. Es
    # None si el metadato no declara `application_domain` (nodo omitido).
    context_analysis: Optional[dict[str, Any]] = None

    final_report: Optional[dict[str, Any]] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
