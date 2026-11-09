"""Agente de simulación de anonimización (módulo OPCIONAL; ver `nucleo/modulos.py`). Lee los cuasi-identificadores y el k de quien audita, y el número de rangos (`generalization_bins`). Desconectado, no hace nada."""
from __future__ import annotations

import logging
from pathlib import Path

from .verificador import check_anonymization, inconclusive
from ..reidentificacion.agente import _columns
from ..reidentificacion.verificador import valid_k_threshold
from ....esquemas.declaraciones import valid_numeric_declaration
from ....grafo.estado import AuditState
from ....nucleo.herramientas.lectura_csv import leer_csv
from ....nucleo.enumeraciones import AgentRole
from ....nucleo.guarda_nodos import audit_node_guard
from ....nucleo.modulos import is_enabled

logger = logging.getLogger(__name__)


@audit_node_guard(AgentRole.ANONYMIZATION_SIMULATION_AGENT)
def anonymization_simulation_agent_node(state: AuditState) -> dict:
    if not is_enabled(state, "anonymization_simulation"):
        logger.info("ANONYMIZATION_SIMULATION_AGENT: módulo desconectado; nodo omitido.")
        return {}
    metadata = state.dataset_metadata
    path = Path(state.dataset_reference)
    try:
        k_threshold = valid_k_threshold(metadata.get("k_threshold"))
        bins = valid_numeric_declaration("generalization_bins", metadata.get("generalization_bins"))
    except ValueError as exc:
        finding = inconclusive(str(exc) + ". No se simuló con un valor distinto al declarado.")
    else:
        try:
            df = leer_csv(path)
        except Exception as exc:  # noqa: BLE001 - un archivo ilegible es una respuesta INCONCLUSIVE, no un fallo mudo
            finding = inconclusive(f"no se pudo leer el dataset '{path.name}' como CSV ({type(exc).__name__}).", k_threshold, bins)
        else:
            finding = check_anonymization(df, _columns(metadata.get("quasi_identifiers")), k_threshold, bins)
    logger.info("ANONYMIZATION_SIMULATION_AGENT: estado=%s", finding.status.value)
    return {"findings": [finding.model_dump(mode="json")]}
