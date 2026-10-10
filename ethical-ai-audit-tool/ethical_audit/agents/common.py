"""Utilidades compartidas por los agentes."""
from __future__ import annotations

import functools
import logging
from typing import Callable

from ..ontology.enums import AgentRole
from ..ontology.state import AuditState

logger = logging.getLogger(__name__)


class MissingAuditVariable(ValueError):
    """Falta una variable que la auditoría necesita y que NO tiene valor por defecto a propósito."""


def audit_node_guard(
    role: AgentRole,
) -> Callable[[Callable[[AuditState], dict]], Callable[[AuditState], dict]]:
    """
    Decorador de aislamiento de fallos para nodos del grafo.

    Un fallo en un nodo (ej. una variable de contexto sin declarar) no debe tumbar el grafo: se captura la
    excepción y se registra en `error_log`, de modo que el llamador recibe el motivo en vez de una traza.
    """

    def decorator(node_fn: Callable[[AuditState], dict]) -> Callable[[AuditState], dict]:
        @functools.wraps(node_fn)
        def wrapper(state: AuditState) -> dict:
            try:
                return node_fn(state)
            except Exception as exc:  # noqa: BLE001 - aislamiento de fallos intencional
                logger.exception("%s: fallo procesando audit_id=%s", role.value, state.audit_id)
                return {"error_log": [f"[{role.value}] {type(exc).__name__}: {exc}"]}

        return wrapper

    return decorator
