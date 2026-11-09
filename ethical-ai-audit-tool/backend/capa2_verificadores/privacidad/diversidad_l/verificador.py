"""Diversidad-l (módulo OPCIONAL de la dimensión «Privacidad diferencial y anonimización»): ¿hay grupos de registros que comparten el mismo valor de un atributo sensible?

Es el «ataque de homogeneidad» de Machanavajjhala et al. (2007, §1.1): un conjunto k-anónimo puede revelar el atributo sensible de una persona, sin identificarla, si todos los de su grupo
lo comparten (Observación 1: «el k-anonimato puede crear grupos que filtran información por falta de diversidad en el atributo sensible»). El dictamen WP216 (Grupo del Artículo 29,
2014, §3.2.1 y §3.2.2) dice lo mismo: el k-anonimato no previene ninguna inferencia, y la ℓ-diversidad exige al menos ℓ valores distintos por clase.

Qué se mide por cada clase de equivalencia: los valores distintos del atributo sensible y la ℓ efectiva por entropía (definición 4.1: exp(H) ≥ ℓ). El VEREDICTO usa los valores distintos
en las clases de dos o más registros (la condición del principio de ℓ-diversidad); la entropía se informa porque contar valores distintos es necesario pero no suficiente: un grupo con
99 % de un valor y 1 % de otro tiene dos valores distintos y casi ninguna diversidad (Machanavajjhala et al., 2007; WP216, §3.2.2).

El atributo sensible lo declara quien audita (`privacy_sensitive_attribute`): no es el atributo protegido de los sesgos. No se elige por cuenta propia.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from ....esquemas.contexto import DIM_PRIVACY
from ....esquemas.hallazgos import Finding, FindingStatus
from ....nucleo.herramientas.calculo_privacidad import diversity_profile

AGENT = "L_DIVERSITY_AGENT"
CONTINUOUS_DISTINCT_LIMIT = 20  # criterio de la autora: más valores distintos que esto en una columna numérica se trata como continua

_LIMITS = [
    "El atributo sensible lo declara quien audita; el sistema no sabe cuál es sensible. No es el atributo protegido de los sesgos.",
    "Contar valores distintos es una condición necesaria, no suficiente (Machanavajjhala et al., 2007): una clase con valores muy desiguales sigue filtrando información de forma probabilística (WP216, §3.2.2). Por eso se informa también la ℓ por entropía.",
    "Solo trata UN atributo sensible categórico. Los atributos sensibles continuos y los casos con varios atributos sensibles quedan fuera (Machanavajjhala et al., 2007, conclusiones).",
    "No evalúa el conocimiento previo del atacante (el ataque por conocimiento de fondo de Machanavajjhala et al. no se puede medir con un archivo).",
    "Los grupos de un solo registro tienen un único valor por construcción: eso ya lo mide el k-anonimato y aquí solo se cuentan aparte.",
    "ℓ = 2 es el mínimo que define el principio de ℓ-diversidad («ℓ ≥ 2», Machanavajjhala et al., 2007); un ℓ mayor es decisión de quien custodia los datos.",
]


def _pct(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + " %"


def _num(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def _thresholds(ell: int) -> dict[str, Any]:
    declared = " (declarado por quien audita)" if ell != 2 else ""
    return {"l_min": ell, "nota": f"ℓ ≥ {ell}{declared}; ℓ = 2 es el mínimo del principio de ℓ-diversidad", "continuous_distinct_limit": CONTINUOUS_DISTINCT_LIMIT}


def inconclusive(reason: str, ell: int = 2, **measurements: Any) -> Finding:
    return Finding(
        agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.INCONCLUSIVE, reason=reason,
        summary=f"No se pudo evaluar la diversidad del atributo sensible: {reason}", measurements=measurements, thresholds=_thresholds(ell), limits=list(_LIMITS),
    )


def check_l_diversity(df: pd.DataFrame, quasi_identifiers: list[str], sensitive: str, ell: int = 2) -> Finding:
    qis = [c for c in dict.fromkeys(quasi_identifiers) if c]
    sensitive = (sensitive or "").strip()
    if not qis:
        return inconclusive("no se declararon cuasi-identificadores (`quasi_identifiers`): sin ellos no hay grupos de registros. No se eligen columnas por cuenta propia.", ell)
    if not sensitive:
        return inconclusive("no se declaró el atributo sensible (`privacy_sensitive_attribute`): la columna cuyo valor no debería poder deducirse. No es el atributo protegido de los sesgos y no se elige por cuenta propia.", ell)
    absent = [c for c in (*qis, sensitive) if c not in df.columns]
    if absent:
        return inconclusive(f"las columnas declaradas no existen en el dataset: {absent}.", ell)
    if sensitive in qis:
        return inconclusive(f"«{sensitive}» está declarada a la vez como cuasi-identificador y como atributo sensible: tienen que ser columnas distintas.", ell)
    if df.empty:
        return inconclusive("el dataset no tiene filas.", ell)
    column = df[sensitive]
    if pd.api.types.is_numeric_dtype(column) and not pd.api.types.is_bool_dtype(column) and column.nunique(dropna=True) > CONTINUOUS_DISTINCT_LIMIT:
        return inconclusive(f"«{sensitive}» es numérica con {column.nunique(dropna=True)} valores distintos (más de {CONTINUOUS_DISTINCT_LIMIT}): se trata como continua y la diversidad-l no la cubre "
                            "(Machanavajjhala et al., 2007, dejan los atributos sensibles continuos como trabajo futuro).", ell, quasi_identifiers=qis, privacy_sensitive_attribute=sensitive)

    p = diversity_profile(df, qis, sensitive, ell)
    measurements = {"quasi_identifiers": qis, "privacy_sensitive_attribute": sensitive, **p}
    if p["classes_with_two_or_more_records"] == 0:
        return inconclusive(f"todos los grupos tienen un solo registro con los cuasi-identificadores {', '.join(qis)}: no hay grupos donde medir diversidad. Eso lo mide el k-anonimato (k = 1).", ell, **measurements)

    single = f" Otro {_pct(p['share_in_single_record_classes'])} de los registros están solos en su grupo (eso lo mide el k-anonimato)." if p["records_in_single_record_classes"] else ""
    me = p["min_entropy_l_in_classes_meeting_distinct_l"]
    entropy = (f" Entre los grupos que sí tienen al menos {ell} valores distintos, la ℓ efectiva por entropía baja hasta {_num(me)}: "
               "cuanto más desiguales los valores, más información filtra el grupo de forma probabilística." if me is not None else "")
    if p["records_in_classes_below_l"] > 0:
        status = FindingStatus.SUPPORTED
        if ell == 2:  # con ℓ = 2, «menos de 2 valores distintos» es lo mismo que «todos comparten el mismo valor»
            summary = (f"Hay grupos que revelan el atributo sensible: con los cuasi-identificadores {', '.join(qis)}, {_pct(p['share_in_homogeneous_classes'])} de los registros están en grupos de dos o más "
                       f"registros donde todos comparten el mismo valor de «{sensitive}» (ataque de homogeneidad: se revela sin identificar a la persona).{single}{entropy}")
        else:
            homog = (f" {_pct(p['share_in_homogeneous_classes'])} están en grupos donde todos comparten el mismo valor (ataque de homogeneidad)." if p["records_in_homogeneous_classes"] else "")
            summary = (f"Hay grupos que revelan el atributo sensible: con los cuasi-identificadores {', '.join(qis)}, {_pct(p['share_in_classes_below_l'])} de los registros están en grupos de "
                       f"dos o más registros con menos de {ell} valores distintos de «{sensitive}».{homog}{single}{entropy}")
    else:
        status = FindingStatus.NOT_SUPPORTED
        summary = (f"Todos los grupos de dos o más registros tienen al menos {ell} valores distintos de «{sensitive}» (mínimo {p['min_distinct_values_in_classes_with_two_or_more']}) "
                   f"con los cuasi-identificadores {', '.join(qis)}.{single}{entropy} Cumplir ℓ ≥ {ell} no garantiza que el atributo no pueda deducirse con conocimiento previo.")
    return Finding(agent=AGENT, dimension=DIM_PRIVACY, status=status, summary=summary, measurements=measurements, thresholds=_thresholds(ell), limits=list(_LIMITS))
