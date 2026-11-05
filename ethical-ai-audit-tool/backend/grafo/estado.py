"""Estado global del grafo (`AuditState`) -- Stateful Graph Architecture."""
from __future__ import annotations

import operator
import uuid
from datetime import datetime, timezone
from typing import Annotated, Any, Optional

from pydantic import BaseModel, Field

from ..nucleo.enumeraciones import AuditStatus
from .cronometro import merge_timings
from ..nucleo.modulos import default_modules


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

    # Hallazgos de los agentes que verifican con los datos (Capa 2). Cada agente AÑADE el suyo (reductor `operator.add`),
    # así que varios pueden escribir en paralelo sin pisarse.
    findings: Annotated[list[dict[str, Any]], operator.add] = Field(default_factory=list)

    # Orquestador de sesgos: qué comprobaciones se lanzaron y por qué (`bias_plan`), y el contraste entre lo que sospechaba
    # la Capa 1 y lo que midieron los verificadores (`bias_report`). Los escribe un único nodo cada uno.
    bias_plan: Optional[dict[str, Any]] = None
    bias_report: Optional[dict[str, Any]] = None

    # Evaluador cuantitativo (Capa 2, `layer2_quantitative_evaluator`): reporte con las pruebas de equidad y la privacidad.
    # None si no hubo plan de la Capa 1 que ejecutar (la Capa 1 cayó al modo determinista o el uso está fuera de alcance).
    layer2_report: Optional[dict[str, Any]] = None

    # Módulos opcionales (explicabilidad, gobernanza): cuáles están conectados en esta corrida. Ver `nucleo/modulos.py`.
    optional_modules: dict[str, bool] = Field(default_factory=default_modules)

    # Orquestador raíz: qué dimensiones corrieron y la decisión sobre el atributo protegido (art. 10(5) del Reglamento de IA). Lo escribe un único nodo.
    coordination_report: Optional[dict[str, Any]] = None

    # Dictamen de gobernanza (Capa 3, `layer3_visualization_reporter`): estado global, ICA/TCD, datasheet y acciones.
    # None si falta el plan de la Capa 1 o el reporte de la Capa 2 (no hay nada que consolidar).
    governance_report: Optional[dict[str, Any]] = None

    # Plan previo de la auditoría (qué se puede evaluar con lo declarado y qué falta). Lo escribe `orquestador_raiz/planificador.py`.
    audit_plan: Optional[dict[str, Any]] = None

    # Cuánto tardó cada nodo (segundos); lo escribe el cronómetro que envuelve a cada nodo al construir el grafo. Ver `grafo/cronometro.py`.
    node_timings: Annotated[dict[str, float], merge_timings] = Field(default_factory=dict)

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    # Arranque real del pipeline: lo escribe el primer nodo del grafo. `created_at` no sirve para medir la latencia, porque
    # si quien invoca el grafo no lo pasa, se vuelve a crear (con la hora actual) en cada nodo.
    pipeline_started_at: Optional[datetime] = None
