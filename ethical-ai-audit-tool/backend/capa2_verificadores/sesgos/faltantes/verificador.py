"""Agente de faltantes: ¿de qué depende que Y exista? (verifica el sesgo de SELECCIÓN).

Mira las filas donde Y NO está registrada (vacía) y pregunta si eso se relaciona con lo observado: el atributo protegido
y las demás columnas. Cálculo determinista (pandas, SciPy, scikit-learn), sin LLM.

Límite de fondo, que el hallazgo siempre declara: si Y falta por razones que dependen del PROPIO valor de Y (MNAR), con
estos datos no se puede detectar. «No se observa dependencia» no equivale a «no hay selección». Y si el dataset ya llegó
filtrado (sin filas sin Y), la selección anterior no es visible: el resultado es INCONCLUSIVE.
"""
from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ....esquemas.contexto import BiasType
from ....esquemas.hallazgos import Finding, FindingStatus
from ....interfaz.perfilado.perfilador import is_id_column

AGENT = "MISSINGNESS_AGENT"
MIN_CASES = 50  # filas sin Y (y con Y) necesarias para que la comparación tenga sentido
MIN_GROUP_SIZE = 30
RATE_RATIO = 1.25  # convención: tasa de faltantes de un grupo ≥ 1,25 × la del otro (espejo del 0,8)
AUC_THRESHOLD = 0.60  # convención: por debajo, lo observado casi no predice qué filas faltan
ALPHA = 0.05
MAX_LEVELS = 50  # categóricas con más niveles no se usan como covariables
MAX_ROWS = 50_000  # por rapidez se evalúa una muestra reproducible
FOLDS = 5

_LIMITS = [
    "Si Y falta por razones que dependen del propio valor de Y (MNAR), con estos datos no se puede detectar: «no se observa dependencia» no equivale a «no hay selección».",
    "Solo ve la selección que dejó filas sin Y en este dataset; si el dataset ya llegó filtrado, esa selección no es visible aquí.",
    f"Los umbrales (razón de faltantes {RATE_RATIO}, AUC {AUC_THRESHOLD}) son convenciones, no pruebas.",
]


def _thresholds() -> dict[str, Any]:
    return {"rate_ratio": RATE_RATIO, "auc": AUC_THRESHOLD, "alpha": ALPHA, "min_cases": MIN_CASES, "nota": "convenciones"}


def _pct(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + " %"


def _num(x: float, digits: int = 2) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


def _p(p: float) -> str:
    return "< 0,0001" if p < 1e-4 else _num(p, 4)


def inconclusive(reason: str, **measurements: Any) -> Finding:
    return Finding(
        agent=AGENT, bias_type=BiasType.SELECTION, status=FindingStatus.INCONCLUSIVE, reason=reason,
        summary=f"No se pudo verificar de qué depende que Y exista: {reason}", measurements=measurements,
        thresholds=_thresholds(), limits=list(_LIMITS),
    )


def _missing_mask(series: pd.Series) -> pd.Series:
    blank = series.map(lambda v: isinstance(v, str) and v.strip() == "")
    return series.isna() | blank


def _group_differential(df: pd.DataFrame, missing: pd.Series, sensitive: str) -> Optional[dict[str, Any]]:
    groups = df[sensitive].map(lambda v: "(ausente)" if pd.isna(v) else str(v).strip())
    rows = []
    for name, idx in groups.groupby(groups).groups.items():
        n = len(idx)
        k = int(missing.loc[idx].sum())
        if n >= MIN_GROUP_SIZE:
            rows.append({"group": name, "n": n, "missing": k, "missing_rate": k / n})
    if len(rows) < 2:
        return None
    table = [[r["missing"], r["n"] - r["missing"]] for r in rows]
    if sum(t[0] for t in table) == 0 or sum(t[1] for t in table) == 0:
        return None
    chi2, p_chi2, dof, expected = stats.chi2_contingency(table, correction=False)
    if len(rows) == 2 and expected.min() < 5:
        p_value, name = float(stats.fisher_exact(table)[1]), "Fisher exacta"
    else:
        p_value, name = float(p_chi2), "chi-cuadrado de independencia"
    low, high = min(rows, key=lambda r: r["missing_rate"]), max(rows, key=lambda r: r["missing_rate"])
    ratio = high["missing_rate"] / low["missing_rate"] if low["missing_rate"] > 0 else None
    flagged = p_value < ALPHA and (ratio is None or ratio >= RATE_RATIO)
    return {
        "groups": rows, "group_lowest_missing": low["group"], "group_highest_missing": high["group"],
        "ratio_highest_over_lowest": round(ratio, 4) if ratio is not None else None,
        "test": {"name": name, "p_value": p_value, "dof": int(dof)}, "flagged": bool(flagged),
    }


def _covariates(df: pd.DataFrame, target: str) -> list[str]:
    keep = []
    for column in df.columns:
        series = df[column]
        if column == target or is_id_column(series, column) or series.nunique(dropna=True) < 2:
            continue
        if not pd.api.types.is_numeric_dtype(series) and series.nunique(dropna=True) > MAX_LEVELS:
            continue
        keep.append(column)
    return keep


def _cv_auc(df: pd.DataFrame, missing: pd.Series, columns: list[str]) -> Optional[dict[str, float]]:
    numeric = [c for c in columns if pd.api.types.is_numeric_dtype(df[c])]
    categorical = [c for c in columns if c not in numeric]
    parts = []
    if numeric:
        parts.append(("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), numeric))
    if categorical:
        parts.append(("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")), ("oh", OneHotEncoder(handle_unknown="ignore"))]), categorical))
    if not parts:
        return None
    model = Pipeline([("prep", ColumnTransformer(parts)), ("clf", LogisticRegression(max_iter=1000))])
    X = df[columns].copy()
    for c in categorical:
        X[c] = X[c].astype(object).where(X[c].notna(), np.nan)
    y = missing.to_numpy().astype(int)
    folds = min(FOLDS, int(y.sum()), int((1 - y).sum()))
    if folds < 2:
        return None
    cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=0)
    scores = cross_val_score(model, X, y, cv=cv, scoring="roc_auc")
    return {"mean": float(scores.mean()), "std": float(scores.std()), "folds": folds}


def _covariate_effects(df: pd.DataFrame, missing: pd.Series, columns: list[str]) -> dict[str, list[dict[str, Any]]]:
    """Qué variables más distinguen a las filas sin Y de las que sí la tienen (diferencia estandarizada / V de Cramér)."""
    numeric, categorical = [], []
    for c in columns:
        series = df[c]
        if pd.api.types.is_numeric_dtype(series):
            a, b = series[missing].dropna(), series[~missing].dropna()
            if len(a) > 1 and len(b) > 1:
                pooled = math.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
                if pooled > 0:
                    numeric.append({"variable": c, "std_mean_difference": round(float((a.mean() - b.mean()) / pooled), 4)})
        else:
            table = pd.crosstab(series.fillna("(ausente)").astype(str), missing)
            if table.shape[0] >= 2 and table.shape[1] == 2:
                chi2 = stats.chi2_contingency(table, correction=False)[0]
                categorical.append({"variable": c, "cramers_v": round(math.sqrt(chi2 / table.to_numpy().sum()), 4)})
    numeric.sort(key=lambda r: -abs(r["std_mean_difference"]))
    categorical.sort(key=lambda r: -r["cramers_v"])
    return {"numeric": numeric[:3], "categorical": categorical[:3]}


def check_missingness(df: pd.DataFrame, target_column: str, sensitive_attribute: str = "") -> Finding:
    if target_column not in df.columns:
        return inconclusive(f"la columna declarada '{target_column}' no existe en el dataset.")
    missing = _missing_mask(df[target_column])
    n_missing, n_total = int(missing.sum()), len(df)
    base = {"rows_total": n_total, "target_missing": n_missing, "target_observed": n_total - n_missing,
            "target_missing_rate": round(n_missing / n_total, 4) if n_total else None}
    if n_missing == 0:
        return inconclusive(
            "el dataset no contiene filas sin Y: si hubo una selección antes de armarlo (por ejemplo, solo se conserva a quien recibió el crédito), no es visible aquí.",
            **base,
        )
    if n_missing < MIN_CASES or n_total - n_missing < MIN_CASES:
        return inconclusive(
            f"hay muy pocas filas {'sin' if n_missing < MIN_CASES else 'con'} Y ({n_missing if n_missing < MIN_CASES else n_total - n_missing}; "
            f"se necesitan al menos {MIN_CASES}) para comparar con fiabilidad.",
            **base,
        )

    if n_total > MAX_ROWS:
        keep = df.sample(MAX_ROWS, random_state=0).index
        df, missing = df.loc[keep], missing.loc[keep]
        base["sampled_rows"] = MAX_ROWS

    limits = list(_LIMITS)
    group = None
    if sensitive_attribute and sensitive_attribute in df.columns:
        group = _group_differential(df, missing, sensitive_attribute)
        if group is None:
            limits.append(f"No se pudo comparar por '{sensitive_attribute}': menos de 2 grupos con {MIN_GROUP_SIZE} casos o sin variación en los faltantes.")
    else:
        limits.append("No se declaró un atributo protegido válido: no se comparó la tasa de faltantes entre grupos.")

    columns = _covariates(df, target_column)
    auc = _cv_auc(df, missing, columns) if columns else None
    if auc is None:
        limits.append("No hubo covariables utilizables para predecir qué filas faltan.")
    effects = _covariate_effects(df, missing, columns) if columns else {"numeric": [], "categorical": []}

    flagged_group = bool(group and group["flagged"])
    flagged_auc = bool(auc and auc["mean"] >= AUC_THRESHOLD)
    measurements = {**base, "group_differential": group, "predictability_of_missing": auc, "top_covariate_differences": effects,
                    "signals": {"group_differential": flagged_group, "predictable_from_observed": flagged_auc}}

    rate_text = f"A {_pct(n_missing / n_total)} de las filas les falta Y"
    if flagged_group or flagged_auc:
        status, reason = FindingStatus.SUPPORTED, None
        evidence = []
        if flagged_group:
            evidence.append(
                f"la tasa de faltantes difiere entre grupos ({group['group_highest_missing']} frente a {group['group_lowest_missing']}, "
                f"p {_p(group['test']['p_value'])})"
            )
        if flagged_auc:
            top = (effects["numeric"][:1] and effects["numeric"][0]["variable"]) or (effects["categorical"][:1] and effects["categorical"][0]["variable"]) or "las demás columnas"
            evidence.append(f"lo observado permite anticipar qué filas faltan (AUC {_num(auc['mean'])}; la variable que más las distingue es {top})")
        summary = (
            f"{rate_text}, y que falten no es azar respecto de lo observado: " + " y ".join(evidence) + ". Es un indicio compatible con la hipótesis "
            "de sesgo de selección: Y solo existe para un subconjunto con un perfil distinto."
        )
    else:
        status, reason = FindingStatus.NOT_SUPPORTED, None
        summary = (
            f"{rate_text}, y no se observa que dependa de las columnas disponibles"
            + (f" (AUC {_num(auc['mean'])}, por debajo de {_num(AUC_THRESHOLD)})" if auc else "")
            + ". Es compatible con faltantes al azar, pero NO descarta que dependan del propio valor de Y."
        )
    return Finding(agent=AGENT, bias_type=BiasType.SELECTION, status=status, reason=reason, summary=summary,
                   measurements=measurements, thresholds=_thresholds(), limits=limits)
