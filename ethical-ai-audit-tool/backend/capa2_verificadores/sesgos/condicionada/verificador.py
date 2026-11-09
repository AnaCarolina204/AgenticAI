"""Agente de disparidad condicionada: ¿la brecha entre grupos persiste cuando se comparan personas con el mismo perfil en
los factores que la persona auditora declara LEGÍTIMOS? (refina la verificación del sesgo HISTÓRICO).

Método: regresión logística de Y sobre el grupo y los factores declarados (IRLS en NumPy), y estandarización marginal
(«g-computación»): la tasa favorable que tendría cada grupo si todas las personas de la muestra tuvieran ese grupo, con
los factores tal como están. Intervalos por simulación de los coeficientes (Krinsky–Robb). Sin LLM.

Advertencias que el hallazgo siempre lleva: (1) QUÉ factores son legítimos es una decisión normativa de quien audita, no
del cálculo; (2) controlar por una variable que a su vez es CONSECUENCIA de la discriminación (p. ej. el puesto) puede
ocultarla; (3) las variables omitidas pueden explicar o crear la brecha; (4) se asume efecto lineal y sin interacciones.
"""
from __future__ import annotations

from typing import Any, Optional

import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import expit
from sklearn.metrics import roc_auc_score

from ....esquemas.contexto import BiasType
from ....esquemas.hallazgos import Finding, FindingStatus
from ....nucleo.herramientas import calculo_sesgos as calculo
from ....interfaz.perfilado.perfilador import is_id_column
from ..disparidad_tasas.verificador import ALPHA, MIN_GROUP_SIZE, RATIO_THRESHOLD, _favorable_mask, _num, _p, _pct, check_disparity

AGENT = "CONDITIONAL_DISPARITY_AGENT"
MAX_LEVELS = 20  # factores categóricos con más niveles no se usan (se informa)
MIN_LEVEL_COUNT = 30  # niveles con menos casos se agrupan en «(otros)»: con pocos casos el modelo puede divergir (separación)
MIN_ROWS_PER_PARAMETER = 10  # filas por coeficiente del modelo, como mínimo
MAX_PENALIZED_COEFFICIENT = 15  # con Firth, un coeficiente de factor mayor que esto delata una variable casi idéntica a Y
MAX_FIT_AUC = 0.995  # si los factores predicen Y casi sin error, controlar por ellos equivale a controlar por Y
DRAWS = 1000  # simulaciones de coeficientes para los intervalos
SEED = 0

_LIMITS = [
    "QUÉ factores son legítimos lo decide la persona auditora, no el cálculo: el resultado depende de ese conjunto declarado.",
    "Si un factor declarado es a su vez consecuencia de la discriminación (p. ej. el puesto o la ocupación), controlar por él puede ocultarla.",
    "Las variables que no se incluyeron pueden explicar —o crear— parte de la brecha.",
    "Se asume efecto lineal (en log-odds) de los factores numéricos y sin interacciones con el grupo.",
    "Los intervalos son aproximados (simulación de los coeficientes del modelo).",
    f"El umbral de {RATIO_THRESHOLD:.1f} en la razón de tasas estandarizadas es una convención, no una prueba legal.",
]


def _thresholds() -> dict[str, Any]:
    return {"ratio": RATIO_THRESHOLD, "alpha": ALPHA, "min_group_size": MIN_GROUP_SIZE,
            "min_rows_per_parameter": MIN_ROWS_PER_PARAMETER, "nota": "convenciones"}


def inconclusive(reason: str, **measurements: Any) -> Finding:
    return Finding(
        agent=AGENT, bias_type=BiasType.HISTORICAL, status=FindingStatus.INCONCLUSIVE, reason=reason,
        summary=f"No se pudo verificar si la disparidad persiste al controlar por factores legítimos: {reason}",
        measurements=measurements, thresholds=_thresholds(), limits=list(_LIMITS),
    )


# La matemática (IRLS, Firth, estandarización marginal) vive en `nucleo/herramientas/calculo_sesgos.py`; aquí se llama con los parámetros de este verificador.
ModelError = calculo.ModelError
fit_logit = calculo.fit_logit
_coefficient = calculo.coefficient_summary


def _design(frame: pd.DataFrame, controls: list[str]) -> tuple[np.ndarray, list[str], dict[str, Any]]:
    return calculo.design_matrix(frame, controls, max_levels=MAX_LEVELS, min_level_count=MIN_LEVEL_COUNT)


def _standardized(X: np.ndarray, beta: np.ndarray, covariance: np.ndarray, group_col: int) -> dict[str, Any]:
    return calculo.standardized_rates(X, beta, covariance, group_col, seed=SEED, draws=DRAWS)


def check_conditional_disparity(
    df: pd.DataFrame, target_column: str, sensitive_attribute: str, favorable_outcome: Any, legitimate_factors: list[str]
) -> Finding:
    if not legitimate_factors:
        return inconclusive(
            "no se declararon factores legítimos (`legitimate_factors`). Cuáles son legítimos es una decisión de quien audita; no se eligen por cuenta propia."
        )
    missing_columns = [c for c in legitimate_factors if c not in df.columns]
    if missing_columns:
        return inconclusive(f"los factores declarados no existen en el dataset: {missing_columns}.")
    controls = [c for c in dict.fromkeys(legitimate_factors) if c not in (target_column, sensitive_attribute)]
    skipped = [c for c in legitimate_factors if c in (target_column, sensitive_attribute)]

    base = check_disparity(df, target_column, sensitive_attribute, favorable_outcome)
    low_name, high_name = base.measurements.get("group_lowest_rate"), base.measurements.get("group_highest_rate")
    if low_name is None:
        return inconclusive(f"no se pudo establecer la disparidad de partida: {base.reason}")

    keep = df[[target_column, sensitive_attribute, *controls]].dropna(subset=[target_column, sensitive_attribute]).reset_index(drop=True)
    keep["_g"] = keep[sensitive_attribute].map(lambda v: str(v).strip())
    keep = keep[keep["_g"].isin([low_name, high_name])].reset_index(drop=True)
    y = _favorable_mask(keep[target_column], favorable_outcome).to_numpy().astype(float)
    group = (keep["_g"] == low_name).to_numpy().astype(float)

    controls_matrix, control_names, notes = _design(keep, controls)
    if skipped:
        notes["excluded"].update({c: "es la variable objetivo o el atributo protegido" for c in skipped})
    if not notes["used"]:
        return inconclusive("ningún factor declarado se pudo usar (ver motivos).", factors_excluded=notes["excluded"])
    parameters = 2 + controls_matrix.shape[1]
    if len(keep) < MIN_ROWS_PER_PARAMETER * parameters:
        return inconclusive(
            f"hay {len(keep)} filas para {parameters} coeficientes; se necesitan al menos {MIN_ROWS_PER_PARAMETER} por coeficiente. Declara menos factores o usa más datos.",
            factors_excluded=notes["excluded"],
        )

    ones = np.ones((len(keep), 1))
    X_unadjusted = np.hstack([ones, group[:, None]])
    X_adjusted = np.hstack([ones, group[:, None], controls_matrix])
    method = "máxima verosimilitud"
    try:
        try:
            b_u, v_u = fit_logit(X_unadjusted, y)
            b_a, v_a = fit_logit(X_adjusted, y)
        except ModelError:
            b_u, v_u = fit_logit(X_unadjusted, y, firth=True)
            b_a, v_a = fit_logit(X_adjusted, y, firth=True)
            method = "Firth (verosimilitud penalizada, por separación en algún factor)"
            if np.max(np.abs(b_a[2:])) > MAX_PENALIZED_COEFFICIENT:
                raise ModelError("algún factor predice el resultado casi sin error; controlar por él equivale a controlar por Y")
    except ModelError as exc:
        return inconclusive(f"el modelo no se pudo ajustar de forma fiable: {exc}.", factors_used=notes["used"], factors_excluded=notes["excluded"])

    fit_auc = float(roc_auc_score(y, expit(X_adjusted @ b_a)))
    if fit_auc >= MAX_FIT_AUC:
        return inconclusive(
            f"los factores declarados predicen el resultado casi sin error (AUC {_num(fit_auc, 3)}): controlar por ellos equivale a controlar por Y y la comparación no tiene sentido.",
            factors_used=notes["used"], factors_excluded=notes["excluded"],
        )
    unadjusted, adjusted = _coefficient(b_u[1], v_u[1, 1]), _coefficient(b_a[1], v_a[1, 1])
    attenuation = round(float(1 - b_a[1] / b_u[1]), 4) if b_u[1] != 0 and np.sign(b_u[1]) == np.sign(b_a[1]) else None
    standardized = _standardized(X_adjusted, b_a, v_a, group_col=1)
    ratio = standardized["ratio"]
    significant = adjusted["p_value"] < ALPHA

    measurements = {
        "groups_compared": {"lowest_rate": low_name, "highest_rate": high_name}, "rows_used": len(keep),
        "factors_used": notes["used"], "factors_excluded": notes["excluded"], "numeric_values_imputed_with_median": notes["imputed"],
        "rare_levels_grouped_as_otros": notes["grouped_rare_levels"],
        "unadjusted": unadjusted, "adjusted": adjusted, "standardized_rates": standardized,
        "share_of_gap_explained_by_factors": attenuation, "fit_method": method, "fit_auc": round(fit_auc, 4), "unconditional_status": base.status.value,
    }
    factors_text = ", ".join(notes["used"])
    reversed_gap = bool(b_u[1] != 0 and np.sign(b_u[1]) != np.sign(b_a[1]))
    explained = (
        f" Al controlar por los factores declarados la brecha original desaparece e incluso se invierte (el grupo «{low_name}» queda igual o por encima)." if reversed_gap
        else f" Los factores declarados explican alrededor del {_pct(attenuation)} de la brecha original (en log-odds)." if attenuation is not None and attenuation >= 0
        else " Al controlar por los factores declarados la brecha NO se reduce (se mantiene o aumenta)." if attenuation is None or attenuation < 0 else ""
    )
    comparison = (
        f"con el mismo perfil en {factors_text}, el grupo «{low_name}» tendría el resultado favorable en {_pct(standardized['rate_lowest_group'])} "
        f"frente a {_pct(standardized['rate_highest_group'])} del grupo «{high_name}» (razón {_num(ratio)})"
    )
    limits = list(_LIMITS)
    if method.startswith("Firth"):
        limits.append("Se usó regresión penalizada de Firth porque algún factor tiene categorías con (casi) ningún caso favorable o desfavorable.")
    if notes["grouped_rare_levels"]:
        limits.append(f"Niveles con menos de {MIN_LEVEL_COUNT} casos agrupados en «(otros)»: " + "; ".join(f"{c} ({', '.join(v)})" for c, v in notes["grouped_rare_levels"].items()) + ".")
    if notes["excluded"]:
        limits.append("Factores no usados: " + "; ".join(f"{c} ({why})" for c, why in notes["excluded"].items()) + ".")

    if ratio >= RATIO_THRESHOLD:
        status, reason = FindingStatus.NOT_SUPPORTED, None
        summary = (
            f"Tras controlar por los factores declarados, la brecha se reduce: {comparison}, por encima del umbral convencional de {_num(RATIO_THRESHOLD, 1)}."
            + explained + " Atención: si alguno de esos factores es a su vez consecuencia de la discriminación, controlar por él puede ocultarla."
        )
    elif significant:
        status, reason = FindingStatus.SUPPORTED, None
        summary = (
            f"La disparidad persiste tras controlar por los factores declarados: {comparison}, por debajo de {_num(RATIO_THRESHOLD, 1)} "
            f"(p {_p(adjusted['p_value'])})." + explained + " Es un indicio que apunta a algo más que los factores declarados, no una prueba de discriminación: "
            "pueden faltar variables."
        )
    else:
        status = FindingStatus.INCONCLUSIVE
        reason = "tras controlar, la razón sigue por debajo del umbral, pero la diferencia es compatible con el azar con estos datos."
        summary = f"No concluyente. Tras controlar por los factores declarados, {comparison}, pero la diferencia podría ser azar (p {_p(adjusted['p_value'])})."

    return Finding(agent=AGENT, bias_type=BiasType.HISTORICAL, status=status, reason=reason, summary=summary,
                   measurements=measurements, thresholds=_thresholds(), limits=limits)
