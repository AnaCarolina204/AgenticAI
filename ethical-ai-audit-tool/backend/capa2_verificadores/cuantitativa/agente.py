"""Evaluador cuantitativo (Capa 2): ejecuta con los datos el plan de auditoría que emitió la Capa 1.

Es determinista (sin LLM). Necesita el `layer1_plan` de la ficha de contexto: si la Capa 1 cayó al modo determinista
(sin clave, índice sin construir, cuota agotada) o el uso está fuera de alcance, no hay plan que ejecutar y el nodo se
omite; los verificadores de sesgo y de privacidad existentes corren igualmente, porque no dependen de ese plan.
"""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from .evaluador_cuantitativo import Capa2EvaluadorCuantitativo
from ...nucleo.enumeraciones import AgentRole
from ...grafo.estado import AuditState
from ...nucleo.guarda_nodos import audit_node_guard
from ...nucleo.herramientas.lectura_csv import leer_csv

logger = logging.getLogger(__name__)


@audit_node_guard(AgentRole.QUANTITATIVE_EVALUATOR)
def quantitative_evaluator_node(state: AuditState) -> dict:
    """Lee `context_analysis["layer1_plan"]` y el CSV de `dataset_reference`; escribe `layer2_report`.

    Lo que declara la persona (`favorable_outcome`, `favorable_threshold`, `reference_groups`) ya viaja dentro del plan,
    con origen DECLARADO: aquí no se vuelve a leer, para que haya una única fuente. La excepción son los cuasi-identificadores
    (`quasi_identifiers`): no forman parte del plan, así que se leen de la declaración y mandan sobre los inferidos."""
    plan = (state.context_analysis or {}).get("layer1_plan")
    if not plan:
        logger.info("QUANTITATIVE_EVALUATOR: sin plan de la Capa 1, nodo omitido.")
        return {}
    df = leer_csv(Path(state.dataset_reference))  # un CSV ilegible lo registra audit_node_guard en error_log
    raw = state.dataset_metadata.get("quasi_identifiers")
    declarados = [c.strip() for c in raw.split(",") if c.strip()] if isinstance(raw, str) else [str(c) for c in (raw or [])]
    report = Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(plan, cuasi_identificadores=declarados)
    logger.info("QUANTITATIVE_EVALUATOR: estado=%s pruebas=%s", report.resumen_ejecucion["estado_general"], report.resumen_ejecucion["total_pruebas"])
    return {"layer2_report": report.model_dump(mode="json")}
