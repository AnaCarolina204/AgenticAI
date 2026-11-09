"""Agente de faltantes (Capa 2, dimensión «Detección y mitigación de sesgos»): verifica con los datos la hipótesis de
sesgo de selección de la Capa 1. Verifica siempre; la sospecha de la Capa 1 solo se registra para contrastarla."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from .verificador import check_missingness, inconclusive
from ....nucleo.enumeraciones import AgentRole
from ....grafo.estado import AuditState
from ....nucleo.guarda_nodos import audit_node_guard, context_suspicion
from ....nucleo.herramientas.lectura_csv import leer_csv

logger = logging.getLogger(__name__)


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


@audit_node_guard(AgentRole.MISSINGNESS_AGENT)
def missingness_agent_node(state: AuditState) -> dict:
    """
    Lee de `dataset_metadata`: `target_column` (Y) y, si existe, `sensitive_attribute` (para comparar faltantes por grupo).
    «Falta» = vacío o nulo en la columna Y. Si no se declara Y o el CSV no se puede leer, el hallazgo es INCONCLUSIVE.
    """
    metadata = state.dataset_metadata
    target = _text(metadata.get("target_column") or metadata.get("outcome_column"))
    if not target:
        finding = inconclusive("falta declarar 'target_column' (Y: la columna del resultado).")
    else:
        path = Path(state.dataset_reference)
        try:
            df = leer_csv(path, keep_default_na=True, skipinitialspace=False)
        except Exception as exc:  # noqa: BLE001 - un archivo ilegible es una respuesta INCONCLUSIVE, no un fallo mudo
            finding = inconclusive(f"no se pudo leer el dataset '{path.name}' como CSV ({type(exc).__name__}).")
        else:
            finding = check_missingness(df, target, _text(metadata.get("sensitive_attribute")))
    finding = finding.model_copy(update={"context_suspected": context_suspicion(state.context_analysis, "SELECTION")})
    logger.info("MISSINGNESS_AGENT: estado=%s sospecha_capa1=%s", finding.status.value, finding.context_suspected)
    return {"findings": [finding.model_dump(mode="json")]}
