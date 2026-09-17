"""Herramienta determinista (Tool / Function Calling) para la dimensión Fairness."""
from __future__ import annotations

import hashlib
import logging
from typing import Any

from langchain_core.tools import tool

logger = logging.getLogger(__name__)


@tool
def calculate_demographic_parity_difference(
    dataset_reference: str,
    sensitive_attribute: str = "gender",
) -> dict[str, Any]:
    """
    Calcula la Diferencia de Paridad Demográfica (Demographic Parity
    Difference), una de las métricas centrales de Fairlearn para detectar
    sesgo de equidad grupal entre subgrupos de un atributo sensible.

    NOTA DE DISEÑO (PoC de este bloque): se SIMULA el resultado con un hash
    estable (SHA-256) de `(dataset_reference, sensitive_attribute)` en vez
    de invocar `fairlearn.metrics.demographic_parity_difference` sobre un
    DataFrame real. Esto valida el contrato de invocación de herramienta
    (Tool/Function Calling) de forma end-to-end, íntegramente determinista
    y reproducible, sin acoplar aún la arquitectura a la carga real de
    datos (que se integra en el siguiente bloque de desarrollo). La
    sustitución por la llamada real queda aislada a esta única función.
    """
    digest = hashlib.sha256(f"{dataset_reference}:{sensitive_attribute}".encode("utf-8")).hexdigest()
    simulated_value = round((int(digest[:8], 16) % 1000) / 1000 * 0.5, 4)  # Rango simulado: [0.0, 0.5)

    logger.info(
        "TOOL_INVOKED calculate_demographic_parity_difference dataset=%s attr=%s result=%s",
        dataset_reference, sensitive_attribute, simulated_value,
    )

    return {
        "metric_name": "demographic_parity_difference",
        "metric_value": simulated_value,
        "sensitive_attribute": sensitive_attribute,
        "tool_source": "fairlearn.metrics (simulado en esta fase)",
    }
