"""Reportero de gobernanza (Capa 3): consolida el plan de la Capa 1 y el reporte de la Capa 2 en un dictamen.

Es determinista (sin LLM) y es el último nodo del grafo: espera a que terminen las tres ramas paralelas (verificadores
de sesgo, privacidad y evaluador cuantitativo). Necesita `context_analysis["layer1_plan"]` y `layer2_report`; si falta
alguno (la Capa 1 cayó al modo determinista, el uso está fuera de alcance o la Capa 2 falló) no hay qué consolidar y el
nodo se omite.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from .reportero_capa3 import Capa3ReporteroGobernanza
from ..nucleo.enumeraciones import AgentRole
from ..grafo.estado import AuditState
from ..nucleo.guarda_nodos import audit_node_guard

logger = logging.getLogger(__name__)


def _latencia_segundos(created_at: datetime) -> float:
    """Segundos desde que se creó el estado (arranque del pipeline) hasta ahora. Un `created_at` sin zona se asume UTC."""
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    return max(0.0, (datetime.now(timezone.utc) - created_at).total_seconds())


def start_clock_node(state: AuditState) -> dict:
    """Primer nodo del grafo: fija el arranque real del pipeline para medir la latencia total de la auditoría."""
    return {"pipeline_started_at": datetime.now(timezone.utc)}


@audit_node_guard(AgentRole.GOVERNANCE_REPORTER)
def governance_reporter_node(state: AuditState) -> dict:
    """Escribe `governance_report`. La latencia es el tiempo transcurrido desde que arrancó el pipeline (`created_at`)
    hasta que este nodo empieza (`pipeline_started_at`; si falta, `created_at`): como espera a todas las ramas, cubre toda la auditoría salvo este mismo paso."""
    plan = (state.context_analysis or {}).get("layer1_plan")
    if not plan or not state.layer2_report:
        logger.info("GOVERNANCE_REPORTER: falta el plan de la Capa 1 o el reporte de la Capa 2; nodo omitido.")
        return {}
    cobertura = (state.coordination_report or {}).get("coverage")
    dictamen = Capa3ReporteroGobernanza().generar_dictamen(
        plan, state.layer2_report, _latencia_segundos(state.pipeline_started_at or state.created_at), hallazgos=state.findings, cobertura=cobertura, declaraciones=state.dataset_metadata,
    )
    logger.info(
        "GOVERNANCE_REPORTER: estado=%s ICA=%s TCD=%s", dictamen.estado_global,
        dictamen.metricas_tesis.indice_coincidencia_auditoria_ica, dictamen.metricas_tesis.tasa_cobertura_dimensiones_tcd,
    )
    return {"governance_report": dictamen.model_dump(mode="json")}
