"""Agente de disparidad condicionada (Capa 2, dimensión «Detección y mitigación de sesgos»): ¿la brecha persiste al comparar
personas con el mismo perfil en los factores que la persona auditora declara legítimos? Refina el hallazgo del agente de
disparidad (sesgo histórico). No elige factores por su cuenta: los declara quien audita (`legitimate_factors`)."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from .verificador import check_conditional_disparity, inconclusive
from ....nucleo.enumeraciones import AgentRole
from ....grafo.estado import AuditState
from ....nucleo.guarda_nodos import audit_node_guard, context_suspicion
from ....nucleo.herramientas.lectura_csv import leer_csv

logger = logging.getLogger(__name__)


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def _columns(raw: object) -> list[str]:
    """`legitimate_factors` llega como lista o como 'a,b,c'."""
    if isinstance(raw, str):
        return [c.strip() for c in raw.split(",") if c.strip()]
    return [str(c).strip() for c in (raw or []) if str(c).strip()]


@audit_node_guard(AgentRole.CONDITIONAL_DISPARITY_AGENT)
def conditional_disparity_agent_node(state: AuditState) -> dict:
    """
    Lee de `dataset_metadata`: `target_column` (Y), `sensitive_attribute`, `favorable_outcome` y `legitimate_factors`
    (columnas que la persona auditora considera explicaciones legítimas de una diferencia). Si falta alguna o el CSV no se
    puede leer, el hallazgo es INCONCLUSIVE con el motivo; nada se rellena ni se supone.
    """
    metadata = state.dataset_metadata
    target = _text(metadata.get("target_column") or metadata.get("outcome_column"))
    sensitive = _text(metadata.get("sensitive_attribute"))
    favorable = metadata.get("favorable_outcome")
    factors = _columns(metadata.get("legitimate_factors"))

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
            finding = check_conditional_disparity(df, target, sensitive, favorable, factors)
    finding = finding.model_copy(update={"context_suspected": context_suspicion(state.context_analysis, "HISTORICAL")})
    logger.info("CONDITIONAL_DISPARITY_AGENT: estado=%s", finding.status.value)
    return {"findings": [finding.model_dump(mode="json")]}
