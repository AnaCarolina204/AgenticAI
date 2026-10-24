"""Agente de re-identificación (Capa 2, dimensión «Privacidad diferencial y anonimización»). Lee de `dataset_metadata`:
`quasi_identifiers` (los declara la persona auditora) y, opcionalmente, `sensitive_attribute`. Nunca elige columnas por su cuenta."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from ....nucleo.ontologia.enumeraciones import AgentRole
from ....nucleo.ontologia.estado import AuditState
from .verificador import check_reidentification, inconclusive
from ....nucleo.guarda_nodos import audit_node_guard

logger = logging.getLogger(__name__)


def _columns(raw: object) -> list[str]:
    if isinstance(raw, str):
        return [c.strip() for c in raw.split(",") if c.strip()]
    return [str(c).strip() for c in (raw or []) if str(c).strip()]


@audit_node_guard(AgentRole.REIDENTIFICATION_AGENT)
def reidentification_agent_node(state: AuditState) -> dict:
    metadata = state.dataset_metadata
    path = Path(state.dataset_reference)
    try:
        df = pd.read_csv(path)
    except Exception as exc:  # noqa: BLE001 - un archivo ilegible es una respuesta INCONCLUSIVE, no un fallo mudo
        finding = inconclusive(f"no se pudo leer el dataset '{path.name}' como CSV ({type(exc).__name__}).")
    else:
        sensitive = "" if metadata.get("sensitive_attribute") is None else str(metadata.get("sensitive_attribute")).strip()
        finding = check_reidentification(df, _columns(metadata.get("quasi_identifiers")), sensitive)
    logger.info("REIDENTIFICATION_AGENT: estado=%s", finding.status.value)
    return {"findings": [finding.model_dump(mode="json")]}
