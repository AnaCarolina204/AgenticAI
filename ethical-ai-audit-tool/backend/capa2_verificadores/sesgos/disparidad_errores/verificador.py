"""Agente de disparidad de errores: ¿la decisión registrada se equivoca por igual en todos los grupos?

Verifica, con los datos, un indicio del sesgo de MEDICIÓN/encuadre (Suresh y Guttag, §3.3: un sustituto medido de forma distinta
según el grupo produce tasas de error distintas) comparando la decisión registrada (Ŷ) con un resultado real declarado (Y):
  · tasa de verdaderos positivos por grupo  P(Ŷ=1 | A=a, Y=1)  (igualdad de oportunidades, Mehrabi et al., Def. 2),
  · tasa de falsos positivos por grupo      P(Ŷ=1 | A=a, Y=0)  (junto con la anterior: equalized odds, Def. 1).
Todo es cálculo determinista, sin LLM; las tasas las calcula Fairlearn y la inferencia SciPy. Los umbrales son CONVENCIONES o
criterios declarados en cada hallazgo. Una diferencia de errores NO prueba por qué ocurre.
"""
from __future__ import annotations

import math
from typing import Any, Optional

import fairlearn
import pandas as pd
from fairlearn.metrics import MetricFrame, false_positive_rate, true_positive_rate
from scipy import stats

from ....esquemas.contexto import BiasType
from ....esquemas.hallazgos import Finding, FindingStatus
from ..disparidad_tasas.verificador import chi2_assumptions, comparisons_block, ALPHA, MIN_EXPECTED_COUNT, MIN_GROUP_SIZE, RATIO_THRESHOLD, UNKNOWN_GROUP_TOKENS, _favorable_mask, _num, _p, _pct

AGENT = "ERROR_DISPARITY_AGENT"
PREVALENCE_GAP_NOTE = 0.05  # criterio del autor: diferencia de prevalencias a partir de la cual se muestra el aviso de Chouldechova
MISSING_GAP_SELECTIVE = 0.20  # criterio del autor: diferencia de faltantes del resultado real entre decisiones que sugiere etiquetas selectivas

_LIMITS = [
    "Compara la decisión registrada con el resultado real declarado; una diferencia de errores no prueba por qué ocurre (el sesgo de medición es una explicación posible, no la única).",
    f"El umbral de {RATIO_THRESHOLD:.1f} aplicado a las tasas de error es una extensión de la regla de los cuatro quintos (criterio del autor); las definiciones de Mehrabi piden igualdad, no umbral.",
    "Si el resultado real solo se observa para quienes recibieron la decisión favorable (etiquetas selectivas, Lakkaraju et al., 2017), las tasas están sesgadas y esta comprobación no es fiable.",
    "Hay que declarar qué valor del resultado real es el positivo; el sistema no lo adivina.",
    "El veredicto compara el grupo de menor tasa con el de mayor; además se muestra cada grupo frente a un grupo de referencia (el de mayor tasa, o el que declare quien audita). Los p de esos pares no están corregidos por comparaciones múltiples.",
]


def _thresholds() -> dict[str, Any]:
    return {"ratio": RATIO_THRESHOLD, "alpha": ALPHA, "min_group_size": MIN_GROUP_SIZE, "missing_gap_selective": MISSING_GAP_SELECTIVE, "prevalence_gap_note": PREVALENCE_GAP_NOTE, "nota": "convenciones y criterios del autor"}


def inconclusive(reason: str, **measurements: Any) -> Finding:
    return Finding(
        agent=AGENT, bias_type=BiasType.FRAMING, status=FindingStatus.INCONCLUSIVE, reason=reason,
        summary=f"No se pudo verificar la disparidad de errores entre grupos: {reason}", measurements=measurements,
        thresholds=_thresholds(), limits=list(_LIMITS),
    )


def _side(name: str, rows: list[dict[str, Any]], count_key: str, hit_key: str, rate_key: str, reference_group: Optional[str] = None) -> Optional[dict[str, Any]]:
    """Compara una tasa (TPR o FPR) entre los grupos con casos suficientes de la clase real correspondiente."""
    usable = [r for r in rows if r[count_key] >= MIN_GROUP_SIZE]
    if len(usable) < 2:
        return None
    low, high = min(usable, key=lambda r: r[rate_key]), max(usable, key=lambda r: r[rate_key])
    table = [[r[hit_key], r[count_key] - r[hit_key]] for r in usable]
    if sum(t[0] for t in table) == 0 or sum(t[1] for t in table) == 0 or high[rate_key] == 0:
        return {"name": name, "measurable": False, "reason": "sin variación en la decisión dentro de esta clase"}
    chi2, p_chi2, _, expected = stats.chi2_contingency(table, correction=False)
    if len(usable) == 2 and expected.min() < MIN_EXPECTED_COUNT:
        test, p_value = "Fisher exacta", float(stats.fisher_exact(table)[1])
    else:
        test, p_value = "chi-cuadrado de independencia", float(p_chi2)
    assumptions = chi2_assumptions(expected)
    reliable = not (len(usable) > 2 and not assumptions["ok"])
    ratio = low[rate_key] / high[rate_key]
    return {
        "name": name, "measurable": True, "group_lowest": low["group"], "group_highest": high["group"],
        "rate_lowest": round(low[rate_key], 4), "rate_highest": round(high[rate_key], 4), "ratio_lowest_over_highest": round(ratio, 4),
        "difference": round(high[rate_key] - low[rate_key], 4), "test": test, "p_value": p_value,
        "flagged": bool(reliable and p_value < ALPHA and ratio < RATIO_THRESHOLD), "groups_compared": len(usable),
        "test_reliable": reliable, "assumptions": assumptions,
        "groups_excluded": [r["group"] for r in rows if r[count_key] < MIN_GROUP_SIZE],
        **comparisons_block(rows, count_key, hit_key, rate_key, reference_group),
    }


def check_error_disparity(
    df: pd.DataFrame, decision_column: str, favorable_outcome: Any, ground_truth_column: str, ground_truth_positive: Any,
    sensitive_attribute: str, reference_group: Optional[str] = None,
) -> Finding:
    for column in (decision_column, ground_truth_column, sensitive_attribute):
        if column not in df.columns:
            return inconclusive(f"la columna declarada '{column}' no existe en el dataset.")
    if len({decision_column, ground_truth_column, sensitive_attribute}) < 3:
        return inconclusive("la decisión, el resultado real y el atributo protegido deben ser tres columnas distintas.")

    data = df[[decision_column, ground_truth_column, sensitive_attribute]].copy()
    total = len(data)
    data = data.dropna(subset=[decision_column, sensitive_attribute]).reset_index(drop=True)
    decision = _favorable_mask(data[decision_column], favorable_outcome)
    if not decision.any() or decision.all():
        return inconclusive(f"el valor favorable declarado ({favorable_outcome!r}) no aparece en '{decision_column}' o aparece en todas las filas.")

    gt_present = data[ground_truth_column].notna()
    missing_by_decision = {
        "favorable": round(float((~gt_present[decision]).mean()), 4), "no_favorable": round(float((~gt_present[~decision]).mean()), 4),
    }
    selective = abs(missing_by_decision["favorable"] - missing_by_decision["no_favorable"]) >= MISSING_GAP_SELECTIVE
    data, decision = data[gt_present].reset_index(drop=True), decision[gt_present].reset_index(drop=True)
    if data.empty:
        return inconclusive(f"'{ground_truth_column}' no tiene valores presentes.", ground_truth_missing_by_decision=missing_by_decision)
    truth = _favorable_mask(data[ground_truth_column], ground_truth_positive)
    if not truth.any() or truth.all():
        return inconclusive(
            f"el valor positivo declarado del resultado real ({ground_truth_positive!r}) no aparece en '{ground_truth_column}' o aparece en todas las filas. No se adivina otro valor.",
            ground_truth_missing_by_decision=missing_by_decision,
        )

    groups = data[sensitive_attribute].map(lambda v: str(v).strip())
    unknown = groups.str.lower().isin(UNKNOWN_GROUP_TOKENS)
    rows_unknown = int(unknown.sum())
    keep = ~unknown
    decision, truth, groups = decision[keep].reset_index(drop=True), truth[keep].reset_index(drop=True), groups[keep].reset_index(drop=True)
    if groups.empty:
        return inconclusive("todas las filas tienen el atributo protegido como desconocido.")

    y_pred, y_true = decision.astype(int), truth.astype(int)
    by_group = MetricFrame(
        metrics={"tpr": true_positive_rate, "fpr": false_positive_rate}, y_true=y_true, y_pred=y_pred, sensitive_features=groups,
    ).by_group
    rows = []
    for name in groups.unique():
        mask = groups == name
        positives, negatives = int((truth & mask).sum()), int((~truth & mask).sum())
        rows.append({
            "group": name, "n": int(mask.sum()), "real_positives": positives, "real_negatives": negatives,
            "true_positives": int((decision & truth & mask).sum()), "false_positives": int((decision & ~truth & mask).sum()),
            "tpr": float(by_group.loc[name, "tpr"]), "fpr": float(by_group.loc[name, "fpr"]),
            "prevalence": round(positives / int(mask.sum()), 4),
            "ppv": None if not int((decision & mask).sum()) else round(int((decision & truth & mask).sum()) / int((decision & mask).sum()), 4),
        })
    rows.sort(key=lambda r: -r["n"])

    tpr = _side("tpr", rows, "real_positives", "true_positives", "tpr", reference_group)
    fpr = _side("fpr", rows, "real_negatives", "false_positives", "fpr", reference_group)
    sides = [s for s in (tpr, fpr) if s and s.get("measurable")]
    base = {
        "rows_total": total, "rows_used": len(data), "rows_dropped_unknown_group": rows_unknown, "groups": rows,
        "ground_truth_missing_by_decision": missing_by_decision, "equal_opportunity": tpr, "false_positive_comparison": fpr,
        "computed_with": f"fairlearn {fairlearn.__version__}",
    }
    limits = list(_LIMITS)
    if selective:
        limits.append(
            f"El resultado real falta en {_pct(missing_by_decision['no_favorable'])} de las filas con decisión no favorable y en {_pct(missing_by_decision['favorable'])} de las favorables: "
            "es el patrón de etiquetas selectivas; trata los resultados con mucha cautela."
        )
    if rows_unknown:
        limits.append(f"Se excluyeron {rows_unknown} filas con el atributo protegido desconocido.")
    sized = [r for r in rows if r["real_positives"] >= MIN_GROUP_SIZE and r["real_negatives"] >= MIN_GROUP_SIZE]
    if len(sized) >= 2 and max(r["prevalence"] for r in sized) - min(r["prevalence"] for r in sized) >= PREVALENCE_GAP_NOTE:
        top, bottom = max(sized, key=lambda r: r["prevalence"]), min(sized, key=lambda r: r["prevalence"])
        limits.append(
            f"La proporción del resultado real positivo es distinta entre grupos ({_pct(top['prevalence'])} en «{top['group']}», {_pct(bottom['prevalence'])} en «{bottom['group']}»). "
            "En ese caso, una decisión con el mismo valor predictivo en todos los grupos no puede tener tasas de error iguales (Chouldechova, 2017, ec. 2.4): "
            "una diferencia de errores es esperable aunque la decisión sea «justa» en el sentido de calibración, y no debe leerse sola como prueba de sesgo de medición."
        )
    if not sides:
        return Finding(
            agent=AGENT, bias_type=BiasType.FRAMING, status=FindingStatus.INCONCLUSIVE,
            reason=f"ninguna de las dos tasas se puede comparar: hacen falta al menos 2 grupos con {MIN_GROUP_SIZE} casos o más de cada clase real.",
            summary="No se pudo verificar la disparidad de errores: los grupos tienen pocos casos de cada clase real.",
            measurements=base, thresholds=_thresholds(), limits=limits,
        )

    labels = {"tpr": "Entre quienes sí tenían el resultado real positivo, la decisión favorable llega", "fpr": "Entre quienes no lo tenían, la decisión favorable llega"}
    parts = [
        f"{labels[s['name']]} a «{s['group_lowest']}» en {_pct(s['rate_lowest'])} y a «{s['group_highest']}» en {_pct(s['rate_highest'])} "
        f"(razón {_num(s['ratio_lowest_over_highest'])}, p {_p(s['p_value'])})" for s in sides
    ]
    only = "" if len(sides) == 2 else " Solo se pudo comparar una de las dos tasas por falta de casos."
    if any(s["flagged"] for s in sides):
        status, reason = FindingStatus.SUPPORTED, None
        summary = "Se observa disparidad de errores. " + "; ".join(parts) + f". Compatible con un sustituto medido de forma distinta según el grupo, pero no lo prueba.{only}"
    elif any(s["ratio_lowest_over_highest"] < RATIO_THRESHOLD for s in sides):
        status = FindingStatus.INCONCLUSIVE
        reason = ("una razón está por debajo del umbral, pero la aproximación chi-cuadrado no es fiable con esta tabla (Kim, 2017: ≤ 20 % de celdas con frecuencia esperada < 5 y ninguna < 1); compara los grupos de a dos."
                  if any(not s["test_reliable"] for s in sides) else "una razón está por debajo del umbral, pero la diferencia es compatible con el azar con estos casos.")
        summary = "No concluyente. " + "; ".join(parts) + f". {reason[0].upper() + reason[1:]}{only}"
    else:
        status, reason = FindingStatus.NOT_SUPPORTED, None
        summary = "No se observa disparidad de errores por debajo del umbral convencional. " + "; ".join(parts) + f".{only}"
    return Finding(agent=AGENT, bias_type=BiasType.FRAMING, status=status, reason=reason, summary=summary, measurements=base, thresholds=_thresholds(), limits=limits)
