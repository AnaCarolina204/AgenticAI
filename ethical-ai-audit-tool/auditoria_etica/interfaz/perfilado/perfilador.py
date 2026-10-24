"""Perfilador determinista: propone las variables de entrada del agente de contexto para CUALQUIER dataset.

Qué hace: detecta tipos de columna y propone candidatas a variable objetivo (Y), atributo protegido,
cuasi-identificadores y proxies del atributo protegido (información mutua). Cada propuesta lleva su razón.

Qué NO hace: no decide lo semántico. El dominio, Y* (la intención real) y qué significa Y los declara una
persona (quedan en `null` + `_needs_human`). Todo es heurística explicable (nombres de columna es/en +
estadística), reproducible y SIEMPRE se revisa antes de usarla.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

import numpy as np
import pandas as pd

PROTECTED_KEYWORDS = {
    "gender", "sex", "genero", "sexo", "race", "raza", "ethnic", "etnia", "age", "edad", "religion",
    "nationality", "nacionalidad", "disability", "disabled", "discapacidad", "marital", "civil",
    "orientation", "pregnant", "embarazo", "origin", "origen",
}
TARGET_KEYWORDS = {
    "approved", "aprobado", "aprobacion", "default", "impago", "mora", "hired", "contratado", "churn",
    "label", "target", "outcome", "decision", "admitted", "admitido", "accepted", "rejected", "fraud",
    "fraude", "reincidencia", "recidivism", "reoffend", "arrest", "arresto", "promoted", "result", "resultado",
}
QUASI_KEYWORDS = {"age", "edad", "zip", "postal", "cp", "birth", "nacimiento", "city", "ciudad", "region", "gender", "sex", "genero", "sexo"}
ID_KEYWORDS = {"id", "uuid", "index", "idx", "folio"}

PROXY_NMI_THRESHOLD = 0.10  # heurística: MI normalizada con el atributo protegido
MAX_GROUPS = 12


def _norm(name: str) -> str:
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _has(name: str, keywords: set[str]) -> bool:
    """Coincidencia por token (no por subcadena): 'age' no debe disparar con 'language' ni 'percentage'."""
    for token in _norm(name).split():
        for kw in keywords:
            if token == kw or (len(kw) >= 5 and token.startswith(kw)):
                return True
    return False


def is_id_column(series: pd.Series, name: str) -> bool:
    """Identificador de fila (nombre tipo id o casi todo único): no es una variable que auditar."""
    unique_ratio = series.nunique(dropna=True) / max(len(series), 1)
    return _has(name, ID_KEYWORDS) or (unique_ratio > 0.95 and not pd.api.types.is_float_dtype(series))


def _is_categorical(series: pd.Series) -> bool:
    return (not pd.api.types.is_numeric_dtype(series)) or series.nunique(dropna=True) <= MAX_GROUPS


def _proxy_scores(df: pd.DataFrame, sensitive: str, excluded: set[str]) -> dict[str, float]:
    from sklearn.feature_selection import mutual_info_classif

    sample = df if len(df) <= 5000 else df.sample(5000, random_state=0)
    y = sample[sensitive].astype("category").cat.codes.to_numpy()
    probs = np.bincount(y[y >= 0]) / max((y >= 0).sum(), 1)
    entropy = float(-(probs[probs > 0] * np.log(probs[probs > 0])).sum())
    if entropy == 0:
        return {}
    features = [c for c in sample.columns if c not in excluded and c != sensitive and not is_id_column(sample[c], c)]
    columns, discrete = [], []
    for c in features:
        s = sample[c]
        if pd.api.types.is_numeric_dtype(s) and s.nunique() > MAX_GROUPS:
            columns.append(s.fillna(s.median()).to_numpy(dtype=float))
            discrete.append(False)
        else:
            columns.append(s.astype("category").cat.codes.to_numpy(dtype=float))
            discrete.append(True)
    if not columns:
        return {}
    mi = mutual_info_classif(np.column_stack(columns), y, discrete_features=np.array(discrete), random_state=0)
    return {c: round(float(m) / entropy, 4) for c, m in sorted(zip(features, mi), key=lambda kv: -kv[1])}


def _py(value: Any) -> Any:
    """Valores numpy/pandas -> tipos nativos de Python (JSON-serializables)."""
    if isinstance(value, dict):
        return {str(k): _py(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_py(v) for v in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


def propose_context(df: pd.DataFrame) -> dict[str, Any]:
    """Devuelve un borrador de las variables del agente de contexto (JSON-serializable) con las razones."""
    proposals: dict[str, Any] = {}
    warnings: list[str] = []
    needs_human = ["application_domain", "intended_objective", "target_description"]
    ids = {c for c in df.columns if is_id_column(df[c], c)}

    # --- variable objetivo (Y) ---
    # Un atributo protegido binario (p. ej. género con 2 valores) no es la variable objetivo, salvo que su nombre lo sea.
    binaries = [
        c for c in df.columns
        if c not in ids and df[c].nunique(dropna=True) == 2 and (_has(c, TARGET_KEYWORDS) or not _has(c, PROTECTED_KEYWORDS))
    ]
    ranked = sorted(binaries, key=lambda c: (not _has(c, TARGET_KEYWORDS), list(df.columns).index(c)))
    target = ranked[0] if ranked else None
    if target:
        proposals["target_column"] = {
            "value": target,
            "reason": "columna binaria" + (" con nombre de resultado/decisión." if _has(target, TARGET_KEYWORDS) else " (sin pista en el nombre)."),
            "alternatives": ranked[1:5],
        }
    else:
        warnings.append("No hay columna binaria que sirva como variable objetivo: decláralo.")
        needs_human.append("target_column")

    # --- atributo protegido ---
    exclude = ({target} if target else set()) | ids
    candidates = [c for c in df.columns if c not in exclude and _has(c, PROTECTED_KEYWORDS)]
    usable = [c for c in candidates if _is_categorical(df[c]) and df[c].nunique(dropna=True) >= 2]
    sensitive = usable[0] if usable else None
    for c in candidates:
        if c not in usable:
            warnings.append(f"'{c}' parece un atributo protegido pero es numérico continuo: crea una columna discretizada (p. ej. grupos de edad) para auditarlo.")
    if sensitive:
        proposals["sensitive_attribute"] = {"value": sensitive, "reason": "el nombre coincide con un atributo protegido.", "alternatives": usable[1:5]}
    else:
        warnings.append("No se detectó un atributo protegido categórico: puedes declararlo si aplica.")

    # --- cuasi-identificadores ---
    quasi = [c for c in df.columns if c != target and c not in ids and _has(c, QUASI_KEYWORDS)]
    if sensitive and sensitive not in quasi:
        quasi.append(sensitive)
    proposals["quasi_identifiers"] = {"value": quasi, "reason": "columnas demográficas/geográficas que combinadas pueden reidentificar."}

    # --- proxies del atributo protegido ---
    proxy_scores: dict[str, float] = {}
    if sensitive:
        proxy_scores = _proxy_scores(df, sensitive, exclude)
        flagged = [c for c, s in proxy_scores.items() if s >= PROXY_NMI_THRESHOLD]
        proposals["proxy_feature_columns"] = {
            "value": flagged,
            "reason": (
                f"información mutua normalizada con '{sensitive}' >= {PROXY_NMI_THRESHOLD} (heurística)"
                if flagged else f"ninguna columna supera {PROXY_NMI_THRESHOLD}."
            ),
        }

    if target:
        shown = df[target].dropna().astype(str).str.strip().value_counts()
        proposals["favorable_outcome"] = {
            "value": None, "reason": "No se adivina: invertirlo invierte el resultado. Elige uno de los valores de Y.",
            "alternatives": [f"{v} ({n} filas)" for v, n in shown.head(5).items()],
        }
    spec: dict[str, Any] = {
        "application_domain": None,
        "intended_objective": None,
        "target_column": target,
        "target_description": None,
        "sensitive_attribute": sensitive,
        "proxy_feature_columns": [c for c, s in proxy_scores.items() if s >= PROXY_NMI_THRESHOLD],
        "quasi_identifiers": quasi,
        "organizational_values": [],
        # Capa 2 (verificación con los datos): solo una persona decide qué valor de Y es el favorable y qué factores son legítimos.
        "favorable_outcome": None,
        "legitimate_factors": [],
        "_needs_human": needs_human,
        "_needs_human_layer2": ["favorable_outcome (qué valor de Y es el favorable)", "legitimate_factors (opcional: columnas que explican legítimamente una diferencia)"],
        "_proposals": proposals,
        "_proxy_scores": proxy_scores,
        "_warnings": warnings,
        "_rows": int(len(df)),
    }
    return _py(spec)
