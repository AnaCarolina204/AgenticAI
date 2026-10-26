"""Agente de re-identificación (dimensión «Privacidad diferencial y anonimización»): ¿se puede identificar a una persona en
este dataset? Dos comprobaciones deterministas (pandas), sin LLM:

1. **Identificadores directos**: columnas que por su nombre o contenido identifican a una persona (nombre, correo, teléfono,
   documento…). Su presencia ya es un riesgo, se declaren o no cuasi-identificadores.
2. **k-anonimato** sobre los cuasi-identificadores que declara la persona auditora: tamaño de la clase de equivalencia más
   pequeña (k), proporción de registros únicos o en clases pequeñas y riesgo medio y máximo de «fiscal» (prosecutor).

Lo que NO hace, y el hallazgo lo dice: no verifica privacidad diferencial (es una propiedad de cómo se PUBLICAN resultados, no
de un dataset), no conoce el conocimiento previo del atacante, y mide la unicidad en ESTA muestra, no en la población.
El informe nunca muestra valores de personas: solo nombres de columnas y conteos.
"""
from __future__ import annotations

import re
from typing import Any

import pandas as pd

from ....esquemas.contexto import DIM_PRIVACY
from ....esquemas.hallazgos import Finding, FindingStatus

AGENT = "REIDENTIFICATION_AGENT"
K_THRESHOLD = 5  # convención de uso común; no es una norma
DIRECT_ID_NAME_PARTS = {
    "name", "nombre", "nombres", "apellido", "email", "mail", "correo", "phone", "telefono", "teléfono", "celular", "movil",
    "document", "documento", "cedula", "cédula", "dni", "passport", "pasaporte", "ssn", "address", "direccion", "dirección",
}
# Nombres de columna que, por sí solos (no como parte de otra palabra: «last_login» no lo es), designan nombre o apellido de una persona.
DIRECT_ID_EXACT_NAMES = {"first", "last", "firstname", "lastname", "fullname", "surname", "given", "middle"}
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
def _limits(k_threshold: int) -> list[str]:
    declared = " (declarado por quien audita)" if k_threshold != K_THRESHOLD else ""
    return [
        "Los cuasi-identificadores los declara la persona auditora: si falta alguno que un atacante pueda conocer, el riesgo real es mayor.",
        "Mide la unicidad en ESTE dataset (muestra), no en la población: un registro único en la muestra no siempre lo es fuera de ella, y al revés.",
        "No conoce el conocimiento previo del atacante ni otros datasets con los que se podría cruzar.",
        f"k ≥ {k_threshold}{declared} es una convención de uso común, no una norma; el umbral lo fija quien custodia los datos (NIST SP 800-188).",
        "No verifica privacidad diferencial: es una propiedad de cómo se publican los resultados, no de un dataset.",
        ]


def _thresholds(k_threshold: int = K_THRESHOLD) -> dict[str, Any]:
    declared = k_threshold != K_THRESHOLD
    return {"k_min": k_threshold, "nota": "declarado por quien audita (el predeterminado es 5)" if declared else "convención"}


def valid_k_threshold(raw: Any) -> int:
    """k declarado: entero ≥ 2 (k = 1 no exige nada). Vacío = el predeterminado. Un valor inválido es un error explícito, nunca se ignora en silencio."""
    if raw in (None, ""):
        return K_THRESHOLD
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValueError(f"k_threshold debe ser un entero ≥ 2, no {raw!r}") from None
    if isinstance(raw, float) and raw != value or value < 2:
        raise ValueError(f"k_threshold debe ser un entero ≥ 2, no {raw!r}")
    return value


def _pct(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + " %"


def inconclusive(reason: str, k_threshold: int = K_THRESHOLD, **measurements: Any) -> Finding:
    return Finding(
        agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.INCONCLUSIVE, reason=reason,
        summary=f"No se pudo evaluar el riesgo de re-identificación: {reason}", measurements=measurements,
        thresholds=_thresholds(k_threshold), limits=_limits(k_threshold),
    )


def direct_identifier_columns(df: pd.DataFrame) -> list[dict[str, str]]:
    """Columnas que parecen identificar directamente a una persona: por nombre (palabras completas) o por contenido (correos)."""
    found = []
    for column in df.columns:
        parts = set(re.split(r"[^a-záéíóúñü]+", str(column).lower())) - {""}
        if parts & DIRECT_ID_NAME_PARTS or str(column).strip().lower() in DIRECT_ID_EXACT_NAMES:
            found.append({"column": str(column), "reason": "el nombre de la columna sugiere un identificador personal"})
            continue
        series = df[column].dropna()
        if not pd.api.types.is_numeric_dtype(series) and len(series):
            sample = series.astype(str).head(500)
            if sample.map(lambda v: bool(_EMAIL.match(v))).mean() >= 0.5:
                found.append({"column": str(column), "reason": "la mayoría de los valores tienen forma de correo electrónico"})
    return found


def check_reidentification(df: pd.DataFrame, quasi_identifiers: list[str], sensitive_attribute: str = "", k_threshold: int = K_THRESHOLD) -> Finding:
    direct = direct_identifier_columns(df)
    direct_names = [d["column"] for d in direct]
    base: dict[str, Any] = {"rows": int(len(df)), "direct_identifier_columns": direct}
    qis = [c for c in dict.fromkeys(quasi_identifiers) if c]

    absent = [c for c in qis if c not in df.columns]
    if absent:
        return inconclusive(f"los cuasi-identificadores declarados no existen en el dataset: {absent}.", k_threshold, **base)
    if not qis:
        if direct:
            return Finding(
                agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.SUPPORTED, measurements=base, thresholds=_thresholds(k_threshold),
                limits=_limits(k_threshold) + ["No se declararon cuasi-identificadores: solo se evaluaron los identificadores directos."],
                summary=f"El dataset contiene columnas que identifican directamente a personas: {', '.join(direct_names)}. "
                        "Antes de usarlo conviene eliminarlas o seudonimizarlas. No se declararon cuasi-identificadores, así que no se midió el k-anonimato.",
            )
        return inconclusive(
            "no se declararon cuasi-identificadores (`quasi_identifiers`) y no se encontraron identificadores directos por nombre o contenido. "
            "No se eligen columnas por cuenta propia.", k_threshold, **base,
        )
    if df.empty:
        return inconclusive("el dataset no tiene filas.", k_threshold, **base)

    sizes = df.groupby(qis, dropna=False).size()
    n = int(len(df))
    k = int(sizes.min())
    unique_records = int((sizes == 1).sum())
    in_small = int(sizes[sizes < k_threshold].sum())
    measurements = {
        **base, "quasi_identifiers": qis, "equivalence_classes": int(len(sizes)), "k_min": k,
        "unique_records": unique_records, "share_unique": round(unique_records / n, 4),
        "records_in_classes_smaller_than_k": in_small, "share_in_small_classes": round(in_small / n, 4),
        "average_prosecutor_risk": round(len(sizes) / n, 4), "max_prosecutor_risk": round(1 / k, 4),
    }
    homogeneity = ""
    if sensitive_attribute and sensitive_attribute in df.columns and sensitive_attribute not in qis:
        distinct = df.groupby(qis, dropna=False)[sensitive_attribute].nunique(dropna=False)
        uniform = int(sizes[distinct[distinct == 1].index].sum()) if len(distinct) else 0
        measurements["l_min_distinct_sensitive_values"] = int(distinct.min())
        measurements["share_in_classes_with_one_sensitive_value"] = round(uniform / n, 4)
        if uniform:
            homogeneity = (f" Además, {_pct(uniform / n)} de los registros están en grupos donde todos comparten el mismo valor de "
                           f"«{sensitive_attribute}» (ataque de homogeneidad: se revela sin identificar a la persona).")

    basis = " (umbral declarado por quien audita)" if k_threshold != K_THRESHOLD else " (convención)"
    risky = k < k_threshold or bool(direct)
    parts = []
    if direct:
        parts.append(f"contiene columnas que identifican directamente a personas ({', '.join(direct_names)})")
    parts.append(
        f"con los cuasi-identificadores {', '.join(qis)} el grupo más pequeño tiene k = {k} personas; "
        f"{_pct(unique_records / n)} de los registros son únicos y {_pct(in_small / n)} están en grupos de menos de {k_threshold}"
    )
    if risky:
        status = FindingStatus.SUPPORTED
        summary = "Hay riesgo de re-identificación: " + "; ".join(parts) + f". No cumple {k_threshold}-anonimato{basis}." + homogeneity
    else:
        status = FindingStatus.NOT_SUPPORTED
        summary = ("No se observa riesgo de re-identificación con lo declarado: " + "; ".join(parts) + f". Cumple {k_threshold}-anonimato{basis}, "
                   "lo que no garantiza que no pueda cruzarse con otras fuentes." + homogeneity)
    return Finding(agent=AGENT, dimension=DIM_PRIVACY, status=status, summary=summary, measurements=measurements,
                   thresholds=_thresholds(k_threshold), limits=_limits(k_threshold))
