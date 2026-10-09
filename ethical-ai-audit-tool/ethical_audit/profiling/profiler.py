"""Perfilador determinista: propone un `AuditSpec` para CUALQUIER dataset tabular.

Qué hace: detecta tipos de columna, candidatas a variable objetivo / atributo protegido / PII /
cuasi-identificadores / etiqueta real y predicción, calcula las tasas de resultado por grupo y
estima proxies del atributo protegido con información mutua. Cada propuesta lleva su razón.

Qué NO hace: no decide lo semántico. El dominio, Y* (la intención real), qué significa Y y cuál
valor es "favorable" cuando es ambiguo los declara una persona (quedan en `null` +
`_needs_human`). Todo es heurística explicable (nombres de columna es/en + estadística),
reproducible (sin azar sin semilla) y SIEMPRE se revisa antes de auditar.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Optional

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
ADVERSE_KEYWORDS = {  # si Y es un evento adverso, el valor favorable es la ausencia (0)
    "default", "impago", "mora", "churn", "fraud", "fraude", "reincidencia", "recidivism", "reoffend",
    "arrest", "arresto", "rejected", "denied", "rechazado",
}
POSITIVE_VALUES = {"1", "true", "yes", "y", "si", "sí", "approved", "aprobado", "hired", "contratado", "accepted", "admitted", "pass"}
NEGATIVE_VALUES = {"0", "false", "no", "n", "rejected", "rechazado", "denied", "fail"}
PII_KEYWORDS = {
    "name", "nombre", "apellido", "surname", "email", "correo", "mail", "phone", "telefono", "celular",
    "document", "documento", "dni", "cedula", "ssn", "passport", "pasaporte", "address", "direccion",
}
QUASI_KEYWORDS = {"age", "edad", "zip", "postal", "cp", "birth", "nacimiento", "city", "ciudad", "region", "gender", "sex", "genero", "sexo"}
TRUE_KEYWORDS = {"actual", "real", "true", "truth", "ground", "verdad", "etiqueta"}
PRED_KEYWORDS = {"pred", "predicted", "prediction", "prediccion", "yhat", "model_output", "score"}
ID_KEYWORDS = {"id", "uuid", "index", "idx", "folio"}

PROXY_NMI_THRESHOLD = 0.10  # heurística: MI normalizada con el atributo protegido
MAX_GROUPS = 12
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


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


def _propose_favorable(series: pd.Series, name: str) -> tuple[Any, str]:
    values = list(series.dropna().unique())
    adverse = _has(name, ADVERSE_KEYWORDS)
    as_text = {str(v).strip().lower(): v for v in values}
    positive = next((v for k, v in as_text.items() if k in POSITIVE_VALUES), None)
    negative = next((v for k, v in as_text.items() if k in NEGATIVE_VALUES), None)
    if adverse and negative is not None:
        return negative, f"'{name}' parece un evento adverso: el resultado favorable es su ausencia ({negative!r})."
    if positive is not None:
        return positive, f"valor afirmativo ({positive!r}) de una columna binaria."
    return None, f"no se pudo deducir el valor favorable entre {values}: decláralo."


def _group_preview(df: pd.DataFrame, sensitive: str, target: str, favorable: Any) -> dict[str, Any]:
    favorable_mask = df[target] == favorable
    rates = favorable_mask.groupby(df[sensitive]).mean()
    sizes = df[sensitive].value_counts()
    reference, lowest = rates.idxmax(), rates.idxmin()
    ratio = float(rates.min() / rates.max()) if rates.max() > 0 else 0.0
    return {
        "favorable_rate_by_group": {str(g): round(float(r), 4) for g, r in rates.items()},
        "group_sizes": {str(g): int(n) for g, n in sizes.items()},
        "reference_group_highest_rate": str(reference),
        "lowest_rate_group": str(lowest),
        "worst_pair_disparate_impact": round(ratio, 4),
    }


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


def propose_spec(df: pd.DataFrame) -> dict[str, Any]:
    """Devuelve un borrador de `AuditSpec` (JSON-serializable) con las razones de cada propuesta."""
    proposals: dict[str, Any] = {}
    warnings: list[str] = []
    needs_human = ["application_domain", "intended_objective", "target_description"]

    ids = {c for c in df.columns if is_id_column(df[c], c)}

    # --- variable objetivo (Y) ---
    binaries = [c for c in df.columns if c not in ids and df[c].nunique(dropna=True) == 2]
    ranked = sorted(binaries, key=lambda c: (not _has(c, TARGET_KEYWORDS), list(df.columns).index(c)))
    target = ranked[0] if ranked else None
    if target:
        proposals["target_column"] = {"value": target, "reason": "columna binaria" + (" con nombre de resultado/decisión." if _has(target, TARGET_KEYWORDS) else " (sin pista en el nombre)."), "alternatives": ranked[1:5]}
    else:
        warnings.append("No hay columna binaria que sirva como variable objetivo: decláralo.")
        needs_human.append("target_column")

    favorable = None
    if target:
        favorable, why = _propose_favorable(df[target], target)
        proposals["favorable_outcome"] = {"value": favorable, "reason": why}
        if favorable is None:
            needs_human.append("favorable_outcome")

    # --- verdad y predicción ---
    true_col = next((c for c in df.columns if c != target and c not in ids and _has(c, TRUE_KEYWORDS) and df[c].nunique() == 2), None)
    pred_col = next((c for c in df.columns if c not in (target, true_col) and c not in ids and _has(c, PRED_KEYWORDS) and df[c].nunique() <= 2), None)
    if true_col and not pred_col and target:
        pred_col = target
        proposals["predicted_outcome_column"] = {"value": target, "reason": "hay etiqueta real; la decisión registrada es Y."}
    elif pred_col:
        proposals["predicted_outcome_column"] = {"value": pred_col, "reason": "el nombre sugiere una predicción del modelo."}
    if true_col:
        proposals["true_outcome_column"] = {"value": true_col, "reason": "el nombre sugiere la etiqueta real (verdad)."}

    # --- atributo protegido ---
    exclude = {c for c in (target, true_col, pred_col) if c} | ids
    candidates = [c for c in df.columns if c not in exclude and _has(c, PROTECTED_KEYWORDS)]
    usable = [c for c in candidates if _is_categorical(df[c]) and df[c].nunique(dropna=True) >= 2]
    sensitive = usable[0] if usable else None
    for c in candidates:
        if c not in usable:
            warnings.append(f"'{c}' parece un atributo protegido pero es numérico continuo: crea una columna discretizada (p. ej. grupos de edad) para auditarlo.")
    if sensitive:
        proposals["sensitive_attribute"] = {"value": sensitive, "reason": "el nombre coincide con un atributo protegido.", "alternatives": usable[1:5]}
    else:
        warnings.append("No se detectó un atributo protegido categórico: decláralo.")
        needs_human.append("sensitive_attribute")

    group_preview = None
    if sensitive and target and favorable is not None:
        group_preview = _group_preview(df, sensitive, target, favorable)

    # --- PII y cuasi-identificadores ---
    pii = []
    for c in df.columns:
        if c == target or c == sensitive:
            continue
        sample = df[c].dropna().astype(str).head(200)
        is_email_like = len(sample) > 0 and sample.map(lambda v: bool(EMAIL_RE.match(v))).mean() >= 0.5
        if _has(c, PII_KEYWORDS) or is_email_like:
            pii.append(c)
    pii = [c for c in pii if not pd.api.types.is_float_dtype(df[c])]
    quasi = [c for c in df.columns if c not in pii and c != target and _has(c, QUASI_KEYWORDS)]
    if sensitive and sensitive not in quasi:
        quasi.append(sensitive)
    proposals["pii_text_columns"] = {"value": pii, "reason": "nombres de columna típicos de PII o valores con forma de correo."}
    proposals["quasi_identifiers"] = {"value": quasi, "reason": "columnas demográficas/geográficas que combinadas pueden reidentificar."}

    # --- proxies del atributo protegido ---
    proxy_scores: dict[str, float] = {}
    if sensitive:
        proxy_scores = _proxy_scores(df, sensitive, exclude | set(pii))
        flagged = [c for c, s in proxy_scores.items() if s >= PROXY_NMI_THRESHOLD]
        proposals["proxy_feature_columns"] = {
            "value": flagged or list(proxy_scores)[:5],
            "reason": f"información mutua normalizada con '{sensitive}' >= {PROXY_NMI_THRESHOLD} (heurística)"
            if flagged else f"ninguna supera {PROXY_NMI_THRESHOLD}; se listan las 5 más asociadas.",
        }

    spec: dict[str, Any] = {
        "application_domain": None, "intended_objective": None, "target_description": None,
        "target_column": target, "sensitive_attribute": sensitive, "favorable_outcome": favorable,
        "privileged_group": None, "unprivileged_group": None,
        "true_outcome_column": true_col, "predicted_outcome_column": pred_col,
        # Solo si superan el umbral; si no, queda null y la auditoría usa todas las features.
        "proxy_feature_columns": [c for c, sc in proxy_scores.items() if sc >= PROXY_NMI_THRESHOLD] or None,
        "pii_text_columns": pii, "quasi_identifiers": quasi,
        "organizational_values": [],
    }
    spec["_needs_human"] = needs_human
    spec["_proposals"] = proposals
    spec["_group_preview"] = group_preview
    spec["_proxy_scores"] = proxy_scores
    spec["_warnings"] = warnings
    spec["_rows"] = int(len(df))
    return _py(spec)
