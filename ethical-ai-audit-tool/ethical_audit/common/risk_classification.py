"""Clasificación determinista de nivel de riesgo, compartida por los 4 agentes."""
from __future__ import annotations

from ..ontology.enums import RiskLevel


def classify_risk_level(
    metric_value: float,
    reference_threshold: float,
    *,
    higher_is_worse: bool = True,
) -> RiskLevel:
    """
    Clasifica `metric_value` frente a `reference_threshold` en una escala
    ordinal de 4 niveles.

    Se centraliza en una única función (en vez de duplicar la lógica en
    cada agente) para garantizar que las 4 dimensiones éticas se clasifiquen
    bajo el MISMO criterio determinista y que sus niveles de riesgo sean
    comparables entre sí (necesario para que el Consolidador pueda calcular
    un "riesgo global" tomando el máximo entre dimensiones heterogéneas).

    `higher_is_worse` resuelve la polaridad de cada métrica sin necesidad de
    una función por dimensión:
      - True  -> el umbral es un TECHO (ej. sesgo, exposición de PII):
                 superarlo es indeseable.
      - False -> el umbral es un PISO / mínimo aceptable (ej. calidad de
                 datos, completitud documental): no alcanzarlo es indeseable.
    """
    if reference_threshold <= 0:
        raise ValueError("reference_threshold debe ser > 0 para poder calcular una proporción.")

    ratio = metric_value / reference_threshold

    if higher_is_worse:
        if ratio < 0.5:
            return RiskLevel.LOW
        if ratio < 1.0:
            return RiskLevel.MEDIUM
        if ratio < 1.5:
            return RiskLevel.HIGH
        return RiskLevel.CRITICAL

    if ratio >= 1.0:
        return RiskLevel.LOW
    if ratio >= 0.75:
        return RiskLevel.MEDIUM
    if ratio >= 0.5:
        return RiskLevel.HIGH
    return RiskLevel.CRITICAL
