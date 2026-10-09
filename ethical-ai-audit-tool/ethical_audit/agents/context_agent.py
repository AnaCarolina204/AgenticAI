"""Agente de Contexto y Formulación del Problema: se ejecuta ANTES de los especialistas."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from ..context.analyzer import analyze_problem_context
from ..context.schema import ProblemContextInput
from ..ontology.enums import AgentRole
from ..ontology.state import AuditState
from .common import MissingAuditVariable, audit_node_guard

logger = logging.getLogger(__name__)


def _split_columns(raw: object) -> list[str]:
    """`proxy_feature_columns` llega como 'a,b,c' desde `AuditConfig`; `quasi_identifiers` como lista."""
    if isinstance(raw, str):
        return [c.strip() for c in raw.split(",") if c.strip()]
    return [str(c) for c in (raw or [])]


# Variables sin las cuales no hay brecha Y* vs Y que auditar: no se rellenan con texto vacío.
REQUIRED_CONTEXT_VARIABLES = {
    "intended_objective": "Y*: qué se quiere decidir realmente",
    "target_column": "Y: la columna que registra el resultado",
    "target_description": "qué representa Y y cómo se generó",
}


def _text(value: object) -> str:
    """`None` es "sin valor", no el texto 'None'."""
    return "" if value is None else str(value).strip()


def _missing_context_variables(metadata: dict) -> list[str]:
    missing = []
    for key, meaning in REQUIRED_CONTEXT_VARIABLES.items():
        value = metadata.get("target_column") or metadata.get("outcome_column") if key == "target_column" else metadata.get(key)
        if not _text(value):
            missing.append(f"'{key}' ({meaning})")
    return missing


def _unknown_columns(dataset_reference: str, metadata: dict) -> list[str]:
    """Columnas declaradas que no existen en el dataset. Solo se comprueba si el archivo se puede leer."""
    path = Path(dataset_reference)
    if not path.is_file():
        return []
    try:
        header = set(pd.read_csv(path, nrows=0).columns)
    except Exception:  # noqa: BLE001 - un formato no legible no es un error de contexto
        return []
    declared = {
        "target_column": [metadata.get("target_column") or metadata.get("outcome_column")],
        "sensitive_attribute": [metadata.get("sensitive_attribute")],
        "proxy_feature_columns": _split_columns(metadata.get("proxy_feature_columns")),
        "quasi_identifiers": _split_columns(metadata.get("quasi_identifiers")),
    }
    return [
        f"'{name}' declarada en {label} no existe en el dataset"
        for label, names in declared.items()
        for name in names
        if _text(name) and _text(name) not in header
    ]


@audit_node_guard(AgentRole.CONTEXT_AGENT)
def context_agent_node(state: AuditState) -> dict:
    """
    Audita Y* vs Y y clasifica el riesgo del dominio antes del análisis cuantitativo.

    No es una quinta dimensión ética: es una precondición, así que escribe en
    `AuditState.context_analysis` (no en `messages`) y no altera
    `risk_by_dimension`. Si el metadato no declara `application_domain`, el
    nodo se omite. Si lo declara pero falta Y*, Y o la descripción de Y, o
    declara columnas que no existen en el dataset, se detiene con un error
    que lista TODOS los problemas (`audit_node_guard` lo registra en
    `error_log`): nada se rellena con texto vacío.
    """
    metadata = state.dataset_metadata
    domain = metadata.get("application_domain")
    if not domain:
        logger.info("CONTEXT_AGENT: sin 'application_domain' en dataset_metadata, nodo omitido.")
        return {}

    problems = [f"falta declarar {m}" for m in _missing_context_variables(metadata)]
    problems += _unknown_columns(state.dataset_reference, metadata)
    if problems:
        raise MissingAuditVariable(
            "El agente de contexto no puede auditar la formulación del problema: " + "; ".join(problems) + "."
        )

    inputs = ProblemContextInput(
        application_domain=_text(domain),
        intended_objective=_text(metadata.get("intended_objective")),
        target_column=_text(metadata.get("target_column") or metadata.get("outcome_column")),
        target_description=_text(metadata.get("target_description")),
        sensitive_attribute=_text(metadata.get("sensitive_attribute")),
        proxy_feature_columns=_split_columns(metadata.get("proxy_feature_columns")),
        quasi_identifiers=_split_columns(metadata.get("quasi_identifiers")),
        organizational_values=_split_columns(metadata.get("organizational_values")),
    )

    analysis, source = analyze_problem_context(inputs)
    analysis["analysis_source"] = source

    logger.info(
        "CONTEXT_AGENT: dominio=%s riesgo=%s framing_bias=%s fuente=%s",
        domain, analysis["risk_level"], analysis["framing_bias_detected"], source,
    )
    return {"context_analysis": analysis}
