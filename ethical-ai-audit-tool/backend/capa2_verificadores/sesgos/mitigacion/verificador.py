"""Agente de mitigación (módulo OPCIONAL de la dimensión «Detección y mitigación de sesgos»): si hay una brecha, propone reponderar.

Alcance limitado y declarado: solo la familia de PRE-PROCESAMIENTO, y de ella una técnica (reponderación por grupo y resultado). No cambia
los datos, no entrena ningún modelo y no mide cuánto mejora la equidad de un modelo. Las otras dos familias (durante el entrenamiento y
después de él, Bellamy et al., 2018, §8.2) necesitan un modelo y no se implementan.

No decide por su cuenta si hay brecha: usa el hallazgo del agente de disparidad (mismo umbral, misma medición, mismos grupos), de modo que
las dos cifras no pueden contradecirse. El cálculo está en `nucleo/herramientas/calculo_mitigacion.py`.
"""
from __future__ import annotations

from typing import Any, Optional

import pandas as pd

from ....esquemas.contexto import BiasType
from ....esquemas.hallazgos import Finding, FindingStatus
from ....nucleo.herramientas.calculo_mitigacion import reweighing_from_counts
from ..disparidad_tasas.verificador import MIN_GROUP_SIZE, RATIO_THRESHOLD, check_disparity

AGENT = "MITIGATION_AGENT"

_LIMITS = [
    "Reponderar no cambia tus datos ni entrena ningún modelo: entrega pesos para usar al entrenar (por ejemplo, como peso de cada registro). Aquí NO se mide cuánto mejora la equidad del modelo resultante.",
    "Con estos pesos las tasas ponderadas quedan iguales por construcción; eso no prueba que un modelo entrenado con ellos sea justo, y su efecto hay que medirlo con ese modelo.",
    "Solo trata un atributo protegido y un resultado binario. No corrige variables proxy ni errores de medición de Y (sesgo de encuadre).",
    "Los pesos grandes reducen el tamaño efectivo de la muestra (más varianza); por eso se informa el rango de pesos y el tamaño efectivo.",
    "Es una de las tres familias de mitigación (pre-procesamiento, durante el entrenamiento, post-procesamiento; Bellamy et al., 2018): las otras dos necesitan un modelo y no se implementan.",
    "La brecha puede tener explicaciones legítimas (ver la disparidad condicionada por los factores que declaraste): corregirla o no es una decisión de quien audita.",
]


def _pct(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + " %"


def _num(x: float, digits: int = 2) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


def _thresholds() -> dict[str, Any]:
    return {"ratio": RATIO_THRESHOLD, "min_group_size": MIN_GROUP_SIZE, "nota": "convenciones; los mismos del agente de disparidad"}


def inconclusive(reason: str, **measurements: Any) -> Finding:
    return Finding(
        agent=AGENT, bias_type=BiasType.HISTORICAL, status=FindingStatus.INCONCLUSIVE, reason=reason,
        summary=f"No se pudo evaluar si hace falta mitigar: {reason}", measurements=measurements, thresholds=_thresholds(), limits=list(_LIMITS),
    )


def check_mitigation(
    df: pd.DataFrame, target_column: str, sensitive_attribute: str, favorable_outcome: Any, reference_group: Optional[str] = None,
    conditional_status: Optional[str] = None,
) -> Finding:
    """`conditional_status`: estado del hallazgo de disparidad condicionada (NOT_SUPPORTED = la brecha desaparece al controlar por los factores legítimos declarados), si lo hubo."""
    disparity = check_disparity(df, target_column, sensitive_attribute, favorable_outcome, reference_group)
    if disparity.status == FindingStatus.INCONCLUSIVE:
        return inconclusive(f"la disparidad que se querría mitigar no se pudo medir ({disparity.reason})")
    measured = disparity.measurements
    disparity_summary = {
        "ratio_lowest_over_highest": measured["ratio_lowest_over_highest"], "group_lowest_rate": measured["group_lowest_rate"],
        "group_highest_rate": measured["group_highest_rate"], "rate_lowest": measured["rate_lowest"], "rate_highest": measured["rate_highest"],
    }
    if disparity.status == FindingStatus.NOT_SUPPORTED:
        return Finding(
            agent=AGENT, bias_type=BiasType.HISTORICAL, status=FindingStatus.NOT_SUPPORTED,
            summary=(f"No se propone mitigación: la razón entre la menor y la mayor tasa favorable es {_num(measured['ratio_lowest_over_highest'])}, "
                     f"no está por debajo del umbral convencional ({_num(RATIO_THRESHOLD, 1)})."),
            measurements={"disparity": disparity_summary}, thresholds=_thresholds(), limits=list(_LIMITS),
        )

    plan = reweighing_from_counts(measured["groups"])
    low, high = measured["group_lowest_rate"], measured["group_highest_rate"]
    if not plan["equalizable"]:
        empty = [r["group"] for r in plan["groups"] if r["weight_favorable"] is None or r["weight_unfavorable"] is None]
        return Finding(
            agent=AGENT, bias_type=BiasType.HISTORICAL, status=FindingStatus.INCONCLUSIVE,
            reason=f"hay grupos sin registros con resultado favorable o sin registros con el desfavorable ({', '.join(map(str, empty))}): no existe un peso que iguale sus tasas.",
            summary="No concluyente: hay una brecha, pero la reponderación no puede igualar las tasas de algún grupo (le falta uno de los dos resultados).",
            measurements={"disparity": disparity_summary, "reweighing": plan}, thresholds=_thresholds(), limits=list(_LIMITS),
        )
    limits = list(_LIMITS)
    small = [str(r["group"]) for r in plan["groups"] if not r["usable"]]
    if small:
        limits.append(f"Los grupos con menos de {MIN_GROUP_SIZE} registros ({', '.join(small)}) quedan en el cálculo, pero sus pesos son inestables: no los uses sin revisarlos.")
    explained = conditional_status == "NOT_SUPPORTED"
    if explained:
        limits.insert(0, "La brecha desaparece al controlar por los factores legítimos que declaraste: reponderar la eliminaría también, y si alguno de esos factores es a su vez consecuencia de la discriminación (paradoja de Simpson), corregirla puede ocultar el problema.")
    summary = (
        f"Hay una brecha ({_pct(measured['rate_lowest'])} en «{low}» frente a {_pct(measured['rate_highest'])} en «{high}») y se puede proponer reponderar los registros "
        f"por grupo y resultado antes de entrenar. Con esos pesos la tasa favorable de todos los grupos queda en {_pct(plan['overall_rate'])} (la global). "
        f"Los pesos van de {_num(plan['min_weight'])} a {_num(plan['max_weight'])} y el tamaño efectivo de la muestra queda en {_pct(plan['effective_n_share'])} del original. "
        "Es una propuesta: no se aplica ni se mide su efecto en un modelo."
    )
    if explained:
        summary = ("Atención: la brecha desaparece al controlar por los factores legítimos que declaraste, así que quizá no sea algo que corregir. " + summary)
    return Finding(
        agent=AGENT, bias_type=BiasType.HISTORICAL, status=FindingStatus.SUPPORTED, summary=summary,
        measurements={"method": "reweighing", "disparity": disparity_summary, "reweighing": plan, "conditional_disparity_status": conditional_status, "explained_by_legitimate_factors": explained}, thresholds=_thresholds(), limits=limits,
    )
