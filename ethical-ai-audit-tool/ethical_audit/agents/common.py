"""Utilidades compartidas por los agentes especialistas (Workers)."""
from __future__ import annotations

import functools
import logging
from typing import Callable

from ..ontology.enums import AgentRole
from ..ontology.state import AuditState

logger = logging.getLogger(__name__)


def audit_node_guard(
    role: AgentRole,
) -> Callable[[Callable[[AuditState], dict]], Callable[[AuditState], dict]]:
    """
    Decorador de aislamiento de fallos para nodos worker.

    En una Orquestación Jerárquica, un fallo en UN agente especialista (ej.
    error al invocar Presidio) no debe tumbar todo el grafo ni impedir que
    el resto de dimensiones terminen de evaluarse. Se captura la excepción
    aquí y se registra en `error_log` (canal con reducer `operator.add`,
    seguro ante escrituras concurrentes de varios agentes en el mismo
    superstep) en vez de dejarla propagar y abortar la ejecución completa.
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


def generate_reasoning_chain(
    *,
    dimension_label: str,
    metric_name: str,
    metric_value: float,
    threshold: float,
    risk_level: str,
) -> list[str]:
    """
    Construye la cadena de razonamiento (Chain-of-Thought) que documenta
    CÓMO se llegó a la conclusión, para que el hallazgo sea auditable sin
    tener que re-ejecutar el pipeline.

    Por diseño se genera de forma determinista (plantilla), sin depender de
    un LLM: si en una fase posterior se conecta un LLM para enriquecer la
    narrativa (In-Context Learning), esta función es el único punto de
    extensión, pero el `risk_level` seguirá calculándose SIEMPRE con
    `classify_risk_level` y nunca con el LLM, para no romper el
    determinismo exigido por el diseño del sistema.
    """
    return [
        f"1. Dimensión ética evaluada: {dimension_label}.",
        f"2. Métrica invocada mediante herramienta determinista: '{metric_name}'.",
        f"3. Valor obtenido: {metric_value} | Umbral de referencia: {threshold}.",
        f"4. metric_value vs. reference_threshold -> nivel de riesgo clasificado: {risk_level}.",
    ]
