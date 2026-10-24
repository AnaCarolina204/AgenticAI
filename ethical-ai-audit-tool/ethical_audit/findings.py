"""Contrato común de los agentes que VERIFICAN con los datos (Capa 2): qué entregan y con qué estados.

Un hallazgo es una MEDICIÓN con un estado, no un veredicto de discriminación. El estado `INCONCLUSIVE` es una
respuesta legítima y obligatoria cuando los datos o las declaraciones no alcanzan: nunca se rellena ni se supone.
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from .context.schema import DIM_BIAS, BiasType


class FindingStatus(str, Enum):
    SUPPORTED = "SUPPORTED"  # los datos respaldan la hipótesis, con los umbrales declarados
    NOT_SUPPORTED = "NOT_SUPPORTED"  # los datos no muestran el patrón (no equivale a descartar el sesgo)
    INCONCLUSIVE = "INCONCLUSIVE"  # faltan datos, declaraciones o potencia estadística: ver `reason`


class Finding(BaseModel):
    agent: str = Field(description="Agente que produjo el hallazgo.")
    dimension: str = DIM_BIAS
    bias_type: Optional[BiasType] = Field(default=None, description="Sesgo de la Capa 1 que verifica, si aplica.")
    status: FindingStatus
    summary: str = Field(description="Lectura en palabras simples, generada de forma determinista.")
    measurements: dict[str, Any] = Field(default_factory=dict, description="Cifras calculadas por código.")
    thresholds: dict[str, Any] = Field(default_factory=dict, description="Umbrales usados (son CONVENCIONES).")
    limits: list[str] = Field(default_factory=list, description="Lo que este cálculo no puede decir.")
    reason: Optional[str] = Field(default=None, description="Por qué es INCONCLUSIVE.")
    context_suspected: Optional[bool] = Field(
        default=None, description="¿La Capa 1 sospechaba este sesgo? None si no hubo ficha de contexto."
    )
