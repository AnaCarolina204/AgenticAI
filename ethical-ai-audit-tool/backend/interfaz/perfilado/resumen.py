"""Análisis rápido y DESCRIPTIVO del dataset que se carga: qué trae, no si es justo.

No evalúa sesgo ni privacidad (eso lo hacen la Capa 2 y el agente de privacidad) y no decide nada semántico. Solo describe la
estructura y señala cosas que conviene saber antes de declarar el contexto. Es determinista y no muestra valores de columnas
que parecen identificar personas. Las únicas «pistas» (atributos protegidos por nombre de columna) vienen del perfilador y son
heurísticas que la persona confirma.
"""
from __future__ import annotations

import math
from typing import Any

import pandas as pd

from ...capa2_verificadores.sesgos.disparidad_tasas.verificador import MIN_GROUP_SIZE
from ...capa2_verificadores.privacidad.reidentificacion.verificador import direct_identifier_columns
from .perfilador import ID_KEYWORDS, MAX_GROUPS, PROTECTED_KEYWORDS, _has, is_id_column, propose_context

TOP_VALUES = 4
MAX_COLUMNS_DETAILED = 60


def _pct(x: float, digits: int = 1) -> str:
    return f"{x * 100:.{digits}f}".replace(".", ",") + " %"


def _kind(series: pd.Series, name: str) -> str:
    numeric = pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)
    # Una columna numérica casi toda única (p. ej. ingreso) no es un identificador: solo lo es si su nombre lo dice.
    if (_has(name, ID_KEYWORDS) if numeric else is_id_column(series, name)):
        return "identificador"
    if pd.api.types.is_bool_dtype(series) or series.nunique(dropna=True) == 2:
        return "binaria"
    if pd.api.types.is_numeric_dtype(series):
        return "numérica" if series.nunique(dropna=True) > MAX_GROUPS else "categórica"
    return "texto" if series.dropna().astype(str).str.len().mean() > 40 else "categórica"


def _thousands(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def quick_profile(df: pd.DataFrame) -> dict[str, Any]:
    rows, n_cols = int(len(df)), int(df.shape[1])
    direct = {d["column"] for d in direct_identifier_columns(df)}
    duplicates = int(df.duplicated().sum())
    # Cota del número de filas distintas posibles: el producto de los valores distintos de cada columna. Si hay más filas que combinaciones,
    # repetirse es inevitable (principio del palomar) y no indica un error de captura.
    combinations = math.prod(int(df[c].nunique(dropna=False)) for c in df.columns) if n_cols else 0
    duplicates_unavoidable = bool(duplicates and rows > combinations)
    columns = []
    for name in df.columns[:MAX_COLUMNS_DETAILED]:
        series = df[name]
        kind = _kind(series, str(name))
        missing = int(series.isna().sum())
        info: dict[str, Any] = {
            "name": str(name), "kind": kind, "unique": int(series.nunique(dropna=True)),
            "missing": missing, "missing_share": round(missing / rows, 4) if rows else 0.0,
            "direct_identifier": str(name) in direct,
        }
        if kind == "numérica":
            q = series.describe()
            info["numeric"] = {"min": float(q["min"]), "median": float(series.median()), "max": float(q["max"])}
        elif kind in ("binaria", "categórica") and str(name) not in direct:
            counts = series.dropna().astype(str).str.strip().value_counts()
            info["top_values"] = [{"value": v, "share": round(int(n) / max(int(counts.sum()), 1), 4)} for v, n in counts.head(TOP_VALUES).items()]
        columns.append(info)

    kinds: dict[str, int] = {}
    for c in columns:
        kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1

    hints = []
    for name in df.columns:
        series = df[name]
        if _has(str(name), PROTECTED_KEYWORDS) and series.nunique(dropna=True) <= MAX_GROUPS:
            sizes = series.dropna().astype(str).str.strip().value_counts()
            hints.append({
                "column": str(name), "groups": [{"group": g, "n": int(n)} for g, n in sizes.items()],
                "small_groups": [g for g, n in sizes.items() if n < MIN_GROUP_SIZE],
            })

    proposal = propose_context(df)
    outcomes = []
    for name in df.columns:
        series = df[name].dropna()
        if series.nunique() == 2:
            shares = series.astype(str).str.strip().value_counts(normalize=True)
            outcomes.append({"column": str(name), "values": [{"value": v, "share": round(float(s), 4)} for v, s in shares.items()]})

    observations = []
    if rows < 100:
        observations.append(f"Solo hay {rows} filas: casi cualquier medición por grupo será poco fiable.")
    if duplicates:
        if duplicates_unavoidable:
            observations.append(
                f"Hay {duplicates} filas repetidas ({_pct(duplicates / rows)}), pero con estas columnas solo existen {_thousands(combinations)} combinaciones distintas de valores para {_thousands(rows)} filas: "
                "repetirse es inevitable y no indica por sí solo un error de captura. Cada fila parece ser una persona o un caso; no se sabe si dos filas iguales son la misma."
            )
        else:
            observations.append(f"Hay {duplicates} filas duplicadas ({_pct(duplicates / rows)}): pueden ser un error de captura o casos distintos con los mismos valores.")
    heavy = [c for c in columns if c["missing_share"] >= 0.2]
    if heavy:
        observations.append("Columnas con 20 % o más de valores ausentes: " + ", ".join(f"{c['name']} ({_pct(c['missing_share'], 0)})" for c in heavy[:5]) + ".")
    constant = [c["name"] for c in columns if c["unique"] <= 1]
    if constant:
        observations.append("Columnas con un solo valor (no aportan): " + ", ".join(constant[:5]) + ".")
    if direct:
        observations.append("Hay columnas que parecen identificar personas directamente (" + ", ".join(sorted(direct)[:5]) + "): conviene revisarlas antes de entrenar o compartir los datos.")
    for hint in hints:
        if hint["small_groups"]:
            observations.append(f"En «{hint['column']}» hay grupos con menos de {MIN_GROUP_SIZE} casos ({', '.join(map(str, hint['small_groups'][:4]))}); no se podrán comparar de forma fiable.")
    for outcome in outcomes:
        lowest = min(v["share"] for v in outcome["values"])
        if lowest < 0.10:
            observations.append(f"La columna binaria «{outcome['column']}» está desbalanceada: su valor menos frecuente es {_pct(lowest)} de las filas.")
            break
    if not observations:
        observations.append("No se observa nada llamativo en la estructura (esto no dice nada sobre sesgo ni privacidad).")

    return {
        "rows": rows, "n_columns": n_cols, "duplicate_rows": duplicates, "duplicate_rows_unavoidable": duplicates_unavoidable, "column_kinds": kinds,
        "columns": columns, "columns_truncated": n_cols > MAX_COLUMNS_DETAILED,
        "candidate_outcomes": outcomes[:8], "protected_by_name": hints,
        "suggestions_not_decisions": {
            "target_column": proposal.get("_proposals", {}).get("target_column", {}).get("value"),
            "sensitive_attribute": proposal.get("_proposals", {}).get("sensitive_attribute", {}).get("value"),
        },
        "observations": observations,
        "note": "Descripción de la estructura del archivo. No evalúa sesgo ni privacidad.",
    }
