"""Agente de sensibilidad a los cuasi-identificadores (módulo OPCIONAL; ver `nucleo/modulos.py`). Lee las mismas declaraciones que el agente de reidentificación. Desconectado, no hace nada."""
from __future__ import annotations

import logging
from pathlib import Path

from .verificador import check_qi_sensitivity, inconclusive
from ..reidentificacion.agente import _columns
from ..reidentificacion.verificador import valid_k_threshold
from ....grafo.estado import AuditState
from ....nucleo.herramientas.lectura_csv import leer_csv
from ....nucleo.enumeraciones import AgentRole
from ....nucleo.guarda_nodos import audit_node_guard
from ....nucleo.modulos import is_enabled

logger = logging.getLogger(__name__)


@audit_node_guard(AgentRole.QI_SENSITIVITY_AGENT)
def qi_sensitivity_agent_node(state: AuditState) -> dict:
    if not is_enabled(state, "qi_sensitivity"):
        logger.info("QI_SENSITIVITY_AGENT: módulo desconectado; nodo omitido.")
        return {}
    metadata = state.dataset_metadata
    path = Path(state.dataset_reference)
    try:
        k_threshold = valid_k_threshold(metadata.get("k_threshold"))
    except ValueError as exc:
        finding = inconclusive(str(exc) + ". No se evaluó con un umbral distinto al declarado.")
    else:
        try:
            df = leer_csv(path)
        except Exception as exc:  # noqa: BLE001 - un archivo ilegible es una respuesta INCONCLUSIVE, no un fallo mudo
            finding = inconclusive(f"no se pudo leer el dataset '{path.name}' como CSV ({type(exc).__name__}).", k_threshold)
        else:
            finding = check_qi_sensitivity(df, _columns(metadata.get("quasi_identifiers")), k_threshold)
    logger.info("QI_SENSITIVITY_AGENT: estado=%s", finding.status.value)
    return {"findings": [finding.model_dump(mode="json")]}
