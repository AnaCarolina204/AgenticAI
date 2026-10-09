"""Traducción de cada hallazgo a lenguaje llano.

Principios (para que la herramienta sea EXPLICABLE, no solo correcta):
- Determinista y verificable: cada frase se arma con las cifras reales del hallazgo (`metric_value`,
  `reference_threshold`, `evidence`). No hay LLM: la misma auditoría produce siempre la misma explicación.
- Palabras simples: "de cada 100 personas" en vez de razones y p-valores; si un término técnico es
  inevitable se explica en la misma frase. El nombre técnico se conserva aparte (`technical_name`)
  para quien quiera verificar la cifra.
- Cinco preguntas por hallazgo: qué se revisó, qué se encontró, por qué importa, cómo se calculó y qué
  hacer. La herramienta diagnostica; lo que se hace con el diagnóstico lo decide una persona.
"""
from __future__ import annotations

from typing import Any, Callable

SEVERITY_LABELS = {
    "LOW": "Sin señales de alerta",
    "MEDIUM": "Conviene vigilarlo",
    "HIGH": "Problema que debe corregirse",
    "CRITICAL": "Problema grave",
}
SEVERITY_ICONS = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🟠", "CRITICAL": "🔴"}
DIMENSION_LABELS = {
    "FAIRNESS": "Equidad (trato justo entre grupos)",
    "PRIVACY": "Privacidad (datos personales)",
    "ACCOUNTABILITY": "Calidad y responsabilidad de los datos",
    "TRANSPARENCY": "Transparencia (se puede explicar y rastrear)",
}
LINEAGE_FIELD_NAMES = {
    "data_source": "de dónde vienen los datos",
    "collection_date": "cuándo se recogieron",
    "dataset_owner": "quién es responsable de los datos",
    "informed_consent": "si las personas dieron su consentimiento",
}
RULE_NAMES = {
    "disparate_impact_80_percent_rule": "un grupo recibe el resultado favorable mucho menos que otro",
    "sensitive_attribute_vif_proxy": "otras columnas delatan el grupo de la persona",
    "equalized_odds_difference": "el modelo acierta y se equivoca distinto según el grupo",
    "pii_zero_tolerance": "hay datos personales visibles",
    "k_anonymity_minimum": "se puede reconocer a personas combinando columnas",
    "duplicate_rows": "hay filas repetidas",
    "mixed_types": "hay columnas con tipos de dato mezclados",
    "infinite_values": "hay valores imposibles (infinitos)",
    "critical_nulls": "faltan datos en columnas importantes",
    "metadata_lineage": "no está documentado el origen de los datos",
    "global_vif": "hay columnas que repiten la misma información",
    "shap_concentration": "la decisión depende casi solo de una o dos columnas",
}


def _n(fraction: float) -> int:
    """Fracción 0-1 -> entero 0-100 (para 'X de cada 100')."""
    return int(round(float(fraction) * 100))


def _rules(names: list[str]) -> str:
    return "; ".join(RULE_NAMES.get(n, n) for n in names)


def _cols(columns: list[str], limit: int = 5) -> str:
    shown = ", ".join(f"«{c}»" for c in columns[:limit])
    return shown + (f" y {len(columns) - limit} más" if len(columns) > limit else "")


def _by_severity(risk: str, low: str, other: str) -> str:
    return low if risk == "LOW" else other


# --------------------------------------------------------------------------------------------------
# Equidad
# --------------------------------------------------------------------------------------------------

def _disparate_impact(f: dict[str, Any]) -> dict[str, str]:
    e, v, risk = f["evidence"], float(f["metric_value"]), f["risk_level"]
    p, u = e["privileged_group"], e["unprivileged_group"]
    found = (
        f"En el grupo «{p}», {_n(e['rate_privileged'])} de cada 100 personas recibió el resultado favorable "
        f"({e['favorable_outcome']}) en «{e['outcome_column']}»; en el grupo «{u}», {_n(e['rate_unprivileged'])} de cada 100. "
        f"Es decir, «{u}» recibe ese resultado el {_n(v)}% de las veces que lo recibe «{p}»."
    )
    if len(e.get("rates_by_group", {})) > 2:
        found += " Todos los grupos: " + ", ".join(f"{g}: {_n(r)}%" for g, r in e["rates_by_group"].items()) + "."
    if e.get("auto_groups"):
        found += " Se compararon automáticamente el grupo mejor tratado y el peor tratado."
    if v < 0.8:
        found += " La regla del 80% (usada en EE. UU. para detectar discriminación) pide que ningún grupo reciba el resultado favorable menos del 80% de las veces que el mejor tratado: aquí no se cumple."
    elif v > 1.25:
        found += " Aquí el grupo «" + str(u) + "» recibe el resultado favorable bastante MÁS que «" + str(p) + "», lo que también es un desequilibrio."
    else:
        found += " Está dentro de lo que la regla del 80% considera aceptable."
    found += (
        " Con este número de personas es muy poco probable que la diferencia sea casualidad."
        if e["chi2_p_value"] < 0.05
        else " Con este número de personas no se puede descartar que la diferencia sea casualidad."
    )
    return {
        "title": "¿Los distintos grupos reciben el resultado favorable en proporciones parecidas?",
        "what_we_found": found,
        "why_it_matters": "Si una decisión favorece sistemáticamente a un grupo, personas con las mismas condiciones reales pueden quedar excluidas solo por el grupo al que pertenecen.",
        "how_calculated": "Se dividió el porcentaje de resultados favorables del grupo con menos entre el del grupo con más, y se comprobó con una prueba estadística si la diferencia podría ser azar.",
        "what_to_do": _by_severity(risk, "No hace falta actuar por este hallazgo; conviene repetir la revisión si cambian los datos.",
                                   "Antes de usar estos datos para decidir, averiguar por qué existe la brecha: ¿refleja diferencias reales que importan para el objetivo, o decisiones pasadas injustas? Que un especialista revise el proceso que generó estas decisiones."),
    }


def _sensitive_vif(f: dict[str, Any]) -> dict[str, str]:
    e, v, thr, risk = f["evidence"], float(f["metric_value"]), float(f["reference_threshold"]), f["risk_level"]
    attr = e["sensitive_attribute"]
    found = (
        f"Se midió cuánta información sobre «{attr}» ya está contenida en las otras columnas ({_cols(e['feature_columns'])}). "
        f"El resultado es {v:.1f}; hasta {thr:.0f} se considera normal. "
        + _by_severity(risk, "No se ven columnas que funcionen como sustituto del grupo.",
                       "Esto indica que alguna de esas columnas puede estar «delatando» el grupo de la persona.")
    )
    return {
        "title": f"¿Otras columnas revelan el grupo («{attr}») aunque no se use directamente?",
        "what_we_found": found,
        "why_it_matters": "Aunque se quite una columna delicada (como género o etnia), otra puede actuar como sustituto (por ejemplo, el código postal) y producir la misma discriminación sin que se note.",
        "how_calculated": "Se calculó un indicador de redundancia estadística entre el atributo protegido y las demás columnas.",
        "what_to_do": _by_severity(risk, "No hace falta actuar.", "Identificar cuál columna es el sustituto y decidir con un especialista si debe quitarse o tratarse con cuidado."),
    }


def _equalized_odds(f: dict[str, Any]) -> dict[str, str]:
    e, v, thr, risk = f["evidence"], float(f["metric_value"]), float(f["reference_threshold"]), f["risk_level"]
    found = (
        f"Comparando la verdad («{e['true_outcome_column']}») con la decisión tomada («{e['predicted_outcome_column']}»), "
        f"la mayor diferencia entre grupos en aciertos o falsas alarmas es de {v * 100:.0f} puntos porcentuales "
        f"(se tolera hasta {thr * 100:.0f}). "
        + _by_severity(risk, "El sistema acierta y falla de forma parecida en todos los grupos.", "Hay grupos para los que el sistema se equivoca bastante más que para otros.")
    )
    return {
        "title": "¿El sistema acierta y se equivoca por igual en todos los grupos?",
        "what_we_found": found,
        "why_it_matters": "Un sistema puede acertar mucho «en promedio» y aun así fallar mucho más con un grupo concreto, por ejemplo rechazando a buenos candidatos de ese grupo.",
        "how_calculated": "Para cada grupo se calculó cuántas veces el sistema acierta cuando debía decir «sí» y cuántas veces dice «sí» cuando debía decir «no»; se tomó la mayor diferencia entre grupos.",
        "what_to_do": _by_severity(risk, "No hace falta actuar.", "Revisar con un especialista por qué el sistema falla más con ciertos grupos antes de usarlo."),
    }


def _prescription(label: str) -> Callable[[dict[str, Any]], dict[str, str]]:
    def build(f: dict[str, Any]) -> dict[str, str]:
        e, risk = f["evidence"], f["risk_level"]
        names = e.get("violations", [])
        total = e.get("checks_evaluated")
        of = f" de {total}" if total else ""
        found = (
            f"{len(names)}{of} controles de {label} no se cumplen: {_rules(names)}."
            if names else f"Se cumplen todos los controles de {label} que se pudieron evaluar."
        )
        return {
            "title": f"Resumen de {label}",
            "what_we_found": found,
            "why_it_matters": "Resume cuántos de los controles de esta área tienen problemas, para saber de un vistazo si hay que actuar.",
            "how_calculated": "Se cuentan los controles de esta área que superan su límite aceptable.",
            "what_to_do": _by_severity(risk, "No hace falta actuar.", "Se adjunta una receta técnica para quien implemente la corrección. La herramienta nunca modifica tus datos: lo decide y aplica una persona."),
        }
    return build


# --------------------------------------------------------------------------------------------------
# Privacidad
# --------------------------------------------------------------------------------------------------

def _pii(f: dict[str, Any]) -> dict[str, str]:
    e, risk = f["evidence"], f["risk_level"]
    found = (
        f"En {e['rows_with_pii']} de {e['rows_scanned']} filas ({_n(f['metric_value'])}%) se encontraron datos personales "
        f"(nombres, correos, teléfonos o documentos) en las columnas {_cols(e['text_columns'])}."
        if e["rows_with_pii"] else
        f"No se encontraron datos personales visibles en las columnas revisadas ({_cols(e['text_columns'])})."
    )
    return {
        "title": "¿Hay datos personales a la vista?",
        "what_we_found": found,
        "why_it_matters": "Mostrar o compartir datos que identifican directamente a las personas puede incumplir leyes de protección de datos (como el GDPR europeo) y exponerlas a daños.",
        "how_calculated": "Se escanearon las columnas de texto buscando nombres, correos, teléfonos y documentos de identidad.",
        "what_to_do": _by_severity(risk, "No hace falta actuar.", "Quitar o enmascarar esas columnas antes de analizar o compartir los datos."),
    }


def _k_anonymity(f: dict[str, Any]) -> dict[str, str]:
    e, k, risk = f["evidence"], int(f["metric_value"]), f["risk_level"]
    total = e["total_records"] or 1
    found = (
        f"Combinando {_cols(e['quasi_identifiers'])}, el grupo más pequeño de personas con los mismos valores tiene {k} persona"
        f"{'' if k == 1 else 's'} (lo recomendado es al menos {int(e['k_threshold'])}). "
        f"{e['violating_records']} de {e['total_records']} registros ({_n(e['violating_records'] / total)}%) están en grupos tan pequeños que alguien podría reconocerlos."
    )
    if k == 1:
        found += " Hay personas únicas: quien conozca esos datos de alguien podría encontrarlo en la tabla."
    return {
        "title": "¿Se puede reconocer a una persona combinando varias columnas?",
        "what_we_found": found,
        "why_it_matters": "Aunque no aparezca el nombre, la combinación de datos como edad, ciudad y género puede ser única y permitir identificar a una persona.",
        "how_calculated": "Se agruparon las filas por esas columnas y se contó cuántas personas hay en cada grupo.",
        "what_to_do": _by_severity(risk, "No hace falta actuar.", "Agrupar los valores (por ejemplo, rangos de edad en lugar de la edad exacta) o quitar alguna columna hasta que ningún grupo sea demasiado pequeño."),
    }


# --------------------------------------------------------------------------------------------------
# Calidad y responsabilidad
# --------------------------------------------------------------------------------------------------

def _completeness(f: dict[str, Any]) -> dict[str, str]:
    e, risk = f["evidence"], f["risk_level"]
    worst = float(e.get("worst_column_missing_rate", 1 - float(f["metric_value"])))
    missing = sorted(e.get("missing_rates", {}).items(), key=lambda kv: -kv[1])[:3]
    found = (
        "Los datos están completos: ninguna columna tiene huecos relevantes."
        if not missing else
        f"La columna con más datos faltantes tiene {_n(worst)}% de huecos (se tolera hasta 5%). "
        "Columnas con huecos: " + ", ".join(f"«{c}» ({_n(r)}%)" for c, r in missing) + "."
    )
    return {
        "title": "¿Faltan datos?",
        "what_we_found": found,
        "why_it_matters": "Si faltan datos de forma desigual, el análisis puede ignorar o tratar distinto a ciertas personas sin que nadie lo note.",
        "how_calculated": "Se contó, en cada columna, el porcentaje de celdas vacías y se tomó la peor.",
        "what_to_do": _by_severity(risk, "No hace falta actuar.", "Averiguar por qué faltan esos datos y decidir cómo completarlos o tratarlos antes de usarlos."),
    }


def _integrity(f: dict[str, Any]) -> dict[str, str]:
    e, risk = f["evidence"], f["risk_level"]
    n = e.get("duplicate_rows") or 0
    found = (
        f"Hay {n} filas repetidas ({_n(e['duplicate_rate'])}% de los datos)." if n
        else "No hay filas repetidas."
    )
    if e.get("problem_columns"):
        found += " Otras alertas de consistencia: " + "; ".join(e["problem_columns"]) + "."
    return {
        "title": "¿Hay filas repetidas o datos inconsistentes?",
        "what_we_found": found,
        "why_it_matters": "Las filas repetidas hacen que ciertos casos pesen más de lo que deberían en cualquier análisis.",
        "how_calculated": "Se contaron las filas idénticas y se buscaron tipos de dato mezclados o valores imposibles.",
        "what_to_do": _by_severity(risk, "No hace falta actuar.", "Revisar y eliminar los duplicados o corregir las inconsistencias en el origen de los datos."),
    }


def _expectations(f: dict[str, Any]) -> dict[str, str]:
    e, risk = f["evidence"], f["risk_level"]
    failed = e.get("failed", [])
    found = f"{e['successful']} de {e['evaluated']} verificaciones del formato esperado se cumplen."
    if failed:
        found += " No se cumplen: " + "; ".join(
            (f"columna «{x['column']}»" if x.get("column") else str(x.get("type"))) for x in failed
        ) + "."
    return {
        "title": "¿Los datos tienen el formato y las reglas esperadas?",
        "what_we_found": found,
        "why_it_matters": "Si los datos no siguen el formato acordado, es más fácil que haya errores que pasen desapercibidos.",
        "how_calculated": "Se aplicó un conjunto de verificaciones automáticas (columnas esperadas, sin vacíos, etc.).",
        "what_to_do": _by_severity(risk, "No hace falta actuar.", "Revisar las columnas que fallan y corregir el origen o actualizar el formato esperado."),
    }


# --------------------------------------------------------------------------------------------------
# Transparencia
# --------------------------------------------------------------------------------------------------

def _lineage(f: dict[str, Any]) -> dict[str, str]:
    e, risk = f["evidence"], f["risk_level"]
    required = len(e["required_fields"]) or 1
    missing = e["missing_fields"]
    found = (
        f"Se documentó el {_n(f['metric_value'])}% de la información de origen exigida."
        + (" Falta indicar: " + "; ".join(LINEAGE_FIELD_NAMES.get(m, m) for m in missing) + "." if missing else " Está todo documentado.")
    )
    return {
        "title": "¿Está documentado de dónde vienen los datos?",
        "what_we_found": found,
        "why_it_matters": "Sin saber quién recogió los datos, cuándo y con qué permiso, nadie puede responder por ellos ni explicar su origen si hay una queja.",
        "how_calculated": f"Se revisó cuántos de los {required} datos de origen exigidos están declarados.",
        "what_to_do": _by_severity(risk, "No hace falta actuar.", "Completar esa información en la especificación de la auditoría (fuente, fecha, responsable y consentimiento)."),
    }


def _global_vif(f: dict[str, Any]) -> dict[str, str]:
    e, risk = f["evidence"], f["risk_level"]
    high = e.get("high_vif_features", [])
    found = (
        "Ninguna columna repite de forma excesiva la información de las demás."
        if not high else
        f"Hay columnas que repiten casi la misma información que otras: {_cols([h['feature'] for h in high])}."
    )
    return {
        "title": "¿Hay columnas que repiten la misma información?",
        "what_we_found": found,
        "why_it_matters": "Cuando varias columnas dicen lo mismo, es difícil explicar cuál influye realmente en una decisión.",
        "how_calculated": f"Se midió, para {e.get('features_checked', 'cada')} columnas numéricas, cuánto se explican a partir de las demás.",
        "what_to_do": _by_severity(risk, "No hace falta actuar.", "Quedarse con una sola columna de cada grupo que repite información, o combinarlas."),
    }


def _shap(f: dict[str, Any]) -> dict[str, str]:
    e, risk = f["evidence"], f["risk_level"]
    top = e.get("top_features", [])
    found = (
        f"Las dos columnas más influyentes ({_cols(top)}) explican el {_n(f['metric_value'])}% de las decisiones del modelo"
        f" ({'un modelo de referencia creado para la auditoría' if 'surrogate' in str(e.get('model_source', '')).lower() or 'sustituto' in str(e.get('model_source', '')).lower() else 'el modelo indicado'})."
        + _by_severity(risk, " El peso está repartido.", " Casi todo depende de pocas columnas.")
    )
    return {
        "title": "¿La decisión depende de muchas columnas o solo de unas pocas?",
        "what_we_found": found,
        "why_it_matters": "Si casi todo depende de una o dos columnas, esas columnas deben revisarse con mucho cuidado: si alguna sustituye a un dato delicado, el sistema discrimina sin que se note.",
        "how_calculated": "Se midió cuánto pesa cada columna en las decisiones de un modelo y se sumó el peso de las dos principales.",
        "what_to_do": _by_severity(risk, "No hace falta actuar.", "Revisar con un especialista si esas columnas son apropiadas para decidir."),
    }


_TEMPLATES: dict[str, Callable[[dict[str, Any]], dict[str, str]]] = {
    "disparate_impact_ratio": _disparate_impact,
    "sensitive_attribute_vif": _sensitive_vif,
    "equalized_odds_difference": _equalized_odds,
    "fairness_prescription_violation_count": _prescription("equidad"),
    "pii_exposure_rate": _pii,
    "k_anonymity_min_group_size": _k_anonymity,
    "privacy_prescription_violation_count": _prescription("privacidad"),
    "Data_Completeness": _completeness,
    "Data_Integrity": _integrity,
    "ge_expectation_success_rate": _expectations,
    "Accountability_Prescription": _prescription("calidad de datos"),
    "Metadata_Lineage": _lineage,
    "Global_VIF": _global_vif,
    "SHAP_Explainability": _shap,
    "Transparency_Prescription": _prescription("transparencia"),
}


def explain_finding(finding: dict[str, Any]) -> dict[str, Any]:
    """Explicación llana de un hallazgo (dict del mensaje). Nunca lanza: ante un caso no previsto cae a la descripción."""
    risk = finding["risk_level"]
    base = {
        "dimension": DIMENSION_LABELS.get(finding["ethical_dimension"], finding["ethical_dimension"]),
        "severity": risk,
        "severity_label": SEVERITY_LABELS[risk],
        "technical_name": finding["metric_name"],
        "technical_value": finding["metric_value"],
        "technical_threshold": finding["reference_threshold"],
    }
    builder = _TEMPLATES.get(finding["metric_name"])
    try:
        if builder is None:
            raise KeyError(finding["metric_name"])
        return {**base, **builder(finding)}
    except Exception:  # noqa: BLE001 - la explicación nunca debe romper el reporte
        return {
            **base,
            "title": finding["metric_name"],
            "what_we_found": finding["description"],
            "why_it_matters": "",
            "how_calculated": "",
            "what_to_do": "Revisar este hallazgo con un especialista.",
        }
