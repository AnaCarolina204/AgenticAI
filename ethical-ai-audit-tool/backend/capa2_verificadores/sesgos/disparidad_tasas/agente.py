"""Agente de disparidad (Capa 2, dimensión «Detección y mitigación de sesgos»): verifica con los datos la hipótesis de
sesgo histórico de la Capa 1. No depende de que la Capa 1 haya sospechado nada: siempre verifica; la sospecha solo se
registra en el hallazgo (`context_suspected`) para contrastarla."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from .verificador import check_disparity, inconclusive
from ....nucleo.enumeraciones import AgentRole
from ....grafo.estado import AuditState
from ....nucleo.guarda_nodos import audit_node_guard, context_suspicion
from ....nucleo.herramientas.lectura_csv import leer_csv

logger = logging.getLogger(__name__)


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


@audit_node_guard(AgentRole.DISPARITY_AGENT)
def disparity_agent_node(state: AuditState) -> dict:
    """
    Declaraciones que lee de `dataset_metadata` (donde las declara la persona auditora):
    `target_column` (Y), `sensitive_attribute` y `favorable_outcome` (qué valor de Y es el favorable: no se adivina).
    Si falta alguna o el CSV no se puede leer, entrega un hallazgo INCONCLUSIVE con el motivo.
    """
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
        finding = inconclusive("falta declarar " + "; ".join(missing) + ". No se eligen grupos ni valores por cuenta propia.")
    else:
        path = Path(state.dataset_reference)
        try:
            df = leer_csv(path)
        except Exception as exc:  # noqa: BLE001 - un archivo ilegible es una respuesta INCONCLUSIVE, no un fallo mudo
            finding = inconclusive(f"no se pudo leer el dataset '{path.name}' como CSV ({type(exc).__name__}).")
        else:
            finding = check_disparity(df, target, sensitive, favorable, _text(metadata.get("reference_group")) or None)

    finding = finding.model_copy(update={"context_suspected": context_suspicion(state.context_analysis, "HISTORICAL")})
    logger.info("DISPARITY_AGENT: estado=%s sospecha_capa1=%s", finding.status.value, finding.context_suspected)
    return {"findings": [finding.model_dump(mode="json")]}
