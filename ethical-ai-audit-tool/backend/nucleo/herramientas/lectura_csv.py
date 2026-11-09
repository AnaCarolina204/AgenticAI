"""Lectura de CSV tolerante a lo que exporta Excel en español, en un solo lugar para que todos los agentes vean los mismos datos.

Dos cosas que `pd.read_csv` no hace por sí solo: probar otra codificación si el archivo no es UTF-8 (Excel guarda en Windows-1252 o Latin-1) y
detectar el separador (con la configuración regional en español Excel usa «;» y el archivo entero se lee como una sola columna). Es criterio del autor,
sin fuente: se prueba UTF-8 (con o sin marca BOM), luego Windows-1252 y por último Latin-1; el separador es el más frecuente en la primera línea entre «,», «;», tabulador y «|».
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

_SEPARADORES = (",", ";", "\t", "|")
_CODIFICACIONES = ("utf-8-sig", "cp1252", "latin-1")


def _separador(path: Path) -> str:
    with open(path, "rb") as f:
        primera = f.readline(65536).decode("utf-8", errors="replace")
    cuentas = {s: primera.count(s) for s in _SEPARADORES}
    mejor = max(cuentas, key=cuentas.get)
    return mejor if cuentas[mejor] else ","


def _es_binario(path: Path) -> bool:
    with open(path, "rb") as f:
        return b"\x00" in f.read(8192)


def leer_csv(path: Any, **kwargs: Any) -> pd.DataFrame:
    """`pd.read_csv` con codificación y separador detectados. Un archivo vacío falla con el error de pandas; uno binario (imagen, PDF…), con `ValueError`."""
    path = Path(path)
    if _es_binario(path):
        raise ValueError("el archivo no es texto (contiene bytes nulos): no parece un CSV")
    kwargs.setdefault("sep", _separador(path))
    ultimo: Exception | None = None
    for codificacion in _CODIFICACIONES:
        try:
            return pd.read_csv(path, encoding=codificacion, **kwargs)
        except UnicodeDecodeError as exc:
            ultimo = exc
    assert ultimo is not None
    raise ultimo
