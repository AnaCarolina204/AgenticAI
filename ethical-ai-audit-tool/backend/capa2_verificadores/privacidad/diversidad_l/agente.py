"""Agente de diversidad-l (módulo OPCIONAL; ver `nucleo/modulos.py`). Pide el atributo sensible de privacidad (`privacy_sensitive_attribute`); sin él, responde INCONCLUSIVE. Desconectado, no hace nada."""
from __future__ import annotations

import logging
from pathlib import Path

from .verificador import check_l_diversity, inconclusive
from ..reidentificacion.agente import _columns
from ....esquemas.declaraciones import valid_numeric_declaration
from ....grafo.estado import AuditState
from ....nucleo.herramientas.lectura_csv import leer_csv
from ....nucleo.enumeraciones import AgentRole
from ....nucleo.guarda_nodos import audit_node_guard
from ....nucleo.modulos import is_enabled

logger = logging.getLogger(__name__)


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


@audit_node_guard(AgentRole.L_DIVERSITY_AGENT)
def l_diversity_agent_node(state: AuditState) -> dict:
    if not is_enabled(state, "l_diversity"):
        logger.info("L_DIVERSITY_AGENT: módulo desconectado; nodo omitido.")
        return {}
    metadata = state.dataset_metadata
    path = Path(state.dataset_reference)
    try:
        ell = valid_numeric_declaration("l_threshold", metadata.get("l_threshold"))
    except ValueError as exc:
        finding = inconclusive(str(exc) + ". No se evaluó con un umbral distinto al declarado.")
    else:
        try:
            df = leer_csv(path)
        except Exception as exc:  # noqa: BLE001 - un archivo ilegible es una respuesta INCONCLUSIVE, no un fallo mudo
            finding = inconclusive(f"no se pudo leer el dataset '{path.name}' como CSV ({type(exc).__name__}).", ell)
        else:
            finding = check_l_diversity(df, _columns(metadata.get("quasi_identifiers")), _text(metadata.get("privacy_sensitive_attribute")), ell)
    logger.info("L_DIVERSITY_AGENT: estado=%s", finding.status.value)
    return {"findings": [finding.model_dump(mode="json")]}
