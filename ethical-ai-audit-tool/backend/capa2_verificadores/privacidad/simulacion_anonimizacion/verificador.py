"""Simulación de anonimización (módulo OPCIONAL de la dimensión «Privacidad diferencial y anonimización»).

Pregunta que responde: si hay riesgo de reidentificación (k menor que el umbral), ¿qué k se alcanzaría y a qué costo? Calcula tres escenarios SIN modificar los datos:
  · suprimir los registros de las clases menores que k;
  · generalizar las columnas numéricas en rangos;
  · generalizar y luego suprimir lo que aún no cumpla.
Generalización («reemplazar un valor por otro menos específico pero coherente») y supresión («no publicar un valor») son las dos operaciones de Sweeney (2002, «Achieving k-anonymity
privacy protection using generalization and suppression») y de NIST SP 800-188 para desidentificar.

Lo que NO es: Sweeney define la generalización con una jerarquía por atributo y mide la pérdida con la métrica Prec, que la necesita. Aquí no hay jerarquías: los rangos son de igual ancho
y su número es criterio de la autora (`generalization_bins`, por defecto 5). El costo se informa como registros suprimidos y valores distintos que quedan, no como Prec.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from ....esquemas.contexto import DIM_PRIVACY
from ....esquemas.hallazgos import Finding, FindingStatus
from ....nucleo.herramientas.calculo_privacidad import anonymization_scenarios

AGENT = "ANONYMIZATION_SIMULATION_AGENT"

_LIMITS = [
    "No cambia tus datos: calcula qué pasaría. Aplicar la supresión o la generalización, y verificar el resultado, queda a cargo de quien custodia los datos.",
    "La generalización de Sweeney (2002) usa una jerarquía por atributo y la métrica de precisión Prec la necesita; aquí no hay jerarquías. Los rangos son de igual ancho y su número es criterio de la autora; un agrupamiento con sentido (por ejemplo, edades por etapas de vida) puede perder menos información.",
    "El costo se mide solo como registros suprimidos y valores distintos que quedan: no mide cuánto pierde un modelo entrenado con los datos transformados.",
    "Suprimir las clases pequeñas puede quitar de forma desproporcionada a los grupos pequeños (que son los más fáciles de identificar). Conviene revisar con la dimensión de sesgos antes de aplicarlo; es una advertencia de la autora, sin fuente.",
    "Solo generaliza columnas numéricas con más valores distintos que el número de rangos; las categóricas no se agrupan porque no hay forma de hacerlo con sentido sin una jerarquía.",
    "Cumplir k ≥ umbral no garantiza que los datos no puedan cruzarse con otras fuentes ni protege del ataque de homogeneidad (ver el módulo de diversidad-l).",
]

_SCENARIO_NAMES = {
    "suppression_only": "suprimir los registros de las clases pequeñas",
    "generalization_only": "generalizar las columnas numéricas en rangos",
    "generalization_and_suppression": "generalizar y suprimir lo que aún no cumpla",
}


def _pct(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + " %"


def _thresholds(k_threshold: int, bins: int) -> dict[str, Any]:
    return {"k_min": k_threshold, "generalization_bins": bins,
            "nota": "k: el del verificador de reidentificación (declarado por quien audita; por defecto 5). Número de rangos: criterio de la autora, declarable."}


def inconclusive(reason: str, k_threshold: int = 5, bins: int = 5, **measurements: Any) -> Finding:
    return Finding(
        agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.INCONCLUSIVE, reason=reason,
        summary=f"No se pudo simular la anonimización: {reason}", measurements=measurements, thresholds=_thresholds(k_threshold, bins), limits=list(_LIMITS),
    )


def check_anonymization(df: pd.DataFrame, quasi_identifiers: list[str], k_threshold: int, bins: int) -> Finding:
    qis = [c for c in dict.fromkeys(quasi_identifiers) if c]
    if not qis:
        return inconclusive("no se declararon cuasi-identificadores (`quasi_identifiers`): sin ellos no hay k que mejorar. No se eligen columnas por cuenta propia.", k_threshold, bins)
    absent = [c for c in qis if c not in df.columns]
    if absent:
        return inconclusive(f"los cuasi-identificadores declarados no existen en el dataset: {absent}.", k_threshold, bins)
    if df.empty:
        return inconclusive("el dataset no tiene filas.", k_threshold, bins)

    result = anonymization_scenarios(df, qis, k_threshold, bins)
    sc, best = result["scenarios"], result["least_loss"]
    k = sc["baseline"]["k"]
    measurements = {"quasi_identifiers": qis, **result}
    if k >= k_threshold:
        return Finding(
            agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.NOT_SUPPORTED, measurements=measurements, thresholds=_thresholds(k_threshold, bins), limits=list(_LIMITS),
            summary=f"Con los cuasi-identificadores declarados ({', '.join(qis)}) k = {k}, que ya cumple k ≥ {k_threshold}: no hace falta anonimizar para ese umbral.",
        )
    sup, gen, both = sc["suppression_only"], sc["generalization_only"], sc["generalization_and_suppression"]
    gen_cols = [c for c, v in result["generalized_columns"].items() if v["generalized"]]
    parts = [f"suprimir las clases menores que {k_threshold} dejaría fuera {_pct(sup['share_suppressed'])} de los registros"
             + (f" (k = {sup['k_after']})" if sup["k_after"] is not None else " (no quedaría ninguno)")]
    if gen["applicable"]:
        parts.append(f"generalizar {', '.join(f'«{c}»' for c in gen_cols)} en {bins} rangos da k = {gen['k']}"
                     + (" sin suprimir nada" if gen["reaches_threshold"] else f" y todavía deja {_pct(gen['share_in_small_classes'])} en clases pequeñas")
                     + f"; generalizando y suprimiendo el resto se pierde {_pct(both['share_suppressed'])}")
    else:
        parts.append("no hay columnas numéricas que generalizar con los cuasi-identificadores declarados")
    recommendation = (f"La vía con menos pérdida es {_SCENARIO_NAMES[best['scenario']]} ({_pct(best['share_suppressed'])} de registros suprimidos). "
                      if best["share_suppressed"] < 1.0 else "Ninguna de las vías conserva registros con estos cuasi-identificadores y estos rangos. ")
    summary = (f"Con los cuasi-identificadores declarados ({', '.join(qis)}) k = {k}, menor que {k_threshold}. Simulación sin tocar los datos: " + "; ".join(parts) + ". "
               + recommendation + "Es una propuesta: no se aplicó a los datos.")
    return Finding(agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.SUPPORTED, summary=summary, measurements=measurements, thresholds=_thresholds(k_threshold, bins), limits=list(_LIMITS))
