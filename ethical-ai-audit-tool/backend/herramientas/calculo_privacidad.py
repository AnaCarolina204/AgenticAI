"""Cálculo determinista de privacidad, separado de los agentes: sin LLM y sin veredictos.

Aquí solo se mide (clases de equivalencia, unicidad, homogeneidad, identificadores directos, columnas redundantes). Decidir si algo es un riesgo
—el umbral k, los textos, el estado del hallazgo— lo hacen los verificadores de `capa2_verificadores/privacidad/`.

Definiciones: k-anonimato y clases de equivalencia, NIST SP 800-188 (2023); k = tamaño de la clase más pequeña (El Emam y Dankar, 2008).
Las listas de nombres de columna que delatan un identificador directo o una fecha de nacimiento son criterio del autor (sin fuente; ver `nucleo/procedencia.py`).
"""
from __future__ import annotations

import re
from typing import Any

import pandas as pd

DIRECT_ID_NAME_PARTS = {
    "name", "nombre", "nombres", "apellido", "email", "mail", "correo", "phone", "telefono", "teléfono", "celular", "movil",
    "document", "documento", "cedula", "cédula", "dni", "passport", "pasaporte", "ssn", "address", "direccion", "dirección",
}
# Nombres de columna que, por sí solos (no como parte de otra palabra: «last_login» no lo es), designan nombre o apellido de una persona.
DIRECT_ID_EXACT_NAMES = {"first", "last", "firstname", "lastname", "fullname", "surname", "given", "middle"}
BIRTH_NAME_PARTS = {"dob", "birth", "birthdate", "birthday", "born", "nacimiento"}  # la fecha de nacimiento es un cuasi-identificador clásico
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _name_parts(column: Any) -> set[str]:
    return set(re.split(r"[^a-záéíóúñü]+", str(column).lower())) - {""}


def direct_identifier_columns(df: pd.DataFrame) -> list[dict[str, str]]:
    """Columnas que parecen identificar directamente a una persona: por nombre (palabras completas) o por contenido (correos)."""
    found = []
    for column in df.columns:
        if _name_parts(column) & DIRECT_ID_NAME_PARTS or str(column).strip().lower() in DIRECT_ID_EXACT_NAMES:
            found.append({"column": str(column), "reason": "el nombre de la columna sugiere un identificador personal"})
            continue
        series = df[column].dropna()
        if not pd.api.types.is_numeric_dtype(series) and len(series):
            sample = series.astype(str).head(500)
            if sample.map(lambda v: bool(_EMAIL.match(v))).mean() >= 0.5:
                found.append({"column": str(column), "reason": "la mayoría de los valores tienen forma de correo electrónico"})
    return found


def looks_like_birth_date(column: str) -> bool:
    return bool(_name_parts(column) & BIRTH_NAME_PARTS)


def equivalence_class_profile(df: pd.DataFrame, quasi_identifiers: list[str], k_threshold: int) -> dict[str, Any]:
    """Tamaños de las clases de equivalencia por los cuasi-identificadores: k, registros únicos, registros en clases menores que `k_threshold` y riesgo del fiscal."""
    sizes = df.groupby(quasi_identifiers, dropna=False).size()
    n = int(len(df))
    k = int(sizes.min())
    unique_records = int((sizes == 1).sum())
    in_small = int(sizes[sizes < k_threshold].sum())
    return {
        "n": n, "k": k, "sizes": sizes, "equivalence_classes": int(len(sizes)), "unique_records": unique_records, "share_unique": round(unique_records / n, 4),
        "records_in_classes_smaller_than_k": in_small, "share_in_small_classes": round(in_small / n, 4),
        "average_prosecutor_risk": round(len(sizes) / n, 4), "max_prosecutor_risk": round(1 / k, 4),
    }


def homogeneity_profile(df: pd.DataFrame, quasi_identifiers: list[str], sensitive_attribute: str, sizes: pd.Series) -> dict[str, Any]:
    """Ataque de homogeneidad: registros en clases donde todos comparten el mismo valor del atributo sensible, y el mínimo de valores distintos (l)."""
    distinct = df.groupby(quasi_identifiers, dropna=False)[sensitive_attribute].nunique(dropna=False)
    uniform = int(sizes[distinct[distinct == 1].index].sum()) if len(distinct) else 0
    return {"uniform_records": uniform, "l_min_distinct_sensitive_values": int(distinct.min()), "share_in_classes_with_one_sensitive_value": round(uniform / len(df), 4)}


def column_redundancy(df: pd.DataFrame, columns: list[str]) -> tuple[list[str], dict[str, str]]:
    """(columnas con un solo valor, columnas que repiten exactamente a otra anterior -> a cuál)."""
    constant = [c for c in columns if df[c].nunique(dropna=False) <= 1]
    seen: dict[Any, str] = {}
    duplicated_of: dict[str, str] = {}
    for column in columns:
        key = tuple(df[column].astype(str).tolist())
        if key in seen:
            duplicated_of[column] = seen[key]
        else:
            seen[key] = column
    return constant, duplicated_of
