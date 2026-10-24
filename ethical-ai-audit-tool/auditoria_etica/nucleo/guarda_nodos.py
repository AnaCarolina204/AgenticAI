"""Utilidades compartidas por los agentes."""
from __future__ import annotations

import functools
import logging
from typing import Any, Callable, Optional

from .ontologia.enumeraciones import AgentRole
from .ontologia.estado import AuditState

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


def context_suspicion(context_analysis: Optional[dict[str, Any]], bias_type: str) -> Optional[bool]:
    """¿La Capa 1 sospechaba este tipo de sesgo? None si no hubo ficha de contexto (omitida, fallida o fuera de alcance)."""
    if not context_analysis:
        return None
    for hypothesis in context_analysis.get("bias_hypotheses") or []:
        bias = hypothesis.get("bias_type")
        if getattr(bias, "value", bias) == bias_type:
            return bool(hypothesis.get("suspected"))
    return None
