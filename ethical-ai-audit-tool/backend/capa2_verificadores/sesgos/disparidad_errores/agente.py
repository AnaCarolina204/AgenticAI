"""Agente de disparidad de errores (Capa 2): verifica con los datos un indicio del sesgo de medición/encuadre de la Capa 1
comparando la decisión registrada con un resultado real declarado. Sin esa segunda columna no hay con qué comparar: lo dice."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from .verificador import check_error_disparity, inconclusive
from ....nucleo.enumeraciones import AgentRole
from ....grafo.estado import AuditState
from ....nucleo.guarda_nodos import audit_node_guard, context_suspicion
from ....nucleo.herramientas.lectura_csv import leer_csv

logger = logging.getLogger(__name__)


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


@audit_node_guard(AgentRole.ERROR_DISPARITY_AGENT)
def error_disparity_agent_node(state: AuditState) -> dict:
    """
    Declaraciones que lee de `dataset_metadata`: `target_column` (la decisión registrada), `favorable_outcome`, `sensitive_attribute`,
    `ground_truth_column` (la columna con el resultado real posterior) y `ground_truth_positive` (qué valor de esa columna es el positivo).
    """
    metadata = state.dataset_metadata
    decision, sensitive = _text(metadata.get("target_column")), _text(metadata.get("sensitive_attribute"))
    favorable = metadata.get("favorable_outcome")
    truth, truth_positive = _text(metadata.get("ground_truth_column")), metadata.get("ground_truth_positive")

    missing = [
        f"'{name}' ({meaning})"
        for name, value, meaning in (
            ("ground_truth_column", truth, "la columna con el resultado real posterior a la decisión"),
            ("ground_truth_positive", _text(truth_positive), "qué valor de ese resultado real es el positivo"),
            ("target_column", decision, "la columna de la decisión registrada"),
            ("favorable_outcome", _text(favorable), "qué valor de la decisión es el favorable"),
            ("sensitive_attribute", sensitive, "el atributo protegido que define los grupos"),
        )
        if not value
    ]
    if missing:
        finding = inconclusive("falta declarar " + "; ".join(missing) + ". Sin un resultado real con el que comparar la decisión no hay disparidad de errores que medir.")
    else:
        path = Path(state.dataset_reference)
        try:
            df = leer_csv(path)
        except Exception as exc:  # noqa: BLE001
            finding = inconclusive(f"no se pudo leer el dataset '{path.name}' como CSV ({type(exc).__name__}).")
        else:
            finding = check_error_disparity(df, decision, favorable, truth, truth_positive, sensitive, _text(metadata.get("reference_group")) or None)

    finding = finding.model_copy(update={"context_suspected": context_suspicion(state.context_analysis, "FRAMING")})
    logger.info("ERROR_DISPARITY_AGENT: estado=%s sospecha_capa1=%s", finding.status.value, finding.context_suspected)
    return {"findings": [finding.model_dump(mode="json")]}
