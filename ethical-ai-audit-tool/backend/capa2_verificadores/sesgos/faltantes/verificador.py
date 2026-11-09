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
from ....nucleo.herramientas import calculo_sesgos as calculo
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


# La matemática vive en `nucleo/herramientas/calculo_sesgos.py`; aquí se llama con los umbrales (convenciones) de este verificador.
_missing_mask = calculo.missing_mask
_covariate_effects = calculo.covariate_effects


def _group_differential(df: pd.DataFrame, missing: pd.Series, sensitive: str) -> Optional[dict[str, Any]]:
    return calculo.group_missing_differential(df, missing, sensitive, min_group_size=MIN_GROUP_SIZE, alpha=ALPHA, rate_ratio=RATE_RATIO)


def _covariates(df: pd.DataFrame, target: str) -> list[str]:
    return calculo.candidate_covariates(df, target, max_levels=MAX_LEVELS)


def _cv_auc(df: pd.DataFrame, missing: pd.Series, columns: list[str]) -> Optional[dict[str, float]]:
    return calculo.cv_auc(df, missing, columns, folds=FOLDS)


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
