"""Herramienta determinista (Tool / Function Calling) para la dimensión Privacy."""
from __future__ import annotations

import hashlib
import logging
from typing import Any

from langchain_core.tools import tool

logger = logging.getLogger(__name__)


@tool
def detect_pii_exposure_rate(
    dataset_reference: str,
    pii_categories: str = "PERSON,EMAIL,PHONE",
) -> dict[str, Any]:
    """
    Calcula la tasa de exposición de Información de Identificación Personal
    (PII) no enmascarada en el dataset.

    NOTA DE DISEÑO (PoC de este bloque): representa la integración futura
    con `presidio-analyzer` (Microsoft Presidio), especializado en
    detección de entidades PII mediante reconocedores basados en
    reglas/NER. Se simula de forma determinista (hash SHA-256 estable) para
    validar el contrato de la herramienta sin requerir aún el motor NLP de
    Presidio.
    """
    digest = hashlib.sha256(f"{dataset_reference}:{pii_categories}".encode("utf-8")).hexdigest()
    simulated_value = round((int(digest[:8], 16) % 1000) / 1000 * 0.3, 4)  # Rango simulado: [0.0, 0.3)

    logger.info(
        "TOOL_INVOKED detect_pii_exposure_rate dataset=%s categories=%s result=%s",
        dataset_reference, pii_categories, simulated_value,
    )

    return {
        "metric_name": "pii_exposure_rate",
        "metric_value": simulated_value,
        "pii_categories": pii_categories,
        "tool_source": "presidio-analyzer (simulado en esta fase)",
    }
