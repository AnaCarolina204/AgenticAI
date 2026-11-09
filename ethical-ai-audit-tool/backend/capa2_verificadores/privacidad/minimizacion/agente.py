"""Agente de minimización de datos (Capa 2, dimensión «Privacidad diferencial y anonimización»). Lee de `dataset_metadata` lo que declara la persona
auditora: `necessary_columns` (las que el modelo necesita para su objetivo) y, para saber qué más necesita la auditoría, `target_column`,
`ground_truth_column`, `sensitive_attribute`, `quasi_identifiers` y `legitimate_factors`. Nunca elige columnas necesarias por su cuenta."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from ....nucleo.enumeraciones import AgentRole
from ....grafo.estado import AuditState
from .verificador import check_minimization, inconclusive
from ....nucleo.guarda_nodos import audit_node_guard
from ..reidentificacion.agente import _columns
from ....nucleo.herramientas.lectura_csv import leer_csv

logger = logging.getLogger(__name__)


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


@audit_node_guard(AgentRole.MINIMIZATION_AGENT)
def minimization_agent_node(state: AuditState) -> dict:
    metadata = state.dataset_metadata
    path = Path(state.dataset_reference)
    try:
        df = leer_csv(path)
    except Exception as exc:  # noqa: BLE001 - un archivo ilegible es una respuesta INCONCLUSIVE, no un fallo mudo
        finding = inconclusive(f"no se pudo leer el dataset '{path.name}' como CSV ({type(exc).__name__}).")
    else:
        finding = check_minimization(
            df, _columns(metadata.get("necessary_columns")), _text(metadata.get("target_column") or metadata.get("outcome_column")),
            _text(metadata.get("ground_truth_column")), _text(metadata.get("sensitive_attribute")),
            _columns(metadata.get("quasi_identifiers")), _columns(metadata.get("legitimate_factors")),
        )
    logger.info("MINIMIZATION_AGENT: estado=%s", finding.status.value)
    return {"findings": [finding.model_dump(mode="json")]}
