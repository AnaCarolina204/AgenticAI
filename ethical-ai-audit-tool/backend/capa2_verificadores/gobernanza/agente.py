"""Agente de gobernanza y gestión de riesgos (módulo OPCIONAL; ver `nucleo/modulos.py`). Corre DESPUÉS de las demás ramas porque arma el registro de riesgos con sus hallazgos."""
from __future__ import annotations

import logging

from ...grafo.estado import AuditState
from ...nucleo.enumeraciones import AgentRole
from ...nucleo.guarda_nodos import audit_node_guard
from ...nucleo.modulos import is_enabled
from .verificador import check_governance

logger = logging.getLogger(__name__)


@audit_node_guard(AgentRole.GOVERNANCE_RISK_AGENT)
def governance_risk_agent_node(state: AuditState) -> dict:
    if not is_enabled(state, "governance"):
        logger.info("GOVERNANCE_RISK_AGENT: módulo desconectado; nodo omitido.")
        return {}
    finding = check_governance(state.dataset_metadata, list(state.findings), state.context_analysis)
    logger.info("GOVERNANCE_RISK_AGENT: estado=%s", finding.status.value)
    return {"findings": [finding.model_dump(mode="json")]}
