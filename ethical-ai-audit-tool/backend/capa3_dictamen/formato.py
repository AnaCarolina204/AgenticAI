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
