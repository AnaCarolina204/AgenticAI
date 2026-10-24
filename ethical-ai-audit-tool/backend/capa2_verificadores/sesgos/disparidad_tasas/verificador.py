"""Agente de disparidad: ¿el resultado favorable se reparte parejo entre los grupos? (verifica el sesgo HISTÓRICO).

Todo es cálculo determinista, sin LLM: las tasas por grupo y la razón/diferencia de paridad demográfica las calcula Fairlearn
(MetricFrame, demographic_parity_ratio/difference); la inferencia (chi-cuadrado, Fisher) y el intervalo de Katz, SciPy y fórmula directa. Los umbrales son CONVENCIONES declaradas en cada hallazgo:
la razón de 0,8 («regla de los cuatro quintos») no es una prueba de discriminación. Una disparidad tampoco la
prueba: puede tener explicaciones legítimas en variables que este cálculo no controla.
"""
from __future__ import annotations

import math
from typing import Any, Optional

import fairlearn
import pandas as pd
from fairlearn.metrics import MetricFrame, demographic_parity_difference, demographic_parity_ratio, selection_rate
from scipy import stats

from ....esquemas.contexto import BiasType
from ....esquemas.hallazgos import Finding, FindingStatus

AGENT = "DISPARITY_AGENT"
MIN_GROUP_SIZE = 30  # por debajo, la tasa de un grupo es demasiado inestable para compararla
UNKNOWN_GROUP_TOKENS = {"", "?", "unknown", "unknown/invalid", "n/a", "na", "nan", "none", "null", "desconocido", "sin dato", "(ausente)"}
RATIO_THRESHOLD = 0.8  # convención (regla de los cuatro quintos)
ALPHA = 0.05
MIN_EXPECTED_COUNT = 5  # por debajo, la aproximación chi-cuadrado no es fiable (se usa la prueba exacta de Fisher)

_LIMITS = [
    "No controla por otras variables (p. ej. nivel educativo): una disparidad puede tener explicaciones legítimas; no prueba discriminación.",
    f"El umbral de {RATIO_THRESHOLD:.1f} en la razón de tasas es una convención, no una prueba legal.",
    "Mide el resultado REGISTRADO (Y), no necesariamente lo que se quiere decidir (Y*).",
]


def _pct(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + " %"


def _num(x: float, digits: int = 2) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


def _p(p: float) -> str:
    return "< 0,0001" if p < 1e-4 else _num(p, 4)


def _thresholds() -> dict[str, Any]:
    return {"ratio": RATIO_THRESHOLD, "alpha": ALPHA, "min_group_size": MIN_GROUP_SIZE, "nota": "convenciones"}


def inconclusive(reason: str, **measurements: Any) -> Finding:
    return Finding(
        agent=AGENT, bias_type=BiasType.HISTORICAL, status=FindingStatus.INCONCLUSIVE, reason=reason,
        summary=f"No se pudo verificar la disparidad entre grupos: {reason}", measurements=measurements,
        thresholds=_thresholds(), limits=list(_LIMITS),
    )


def _favorable_mask(series: pd.Series, favorable: Any) -> pd.Series:
    """Coincidencia tolerante a espacios y a 1 frente a 1.0; no adivina: compara con lo declarado."""
    wanted = str(favorable).strip()
    try:
        number = float(wanted)
    except ValueError:
        return series.map(lambda v: str(v).strip()) == wanted
    return pd.to_numeric(series.map(lambda v: str(v).strip()), errors="coerce") == number


def chi2_assumptions(expected) -> dict[str, Any]:
    """Supuesto de la aproximación chi-cuadrado (Kim, 2017, Restor Dent Endod 42(2)): no más del 20 % de las celdas con frecuencia esperada < 5 y ninguna < 1."""
    flat = expected.ravel()
    share = float((flat < MIN_EXPECTED_COUNT).mean())
    return {"ok": bool(share <= 0.20 and flat.min() >= 1), "share_cells_below_5": round(share, 4), "min_expected": round(float(flat.min()), 3)}


def compare_each_group(rows: list[dict[str, Any]], count_key: str, hit_key: str, rate_key: str, reference: dict[str, Any]) -> list[dict[str, Any]]:
    """Compara CADA grupo con un grupo de referencia (razón de tasas y prueba 2×2 por par). No cambia el veredicto del hallazgo:
    solo muestra todos los pares, no solo los extremos. Se marca un grupo con α corregido por Bonferroni (α / número de pares; Kim, 2017, comparación
    por pares tras un chi-cuadrado global); el p que se muestra es el SIN corregir."""
    pairs = [r for r in rows if r["group"] != reference["group"] and r[count_key] >= MIN_GROUP_SIZE]
    alpha = ALPHA / max(len(pairs), 1)
    out = []
    for r in rows:
        if r["group"] == reference["group"] or r[count_key] < MIN_GROUP_SIZE:
            continue
        table = [[r[hit_key], r[count_key] - r[hit_key]], [reference[hit_key], reference[count_key] - reference[hit_key]]]
        if sum(t[0] for t in table) == 0 or sum(t[1] for t in table) == 0:
            p_value = None
        else:
            chi2, p_chi2, _, expected = stats.chi2_contingency(table, correction=False)
            p_value = float(stats.fisher_exact(table)[1]) if expected.min() < MIN_EXPECTED_COUNT else float(p_chi2)
        ratio = r[rate_key] / reference[rate_key] if reference[rate_key] > 0 else None
        out.append({
            "group": r["group"], "n": r[count_key], "rate": round(r[rate_key], 4), "ratio_vs_reference": None if ratio is None else round(ratio, 4),
            "p_value": p_value, "alpha_corrected": round(alpha, 5),
            "flagged": bool(ratio is not None and p_value is not None and ratio < RATIO_THRESHOLD and p_value < alpha),
        })
    return sorted(out, key=lambda x: x["rate"])


def pick_reference(rows: list[dict[str, Any]], count_key: str, rate_key: str, name: Optional[str]) -> tuple[Optional[dict[str, Any]], str]:
    """Devuelve (fila de referencia, origen). Sin grupo declarado, la referencia es el de mayor tasa (como la regla de los cuatro quintos)."""
    usable = [r for r in rows if r[count_key] >= MIN_GROUP_SIZE]
    if name:
        match = [r for r in usable if r["group"] == str(name).strip()]
        return (match[0], "declarado") if match else (None, "declarado_no_usable")
    return (max(usable, key=lambda r: r[rate_key]), "mayor_tasa") if usable else (None, "mayor_tasa")


def comparisons_block(rows: list[dict[str, Any]], count_key: str, hit_key: str, rate_key: str, reference_group: Optional[str]) -> dict[str, Any]:
    ref, origin = pick_reference(rows, count_key, rate_key, reference_group)
    if ref is None:
        return {"reference_origin": origin, "reference_group": reference_group, "comparisons": [],
                "note": f"el grupo de referencia declarado ({reference_group!r}) no existe o tiene menos de {MIN_GROUP_SIZE} casos; se muestra solo el resultado entre extremos."}
    return {"reference_origin": origin, "reference_group": ref["group"], "reference_rate": round(ref[rate_key], 4),
            "comparisons": compare_each_group(rows, count_key, hit_key, rate_key, ref)}


def check_disparity(
    df: pd.DataFrame, target_column: str, sensitive_attribute: str, favorable_outcome: Any, reference_group: Optional[str] = None
) -> Finding:
    for column in (target_column, sensitive_attribute):
        if column not in df.columns:
            return inconclusive(f"la columna declarada '{column}' no existe en el dataset.")

    total = len(df)
    data = df[[target_column, sensitive_attribute]]
    missing_target = int(data[target_column].isna().sum())
    missing_sensitive = int(data[sensitive_attribute].isna().sum())
    data = data.dropna().reset_index(drop=True)
    if data.empty:
        return inconclusive("no quedan filas con la variable objetivo y el atributo protegido presentes.")

    favorable = _favorable_mask(data[target_column], favorable_outcome)
    if not favorable.any():
        return inconclusive(
            f"el valor favorable declarado ({favorable_outcome!r}) no aparece en la columna '{target_column}' "
            "(¿error de escritura?). No se adivina otro valor.",
            valores_de_y=sorted({str(v).strip() for v in data[target_column].unique()})[:10],
        )
    if favorable.all():
        return inconclusive(f"todas las filas tienen el resultado favorable ({favorable_outcome!r}): no hay variación que comparar.")

    groups = data[sensitive_attribute].map(lambda v: str(v).strip())
    unknown = groups.str.lower().isin(UNKNOWN_GROUP_TOKENS)  # «Unknown», «?»… son códigos de dato ausente, no un grupo de personas
    unknown_names = sorted(groups[unknown].unique())
    rows_unknown = int(unknown.sum())
    data, favorable, groups = data[~unknown].reset_index(drop=True), favorable[~unknown].reset_index(drop=True), groups[~unknown].reset_index(drop=True)
    if data.empty:
        return inconclusive("todas las filas tienen el atributo protegido como desconocido.")
    outcome = favorable.astype(int)
    rates = MetricFrame(metrics=selection_rate, y_true=outcome, y_pred=outcome, sensitive_features=groups).by_group
    rows = []
    for name, mask in groups.groupby(groups).groups.items():
        n = len(mask)
        k = int(outcome.loc[mask].sum())
        rows.append({"group": name, "n": n, "favorable": k, "rate": float(rates[name]), "usable": n >= MIN_GROUP_SIZE})
    rows.sort(key=lambda r: -r["n"])
    usable = [r for r in rows if r["usable"]]
    excluded = [{"group": r["group"], "n": r["n"]} for r in rows if not r["usable"]]
    base = {
        "rows_total": total, "rows_used": len(data), "rows_dropped_missing_target": missing_target,
        "rows_dropped_missing_sensitive": missing_sensitive, "rows_dropped_unknown_group": rows_unknown, "groups": rows, "groups_excluded_too_small": excluded,
    }
    if len(usable) < 2:
        return inconclusive(
            f"hay menos de 2 grupos con al menos {MIN_GROUP_SIZE} casos en '{sensitive_attribute}'; con menos casos las tasas son inestables.",
            **base,
        )

    low = min(usable, key=lambda r: r["rate"])
    high = max(usable, key=lambda r: r["rate"])
    comparable = groups.isin([r["group"] for r in usable])
    parity_args = dict(y_true=outcome[comparable], y_pred=outcome[comparable], sensitive_features=groups[comparable])
    ratio = float(demographic_parity_ratio(**parity_args))  # Fairlearn: tasa mínima / tasa máxima entre grupos comparables
    difference = float(demographic_parity_difference(**parity_args))
    ratio_ci: Optional[list[float]] = None
    if low["favorable"] > 0:  # intervalo de Katz (log de la razón de tasas)
        se = math.sqrt(1 / low["favorable"] - 1 / low["n"] + 1 / high["favorable"] - 1 / high["n"])
        ratio_ci = [round(math.exp(math.log(ratio) - 1.96 * se), 4), round(math.exp(math.log(ratio) + 1.96 * se), 4)]

    table = [[r["favorable"], r["n"] - r["favorable"]] for r in usable]
    n_used = sum(r["n"] for r in usable)
    if sum(r[0] for r in table) == 0 or sum(r[1] for r in table) == 0:
        return inconclusive("entre los grupos comparables no hay variación en el resultado (todos favorables o ninguno).", **base)
    chi2, p_chi2, dof, expected = stats.chi2_contingency(table, correction=False)
    if len(usable) == 2 and expected.min() < MIN_EXPECTED_COUNT:
        test_name, statistic, p_value = "Fisher exacta", None, float(stats.fisher_exact(table)[1])
    else:
        test_name, statistic, p_value = "chi-cuadrado de independencia", float(chi2), float(p_chi2)
    assumptions = chi2_assumptions(expected)
    unreliable = len(usable) > 2 and not assumptions["ok"]  # con 2 grupos, Fisher cubre el caso; con más, no hay prueba exacta aquí
    cramers_v = math.sqrt(chi2 / n_used)  # tablas k x 2: min(k, 2) - 1 = 1

    measurements = {
        **base, "group_lowest_rate": low["group"], "group_highest_rate": high["group"],
        "rate_lowest": round(low["rate"], 4), "rate_highest": round(high["rate"], 4),
        "ratio_lowest_over_highest": round(ratio, 4), "ratio_ci95": ratio_ci,
        "difference_highest_minus_lowest": round(difference, 4),
        "test": {"name": test_name, "statistic": statistic, "p_value": p_value, "dof": int(dof), "assumptions": assumptions, "reliable": not unreliable},
        "effect_size_cramers_v": round(cramers_v, 4), **comparisons_block(usable, "n", "favorable", "rate", reference_group), "computed_with": f"fairlearn {fairlearn.__version__}",
    }
    significant = p_value < ALPHA
    description = (
        f"«{low['group']}» recibe el resultado favorable en {_pct(low['rate'])} de los casos y «{high['group']}» en "
        f"{_pct(high['rate'])}; la razón entre ambos es {_num(ratio)}"
    )
    limits = list(_LIMITS)
    if excluded:
        limits.append(f"Se excluyeron grupos con menos de {MIN_GROUP_SIZE} casos: {', '.join(e['group'] for e in excluded)}.")
    if len(usable) > 2:
        limits.append("Con más de 2 grupos, el veredicto compara el de menor tasa con el de mayor; además se muestra cada grupo frente a un grupo de referencia (el de mayor tasa, o el que declare quien audita). Los pares se marcan con α corregido por Bonferroni (Kim, 2017).")
    if rows_unknown:
        limits.append(f"Se excluyeron {rows_unknown} filas cuyo atributo protegido figura como desconocido ({', '.join(unknown_names)}): es un código de dato ausente, no un grupo de personas.")
    if missing_target or missing_sensitive:
        limits.append(f"Se descartaron filas con valores ausentes (Y: {missing_target}, atributo protegido: {missing_sensitive}).")

    if ratio >= RATIO_THRESHOLD:
        status, reason = FindingStatus.NOT_SUPPORTED, None
        summary = (
            f"No se observa una disparidad por debajo del umbral convencional. {description} (umbral {_num(RATIO_THRESHOLD, 1)})."
            + (f" La diferencia sí es estadísticamente significativa (p {_p(p_value)}) pero pequeña." if significant else "")
        )
    elif unreliable:
        status = FindingStatus.INCONCLUSIVE
        reason = (f"la razón está por debajo del umbral, pero la aproximación chi-cuadrado no es fiable con esta tabla ({_pct(assumptions['share_cells_below_5'])} de las celdas con frecuencia "
                  f"esperada < 5; mínimo {_num(assumptions['min_expected'])}; Kim, 2017 pide ≤ 20 % y ninguna < 1). Compara los grupos de a dos.")
        summary = f"No concluyente. {description}, por debajo de {_num(RATIO_THRESHOLD, 1)}, pero {reason}"
    elif significant:
        status, reason = FindingStatus.SUPPORTED, None
        summary = (
            f"Se observa una disparidad. {description}, por debajo de {_num(RATIO_THRESHOLD, 1)} (convención), y la diferencia "
            f"es estadísticamente significativa (p {_p(p_value)}). Es un indicio compatible con la hipótesis de sesgo histórico, "
            "no una prueba de discriminación."
        )
    else:
        status = FindingStatus.INCONCLUSIVE
        reason = "la razón está por debajo del umbral, pero la diferencia es compatible con el azar con tan pocos casos."
        summary = f"No concluyente. {description}, por debajo de {_num(RATIO_THRESHOLD, 1)}, pero con estos casos la diferencia podría ser azar (p {_p(p_value)})."

    return Finding(
        agent=AGENT, bias_type=BiasType.HISTORICAL, status=status, reason=reason, summary=summary,
        measurements=measurements, thresholds=_thresholds(), limits=limits,
    )
