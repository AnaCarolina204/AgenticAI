"""Agente de explicabilidad (módulo OPCIONAL; ver `nucleo/modulos.py`): documentación del dataset y huella de la auditoría. No explica modelos."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from ...grafo.estado import AuditState
from ...nucleo.enumeraciones import AgentRole
from ...nucleo.guarda_nodos import audit_node_guard
from ...nucleo.modulos import is_enabled
from .verificador import check_explainability, inconclusive
from ...nucleo.herramientas.lectura_csv import leer_csv

logger = logging.getLogger(__name__)


@audit_node_guard(AgentRole.EXPLAINABILITY_AGENT)
def explainability_agent_node(state: AuditState) -> dict:
    if not is_enabled(state, "explainability"):
        logger.info("EXPLAINABILITY_AGENT: módulo desconectado; nodo omitido.")
        return {}
    path = Path(state.dataset_reference)
    try:
        df = leer_csv(path)
    except Exception as exc:  # noqa: BLE001 - un archivo ilegible es una respuesta INCONCLUSIVE, no un fallo mudo
        finding = inconclusive(f"no se pudo leer el dataset '{path.name}' como CSV ({type(exc).__name__}).")
    else:
        finding = check_explainability(df, state.dataset_metadata, str(path))
    logger.info("EXPLAINABILITY_AGENT: estado=%s", finding.status.value)
    return {"findings": [finding.model_dump(mode="json")]}
