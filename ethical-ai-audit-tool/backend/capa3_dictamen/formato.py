"""Utilidades de formato compartidas por el datasheet y las recomendaciones del dictamen (texto seguro para Markdown, números, recortes)."""
from __future__ import annotations

import math
import re
from typing import Any, Optional

_MAX_NOTA = 400


def _celda(texto: Any) -> str:
    """Texto seguro para una celda de tabla Markdown (sin `|` ni saltos de línea)."""
    return re.sub(r"\s+", " ", str(texto)).replace("|", "\\|").strip()


def _num(valor: Optional[float], decimales: int = 3) -> str:
    return "n/d" if valor is None or (isinstance(valor, float) and math.isnan(valor)) else f"{valor:.{decimales}f}"


def _recortar(texto: str, limite: int = _MAX_NOTA) -> str:
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto if len(texto) <= limite else texto[: limite - 1].rstrip() + "…"


def _registros_unicos(proporcion: float, conteo: Optional[int] = None, decimales: int = 1) -> str:
    """«90 registros únicos (1.2%)». Con k = 1 hay al menos un registro único: una proporción que redondea a cero
    se muestra como «menos del 0.1%» para que no parezca que no hay ninguno."""
    minimo = 10 ** -(decimales + 2)
    pct = f"menos del {minimo:.{decimales}%}" if 0 < proporcion < minimo else f"{proporcion:.{decimales}%}"
    return f"{conteo} registros únicos ({pct})" if conteo is not None else f"{pct} de registros únicos"
