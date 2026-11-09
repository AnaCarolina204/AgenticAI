"""Agente de Contexto y Formulación del Problema: la primera capa del sistema."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from .analizador import analyze_problem_context
from ..esquemas.contexto import ProblemContextInput
from ..nucleo.enumeraciones import AgentRole
from ..grafo.estado import AuditState
from ..nucleo.guarda_nodos import MissingAuditVariable, audit_node_guard
from ..nucleo.herramientas.lectura_csv import leer_csv

logger = logging.getLogger(__name__)


# Declaraciones sobre el origen que la Capa 1 lee como texto declarado (clave, rótulo). El resto del origen (consentimiento, período) no cambia el análisis de Y* e Y.
_PROVENANCE_FIELDS = (
    ("dataset_creator", "quién lo creó"), ("dataset_funder", "quién lo financió"), ("dataset_source_reference", "dónde está documentado"),
    ("data_origin", "cómo se recogieron los datos"), ("cleaning_applied", "limpieza aplicada antes de entregarlo"), ("known_limitations", "limitaciones conocidas"),
)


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


def _number(value: object) -> float | None:
    """`favorable_threshold` declarado (número o texto numérico); None si no se declaró. Un valor no numérico es un error de declaración."""
    if value is None or _text(value) == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise MissingAuditVariable(f"'favorable_threshold' debe ser numérico, no {value!r}.") from exc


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
        header = set(leer_csv(path, nrows=0).columns)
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


def _column_types(dataset_reference: str) -> dict[str, str]:
    """Columna -> tipo de dato del dataset (muestra de las primeras filas), para la metadata de la Capa 1. Vacío si no se puede leer."""
    path = Path(dataset_reference)
    if not path.is_file():
        return {}
    try:
        return {str(col): str(dtype) for col, dtype in leer_csv(path, nrows=200).dtypes.items()}
    except Exception:  # noqa: BLE001 - un formato no legible no es un error de contexto
        return {}


@audit_node_guard(AgentRole.CONTEXT_AGENT)
def context_agent_node(state: AuditState) -> dict:
    """
    Audita la formulación del problema (Y* vs Y) y clasifica el riesgo del dominio, ANTES de cualquier
    análisis cuantitativo del dataset. Escribe el resultado en `AuditState.context_analysis`.

    Si el metadato no declara `application_domain`, el nodo se omite. Si lo declara pero falta Y*, Y o la
    descripción de Y, o declara columnas que no existen en el dataset, se detiene con un error que lista
    TODOS los problemas (`audit_node_guard` lo registra en `error_log`): nada se rellena con texto vacío.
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
        dataset_original_purpose=_text(metadata.get("dataset_original_purpose")),
        dataset_provenance="; ".join(f"{label}: {_text(metadata.get(key))}" for key, label in _PROVENANCE_FIELDS if _text(metadata.get(key))),
        creator_track_record=_text(metadata.get("creator_track_record")),
        column_types=_column_types(state.dataset_reference),
        favorable_outcome=_text(metadata.get("favorable_outcome")) or None,
        favorable_threshold=_number(metadata.get("favorable_threshold")),
        reference_groups={str(k): str(v) for k, v in (metadata.get("reference_groups") or {}).items()},
    )

    analysis, source = analyze_problem_context(inputs)
    analysis["analysis_source"] = source

    logger.info(
        "CONTEXT_AGENT: dominio=%s riesgo=%s framing_bias=%s fuente=%s",
        domain, analysis["normative_risk_category"], analysis["framing_bias_suspected"], source,
    )
    return {"context_analysis": analysis}
