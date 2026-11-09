"""Agente de mitigación (módulo OPCIONAL; ver `nucleo/modulos.py`). Lee las mismas declaraciones que el agente de disparidad y,
si hay brecha, propone reponderar. Desconectado, no hace nada."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from .verificador import check_mitigation, inconclusive
from ....grafo.estado import AuditState
from ....nucleo.enumeraciones import AgentRole
from ....nucleo.guarda_nodos import audit_node_guard
from ....nucleo.modulos import is_enabled
from ....nucleo.herramientas.lectura_csv import leer_csv

logger = logging.getLogger(__name__)


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


@audit_node_guard(AgentRole.MITIGATION_AGENT)
def mitigation_agent_node(state: AuditState) -> dict:
    if not is_enabled(state, "mitigation"):
        logger.info("MITIGATION_AGENT: módulo desconectado; nodo omitido.")
        return {}
    metadata = state.dataset_metadata
    target = _text(metadata.get("target_column") or metadata.get("outcome_column"))
    sensitive = _text(metadata.get("sensitive_attribute"))
    favorable = metadata.get("favorable_outcome")
    missing = [
        f"'{name}' ({meaning})"
        for name, value, meaning in (
            ("target_column", target, "Y: la columna del resultado"),
            ("sensitive_attribute", sensitive, "el atributo protegido que define los grupos"),
            ("favorable_outcome", _text(favorable), "qué valor de Y es el favorable"),
        )
        if not value
    ]
    if missing:
        finding = inconclusive("falta declarar " + "; ".join(missing) + ".")
    else:
        path = Path(state.dataset_reference)
        try:
            df = leer_csv(path)
        except Exception as exc:  # noqa: BLE001 - un archivo ilegible es una respuesta INCONCLUSIVE, no un fallo mudo
            finding = inconclusive(f"no se pudo leer el dataset '{path.name}' como CSV ({type(exc).__name__}).")
        else:
            conditional = next((f["status"] for f in state.findings if f.get("agent") == "CONDITIONAL_DISPARITY_AGENT"), None)  # corre antes: este nodo va después del consolidador de sesgos
            finding = check_mitigation(df, target, sensitive, favorable, _text(metadata.get("reference_group")) or None, conditional)
    logger.info("MITIGATION_AGENT: estado=%s", finding.status.value)
    return {"findings": [finding.model_dump(mode="json")]}
