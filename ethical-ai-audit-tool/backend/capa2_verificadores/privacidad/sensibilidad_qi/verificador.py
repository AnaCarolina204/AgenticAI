"""Sensibilidad a los cuasi-identificadores (módulo OPCIONAL de la dimensión «Privacidad diferencial y anonimización»).

Pregunta que responde: ¿el riesgo de reidentificación se concentra en un solo cuasi-identificador de los declarados? Recalcula k quitando uno por vez.

Por qué existe: el k-anonimato depende de qué columnas se consideran cuasi-identificadores, y las declara quien audita. El dictamen WP216 del Grupo del Artículo 29 (2014, §3.2.1.2)
señala como error frecuente «subir k reduciendo los cuasi-identificadores». Este módulo no puede detectar los que NO se declararon (eso solo lo sabe quien conoce al atacante),
pero muestra cuánto pesa cada uno de los declarados. Quitar columnas solo puede subir k (las clases se fusionan).

No agrega umbrales: usa el k de quien audita (NIST SP 800-188). El cálculo está en `nucleo/herramientas/calculo_privacidad.py`.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from ....esquemas.contexto import DIM_PRIVACY
from ....esquemas.hallazgos import Finding, FindingStatus
from ....nucleo.herramientas.calculo_privacidad import qi_sensitivity_profile

AGENT = "QI_SENSITIVITY_AGENT"

_LIMITS = [
    "Solo mide los cuasi-identificadores que declaraste: no puede detectar los que falten. Si falta alguno que un atacante pueda conocer, el riesgo real es mayor. El dictamen WP216 (Grupo del Artículo 29, 2014) señala como error frecuente subir k reduciendo los cuasi-identificadores.",
    "Quitar una columna solo puede subir k (las clases de equivalencia se fusionan): este análisis muestra dónde se concentra el riesgo declarado, no cuánto riesgo hay fuera de lo declarado.",
    "Mide la unicidad en ESTA muestra, no en la población (Dankar et al., 2012: estimarla en la población no tiene un método único).",
    "El umbral k lo fija quien custodia los datos (NIST SP 800-188); aquí es el mismo del verificador de reidentificación.",
]


def _pct(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + " %"


def _thresholds(k_threshold: int) -> dict[str, Any]:
    return {"k_min": k_threshold, "nota": "el mismo k del verificador de reidentificación (declarado por quien audita; por defecto 5)"}


def inconclusive(reason: str, k_threshold: int = 5, **measurements: Any) -> Finding:
    return Finding(
        agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.INCONCLUSIVE, reason=reason,
        summary=f"No se pudo evaluar la sensibilidad a los cuasi-identificadores: {reason}", measurements=measurements,
        thresholds=_thresholds(k_threshold), limits=list(_LIMITS),
    )


def check_qi_sensitivity(df: pd.DataFrame, quasi_identifiers: list[str], k_threshold: int) -> Finding:
    qis = [c for c in dict.fromkeys(quasi_identifiers) if c]
    absent = [c for c in qis if c not in df.columns]
    if absent:
        return inconclusive(f"los cuasi-identificadores declarados no existen en el dataset: {absent}.", k_threshold)
    if len(qis) < 2:
        return inconclusive("hace falta declarar al menos dos cuasi-identificadores (`quasi_identifiers`): con uno solo no hay nada que quitar. No se eligen columnas por cuenta propia.", k_threshold,
                            quasi_identifiers=qis)
    if df.empty:
        return inconclusive("el dataset no tiene filas.", k_threshold)

    profile = qi_sensitivity_profile(df, qis, k_threshold)
    base, rows = profile["baseline"], profile["leave_one_out"]
    k = base["k"]
    drivers = [r["removed"] for r in rows if r["reaches_threshold"]] if k < k_threshold else []
    most = max(rows, key=lambda r: r["k"])
    measurements = {
        "quasi_identifiers": qis, "baseline_k": k, "baseline_share_unique": base["share_unique"], "leave_one_out": rows,
        "single_column_drivers": drivers, "most_influential_column": most["removed"], "k_without_most_influential": most["k"],
    }
    detail = "; ".join(f"sin «{r['removed']}» k = {r['k']}" for r in rows)
    if k >= k_threshold:
        status = FindingStatus.NOT_SUPPORTED
        summary = (f"Con los cuasi-identificadores declarados ({', '.join(qis)}) k = {k}, que ya cumple k ≥ {k_threshold}. Quitar columnas solo puede subir k, "
                   f"así que no hay sensibilidad que mostrar con este umbral ({detail}).")
    elif drivers:
        status = FindingStatus.SUPPORTED
        names = ", ".join(f"«{d}»" for d in drivers)
        summary = (f"El riesgo de reidentificación se concentra en {names}: con los cuasi-identificadores declarados ({', '.join(qis)}) k = {k} (menor que {k_threshold}, "
                   f"con {_pct(base['share_unique'])} de registros únicos), pero sin {names} se alcanza k ≥ {k_threshold} ({detail}). "
                   "Quitar o generalizar esas columnas es lo que más baja el riesgo; recuerda que solo se midieron las columnas declaradas.")
    else:
        status = FindingStatus.NOT_SUPPORTED
        summary = (f"Con los cuasi-identificadores declarados ({', '.join(qis)}) k = {k} (menor que {k_threshold}), y quitando cualquiera de ellos por separado sigue sin cumplirse "
                   f"({detail}): el riesgo no depende de una sola columna.")
    return Finding(agent=AGENT, dimension=DIM_PRIVACY, status=status, summary=summary, measurements=measurements, thresholds=_thresholds(k_threshold), limits=list(_LIMITS))
