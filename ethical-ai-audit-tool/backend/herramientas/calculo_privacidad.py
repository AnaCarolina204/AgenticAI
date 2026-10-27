"""Cálculo determinista de privacidad, separado de los agentes: sin LLM y sin veredictos.

Aquí solo se mide (clases de equivalencia, unicidad, homogeneidad, identificadores directos, columnas redundantes). Decidir si algo es un riesgo
—el umbral k, los textos, el estado del hallazgo— lo hacen los verificadores de `capa2_verificadores/privacidad/`.

Definiciones: k-anonimato y clases de equivalencia, NIST SP 800-188 (2023); k = tamaño de la clase más pequeña (El Emam y Dankar, 2008).
Las listas de nombres de columna, las excepciones (tipo, conteo, verificado…) y las formas de contenido (correo, teléfono móvil colombiano, documento con puntos, IP) que delatan un identificador directo son criterio del autor (sin fuente; ver `nucleo/procedencia.py`). No reconoce nombres de personas por su contenido ni números sin formato.
"""
from __future__ import annotations

import re
from typing import Any

import pandas as pd

# Palabras que, en el nombre de una columna, señalan un identificador personal por sí solas.
DIRECT_ID_NAME_PARTS = {
    "apellido", "apellidos", "email", "mail", "correo", "phone", "telefono", "teléfono", "celular", "movil",
    "cedula", "cédula", "dni", "passport", "pasaporte", "ssn", "address", "direccion", "dirección",
}
# «name»/«nombre» y «document»/«documento» solo cuentan en ciertas combinaciones: «country_name», «nombre_curso» o «tipo_documento» no identifican a nadie.
_NAME_WORDS = {"name", "nombre", "nombres"}
_PERSON_WORDS = {"full", "first", "last", "user", "student", "customer", "client", "employee", "patient", "person", "completo", "estudiante", "usuario", "cliente", "paciente", "persona", "de", "del"}
_DOCUMENT_WORDS = {"document", "documento"}
_DOCUMENT_ID_WORDS = {"numero", "número", "num", "number", "nro", "id", "identidad", "identificacion", "identificación"}
# Palabras que indican que la columna describe el dato (su tipo, si está verificado, cuántas veces…) y no es el dato.
_METADATA_WORDS = {"type", "tipo", "kind", "clase", "verified", "verificado", "valid", "validado", "count", "conteo", "calls", "llamadas", "flag", "status", "estado", "is", "has", "es", "tiene", "total"}
# Nombres de columna que, por sí solos (no como parte de otra palabra: «last_login» no lo es), designan nombre o apellido de una persona.
DIRECT_ID_EXACT_NAMES = {"first", "last", "firstname", "lastname", "fullname", "surname", "given", "middle"}
BIRTH_NAME_PARTS = {"dob", "birth", "birthdate", "birthday", "born", "nacimiento"}  # la fecha de nacimiento es un cuasi-identificador clásico
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE = re.compile(r"^(\+?57[\s-]?)?3\d{9}$")  # móvil colombiano: 10 dígitos que empiezan por 3 (criterio del autor; otros países no se reconocen)
_CEDULA = re.compile(r"^\d{1,3}(\.\d{3}){2,3}$")  # número de documento con puntos de miles, como se escribe en Colombia
_IPV4 = re.compile(r"^(\d{1,3}\.){3}\d{1,3}$")
_CONTENT_PATTERNS = (
    (_EMAIL, "la mayoría de los valores tienen forma de correo electrónico"),
    (_PHONE, "la mayoría de los valores tienen forma de teléfono móvil"),
    (_CEDULA, "la mayoría de los valores tienen forma de número de documento con puntos de miles"),
    (_IPV4, "la mayoría de los valores tienen forma de dirección IP"),
)


def _name_parts(column: Any) -> set[str]:
    return set(re.split(r"[^a-záéíóúñü]+", str(column).lower())) - {""}


def _name_suggests_identifier(column: Any) -> bool:
    parts = _name_parts(column)
    if str(column).strip().lower() in DIRECT_ID_EXACT_NAMES:
        return True
    if parts & _METADATA_WORDS:
        return False
    if parts & DIRECT_ID_NAME_PARTS:
        return True
    if parts & _NAME_WORDS:
        return parts <= _NAME_WORDS | _PERSON_WORDS
    if parts & _DOCUMENT_WORDS:
        return bool(parts & _DOCUMENT_ID_WORDS) or parts <= _DOCUMENT_WORDS
    return False


def _content_reason(series: pd.Series) -> str | None:
    """Razón si la mayoría de los valores (primeros 500) tienen forma de correo, teléfono, documento con puntos o IP. Solo texto, y enteros para teléfonos."""
    series = series.dropna()
    if not len(series):
        return None
    sample = series.head(500)
    if pd.api.types.is_numeric_dtype(sample):
        if pd.api.types.is_integer_dtype(sample) and sample.astype(str).map(lambda v: bool(_PHONE.match(v))).mean() >= 0.5:
            return "la mayoría de los valores tienen forma de teléfono móvil"
        return None
    text = sample.astype(str)
    for pattern, reason in _CONTENT_PATTERNS:
        if text.map(lambda v: bool(pattern.match(v.strip()))).mean() >= 0.5:
            return reason
    return None


def direct_identifier_columns(df: pd.DataFrame) -> list[dict[str, str]]:
    """Columnas que parecen identificar directamente a una persona: por nombre (palabras completas, descartando las que describen el dato) o por contenido."""
    found = []
    for column in df.columns:
        if _name_suggests_identifier(column):
            found.append({"column": str(column), "reason": "el nombre de la columna sugiere un identificador personal"})
            continue
        reason = _content_reason(df[column])
        if reason:
            found.append({"column": str(column), "reason": reason})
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
