"""Cálculo determinista de sesgos, separado de los agentes: estadística pura, sin LLM y SIN umbrales propios.

Cada función recibe sus umbrales como argumentos explícitos. Los valores y su procedencia (qué fuente los respalda, cuáles son convenciones)
viven en los verificadores de `capa2_verificadores/sesgos/` y en `nucleo/procedencia.py`; aquí solo está la matemática. Los verificadores
llaman a estas funciones con sus constantes y construyen el hallazgo (veredicto, resumen, límites).

Contenido:
    máscaras y supuestos      favorable_mask · chi2_assumptions
    comparación por grupos    compare_each_group · pick_reference · comparisons_block · compare_error_rates
    modelo logístico          ModelError · fit_logit · design_matrix · standardized_rates · coefficient_summary
    faltantes de Y            missing_mask · group_missing_differential · candidate_covariates · cv_auc · covariate_effects
"""
from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import expit
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler



# ---------------------------------------------------------------------------------------------
# Máscaras y supuestos
# ---------------------------------------------------------------------------------------------


def favorable_mask(series: pd.Series, favorable: Any) -> pd.Series:
    """Coincidencia tolerante a espacios y a 1 frente a 1.0; no adivina: compara con lo declarado."""
    wanted = str(favorable).strip()
    try:
        number = float(wanted)
    except ValueError:
        return series.map(lambda v: str(v).strip()) == wanted
    return pd.to_numeric(series.map(lambda v: str(v).strip()), errors="coerce") == number


def chi2_assumptions(expected, min_expected_count: int) -> dict[str, Any]:
    """Supuesto de la aproximación chi-cuadrado (Kim, 2017, Restor Dent Endod 42(2)): no más del 20 % de las celdas con frecuencia esperada < 5 y ninguna < 1."""
    flat = expected.ravel()
    share = float((flat < min_expected_count).mean())
    return {"ok": bool(share <= 0.20 and flat.min() >= 1), "share_cells_below_5": round(share, 4), "min_expected": round(float(flat.min()), 3)}


# ---------------------------------------------------------------------------------------------
# Comparación entre grupos
# ---------------------------------------------------------------------------------------------


def compare_each_group(
    rows: list[dict[str, Any]], count_key: str, hit_key: str, rate_key: str, reference: dict[str, Any],
    *, min_group_size: int, alpha: float, ratio_threshold: float, min_expected_count: int,
) -> list[dict[str, Any]]:
    """Compara CADA grupo con un grupo de referencia (razón de tasas y prueba 2×2 por par). No cambia el veredicto del hallazgo:
    solo muestra todos los pares, no solo los extremos. Se marca un grupo con α corregido por Bonferroni (α / número de pares; Kim, 2017, comparación
    por pares tras un chi-cuadrado global); el p que se muestra es el SIN corregir."""
    pairs = [r for r in rows if r["group"] != reference["group"] and r[count_key] >= min_group_size]
    corrected_alpha = alpha / max(len(pairs), 1)
    out = []
    for r in rows:
        if r["group"] == reference["group"] or r[count_key] < min_group_size:
            continue
        table = [[r[hit_key], r[count_key] - r[hit_key]], [reference[hit_key], reference[count_key] - reference[hit_key]]]
        if sum(t[0] for t in table) == 0 or sum(t[1] for t in table) == 0:
            p_value = None
        else:
            chi2, p_chi2, _, expected = stats.chi2_contingency(table, correction=False)
            p_value = float(stats.fisher_exact(table)[1]) if expected.min() < min_expected_count else float(p_chi2)
        ratio = r[rate_key] / reference[rate_key] if reference[rate_key] > 0 else None
        out.append({
            "group": r["group"], "n": r[count_key], "rate": round(r[rate_key], 4), "ratio_vs_reference": None if ratio is None else round(ratio, 4),
            "p_value": p_value, "alpha_corrected": round(corrected_alpha, 5),
            "flagged": bool(ratio is not None and p_value is not None and ratio < ratio_threshold and p_value < corrected_alpha),
        })
    return sorted(out, key=lambda x: x["rate"])


def pick_reference(rows: list[dict[str, Any]], count_key: str, rate_key: str, name: Optional[str], *, min_group_size: int) -> tuple[Optional[dict[str, Any]], str]:
    """Devuelve (fila de referencia, origen). Sin grupo declarado, la referencia es el de mayor tasa (como la regla de los cuatro quintos)."""
    usable = [r for r in rows if r[count_key] >= min_group_size]
    if name:
        match = [r for r in usable if r["group"] == str(name).strip()]
        return (match[0], "declarado") if match else (None, "declarado_no_usable")
    return (max(usable, key=lambda r: r[rate_key]), "mayor_tasa") if usable else (None, "mayor_tasa")


def comparisons_block(
    rows: list[dict[str, Any]], count_key: str, hit_key: str, rate_key: str, reference_group: Optional[str],
    *, min_group_size: int, alpha: float, ratio_threshold: float, min_expected_count: int,
) -> dict[str, Any]:
    ref, origin = pick_reference(rows, count_key, rate_key, reference_group, min_group_size=min_group_size)
    if ref is None:
        return {"reference_origin": origin, "reference_group": reference_group, "comparisons": [],
                "note": f"el grupo de referencia declarado ({reference_group!r}) no existe o tiene menos de {min_group_size} casos; se muestra solo el resultado entre extremos."}
    return {"reference_origin": origin, "reference_group": ref["group"], "reference_rate": round(ref[rate_key], 4),
            "comparisons": compare_each_group(rows, count_key, hit_key, rate_key, ref, min_group_size=min_group_size, alpha=alpha,
                                              ratio_threshold=ratio_threshold, min_expected_count=min_expected_count)}


def compare_error_rates(
    name: str, rows: list[dict[str, Any]], count_key: str, hit_key: str, rate_key: str, reference_group: Optional[str] = None,
    *, min_group_size: int, alpha: float, ratio_threshold: float, min_expected_count: int,
) -> Optional[dict[str, Any]]:
    """Compara una tasa (TPR o FPR) entre los grupos con casos suficientes de la clase real correspondiente."""
    usable = [r for r in rows if r[count_key] >= min_group_size]
    if len(usable) < 2:
        return None
    low, high = min(usable, key=lambda r: r[rate_key]), max(usable, key=lambda r: r[rate_key])
    table = [[r[hit_key], r[count_key] - r[hit_key]] for r in usable]
    if sum(t[0] for t in table) == 0 or sum(t[1] for t in table) == 0 or high[rate_key] == 0:
        return {"name": name, "measurable": False, "reason": "sin variación en la decisión dentro de esta clase"}
    chi2, p_chi2, _, expected = stats.chi2_contingency(table, correction=False)
    if len(usable) == 2 and expected.min() < min_expected_count:
        test, p_value = "Fisher exacta", float(stats.fisher_exact(table)[1])
    else:
        test, p_value = "chi-cuadrado de independencia", float(p_chi2)
    assumptions = chi2_assumptions(expected, min_expected_count)
    reliable = not (len(usable) > 2 and not assumptions["ok"])
    ratio = low[rate_key] / high[rate_key]
    return {
        "name": name, "measurable": True, "group_lowest": low["group"], "group_highest": high["group"],
        "rate_lowest": round(low[rate_key], 4), "rate_highest": round(high[rate_key], 4), "ratio_lowest_over_highest": round(ratio, 4),
        "difference": round(high[rate_key] - low[rate_key], 4), "test": test, "p_value": p_value,
        "flagged": bool(reliable and p_value < alpha and ratio < ratio_threshold), "groups_compared": len(usable),
        "test_reliable": reliable, "assumptions": assumptions,
        "groups_excluded": [r["group"] for r in rows if r[count_key] < min_group_size],
        **comparisons_block(rows, count_key, hit_key, rate_key, reference_group, min_group_size=min_group_size, alpha=alpha,
                            ratio_threshold=ratio_threshold, min_expected_count=min_expected_count),
    }


# ---------------------------------------------------------------------------------------------
# Modelo logístico y estandarización marginal
# ---------------------------------------------------------------------------------------------


class ModelError(RuntimeError):
    """El modelo no se pudo ajustar de forma fiable (separación perfecta, multicolinealidad, no convergencia)."""


def fit_logit(
    X: np.ndarray, y: np.ndarray, max_iter: int = 100, tol: float = 1e-9, firth: bool = False
) -> tuple[np.ndarray, np.ndarray]:
    """Máxima verosimilitud por mínimos cuadrados reponderados (IRLS). Devuelve (coeficientes, covarianza).

    Con `firth=True` aplica la corrección de Firth (verosimilitud penalizada), la solución estándar cuando hay separación
    (una categoría sin casos favorables, por ejemplo): da estimaciones finitas donde la máxima verosimilitud diverge."""
    k = X.shape[1]
    beta = np.zeros(k)
    converged = False
    for _ in range(max_iter):
        p = expit(X @ beta)
        w = p * (1 - p)
        information = X.T @ (X * w[:, None]) + 1e-10 * np.eye(k)
        try:
            if firth:
                inverse = np.linalg.inv(information)
                leverage = w * np.einsum("ij,jk,ik->i", X, inverse, X)
                step = inverse @ (X.T @ (y - p + leverage * (0.5 - p)))
                step = np.clip(step, -5, 5)
            else:
                step = np.linalg.solve(information, X.T @ (y - p))
        except np.linalg.LinAlgError as exc:
            raise ModelError("multicolinealidad entre los factores declarados") from exc
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            converged = True
            break
    if not converged:
        raise ModelError("el modelo no convergió (suele ocurrir si algún factor predice el resultado casi sin error)")
    if not firth and np.max(np.abs(beta)) > 25:
        raise ModelError("separación casi perfecta (algún factor predice el resultado casi sin error)")
    p = expit(X @ beta)
    try:
        covariance = np.linalg.inv(X.T @ (X * (p * (1 - p))[:, None]))
    except np.linalg.LinAlgError as exc:
        raise ModelError("multicolinealidad entre los factores declarados") from exc
    if not np.all(np.isfinite(covariance)) or np.any(np.diag(covariance) <= 0):
        raise ModelError("la covarianza del modelo no es válida (multicolinealidad)")
    return beta, covariance


def design_matrix(frame: pd.DataFrame, controls: list[str], *, max_levels: int, min_level_count: int) -> tuple[np.ndarray, list[str], dict[str, Any]]:
    """Columnas del modelo para los factores declarados: numéricos estandarizados, categóricos en indicadoras."""
    blocks, names, notes = [], [], {"used": [], "excluded": {}, "imputed": {}, "grouped_rare_levels": {}}
    for column in controls:
        series = frame[column]
        if series.nunique(dropna=True) < 2:
            notes["excluded"][column] = "sin variación"
            continue
        if pd.api.types.is_numeric_dtype(series):
            missing = int(series.isna().sum())
            values = series.fillna(series.median()).astype(float)
            sd = values.std(ddof=0)
            blocks.append(((values - values.mean()) / sd).to_numpy()[:, None])
            names.append(column)
            if missing:
                notes["imputed"][column] = missing
        else:
            text = series.map(lambda v: "(ausente)" if pd.isna(v) else str(v).strip())
            if text.nunique() > max_levels:
                notes["excluded"][column] = f"más de {max_levels} niveles"
                continue
            counts = text.value_counts()
            rare = sorted(counts[counts < min_level_count].index)
            if rare:
                text = text.where(~text.isin(rare), "(otros)")
                notes["grouped_rare_levels"][column] = rare
            reference = text.value_counts().index[0]  # nivel de referencia: el más frecuente
            dummies = pd.get_dummies(text, prefix=column, dtype=float).drop(columns=f"{column}_{reference}")
            if dummies.shape[1] == 0:
                notes["excluded"][column] = "sin variación"
                continue
            blocks.append(dummies.to_numpy())
            names += list(dummies.columns)
        notes["used"].append(column)
    X = np.hstack(blocks) if blocks else np.empty((len(frame), 0))
    return X, names, notes


def standardized_rates(X: np.ndarray, beta: np.ndarray, covariance: np.ndarray, group_col: int, *, seed: int, draws: int) -> dict[str, Any]:
    """Tasa favorable si TODOS fueran del grupo 1 (menor tasa) o del grupo 0 (mayor tasa), con los factores tal cual."""
    X1, X0 = X.copy(), X.copy()
    X1[:, group_col], X0[:, group_col] = 1.0, 0.0
    point = (float(expit(X1 @ beta).mean()), float(expit(X0 @ beta).mean()))
    rng = np.random.default_rng(seed)
    simulated = rng.multivariate_normal(beta, covariance, size=draws)
    r1, r0 = [], []
    for start in range(0, draws, 100):
        chunk = simulated[start:start + 100].T
        r1.append(expit(X1 @ chunk).mean(axis=0))
        r0.append(expit(X0 @ chunk).mean(axis=0))
    r1, r0 = np.concatenate(r1), np.concatenate(r0)

    def ci(a: np.ndarray) -> list[float]:
        return [round(float(np.percentile(a, 2.5)), 4), round(float(np.percentile(a, 97.5)), 4)]

    return {
        "rate_lowest_group": round(point[0], 4), "rate_lowest_group_ci95": ci(r1),
        "rate_highest_group": round(point[1], 4), "rate_highest_group_ci95": ci(r0),
        "ratio": round(point[0] / point[1], 4), "ratio_ci95": ci(r1 / r0),
        "difference_highest_minus_lowest": round(point[1] - point[0], 4), "difference_ci95": ci(r0 - r1),
    }


def coefficient_summary(beta: float, variance: float) -> dict[str, Any]:
    se = float(np.sqrt(variance))
    z = beta / se
    return {
        "odds_ratio": round(float(np.exp(beta)), 4), "odds_ratio_ci95": [round(float(np.exp(beta - 1.96 * se)), 4), round(float(np.exp(beta + 1.96 * se)), 4)],
        "log_odds": round(float(beta), 4), "p_value": float(2 * stats.norm.sf(abs(z))),
    }


# ---------------------------------------------------------------------------------------------
# Faltantes de Y (sesgo de selección)
# ---------------------------------------------------------------------------------------------


def missing_mask(series: pd.Series) -> pd.Series:
    blank = series.map(lambda v: isinstance(v, str) and v.strip() == "")
    return series.isna() | blank


def group_missing_differential(df: pd.DataFrame, missing: pd.Series, sensitive: str, *, min_group_size: int, alpha: float, rate_ratio: float) -> Optional[dict[str, Any]]:
    groups = df[sensitive].map(lambda v: "(ausente)" if pd.isna(v) else str(v).strip())
    rows = []
    for name, idx in groups.groupby(groups).groups.items():
        n = len(idx)
        k = int(missing.loc[idx].sum())
        if n >= min_group_size:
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
    flagged = p_value < alpha and (ratio is None or ratio >= rate_ratio)
    return {
        "groups": rows, "group_lowest_missing": low["group"], "group_highest_missing": high["group"],
        "ratio_highest_over_lowest": round(ratio, 4) if ratio is not None else None,
        "test": {"name": name, "p_value": p_value, "dof": int(dof)}, "flagged": bool(flagged),
    }


def candidate_covariates(df: pd.DataFrame, target: str, *, max_levels: int) -> list[str]:
    from ...interfaz.perfilado.perfilador import is_id_column  # import tardío: el perfilador importa los verificadores, que importan este módulo

    keep = []
    for column in df.columns:
        series = df[column]
        if column == target or is_id_column(series, column) or series.nunique(dropna=True) < 2:
            continue
        if not pd.api.types.is_numeric_dtype(series) and series.nunique(dropna=True) > max_levels:
            continue
        keep.append(column)
    return keep


def cv_auc(df: pd.DataFrame, missing: pd.Series, columns: list[str], *, folds: int) -> Optional[dict[str, float]]:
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
    n_folds = min(folds, int(y.sum()), int((1 - y).sum()))
    if n_folds < 2:
        return None
    cv = StratifiedKFold(n_splits=n_folds, shuffle=True, random_state=0)
    scores = cross_val_score(model, X, y, cv=cv, scoring="roc_auc")
    return {"mean": float(scores.mean()), "std": float(scores.std()), "folds": n_folds}


def covariate_effects(df: pd.DataFrame, missing: pd.Series, columns: list[str]) -> dict[str, list[dict[str, Any]]]:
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
