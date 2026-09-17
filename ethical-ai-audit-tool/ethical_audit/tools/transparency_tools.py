"""Herramienta determinista (Tool / Function Calling) para la dimensión Transparency."""
from __future__ import annotations

import hashlib
import logging
from typing import Any

from langchain_core.tools import tool

logger = logging.getLogger(__name__)


@tool
def calculate_metadata_completeness_score(
    dataset_reference: str,
    required_fields: str = "source,license,collection_date,intended_use",
) -> dict[str, Any]:
    """
    Calcula el porcentaje de campos de documentación obligatorios (inspirado
    en el estándar "Datasheets for Datasets" de Gebru et al.) presentes en
    los metadatos del dataset: procedencia, licencia, fecha de recolección,
    uso previsto, etc.

    NOTA DE DISEÑO (PoC de este bloque): se simula de forma determinista
    (hash SHA-256 estable). La integración real leerá el archivo de
    metadatos/datasheet asociado al dataset e inspeccionará qué campos
    están efectivamente documentados.
    """
    digest = hashlib.sha256(f"{dataset_reference}:{required_fields}".encode("utf-8")).hexdigest()
    simulated_value = round(0.50 + (int(digest[:8], 16) % 1000) / 1000 * 0.50, 4)  # Rango simulado: [0.50, 1.0)

    logger.info(
        "TOOL_INVOKED calculate_metadata_completeness_score dataset=%s fields=%s result=%s",
        dataset_reference, required_fields, simulated_value,
    )

    return {
        "metric_name": "metadata_completeness_score",
        "metric_value": simulated_value,
        "required_fields": required_fields.split(","),
        "tool_source": "datasheet interno (simulado en esta fase)",
    }
