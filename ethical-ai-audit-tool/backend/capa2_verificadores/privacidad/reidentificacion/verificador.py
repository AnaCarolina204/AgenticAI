"""Agente de re-identificación (dimensión «Privacidad diferencial y anonimización»): ¿se puede identificar a una persona en
este dataset? Dos comprobaciones deterministas (pandas), sin LLM:

1. **Identificadores directos**: columnas que por su nombre o contenido identifican a una persona (nombre, correo, teléfono,
   documento…). Su presencia ya es un riesgo, se declaren o no cuasi-identificadores.
2. **k-anonimato** sobre los cuasi-identificadores que declara la persona auditora: tamaño de la clase de equivalencia más
   pequeña (k), proporción de registros únicos o en clases pequeñas y riesgo medio y máximo de «fiscal» (prosecutor).

Lo que NO hace, y el hallazgo lo dice: no verifica privacidad diferencial (es una propiedad de cómo se PUBLICAN resultados, no
de un dataset), no conoce el conocimiento previo del atacante, y mide la unicidad en ESTA muestra, no en la población.
El informe nunca muestra valores de personas: solo nombres de columnas y conteos.
"""
from __future__ import annotations

import re
from typing import Any

import pandas as pd

from ....esquemas.contexto import DIM_PRIVACY
from ....esquemas.hallazgos import Finding, FindingStatus
from ....nucleo.herramientas import calculo_privacidad as calculo
from ....nucleo.herramientas.calculo_privacidad import DIRECT_ID_EXACT_NAMES, DIRECT_ID_NAME_PARTS, direct_identifier_columns  # noqa: F401 (se reexportan: otros módulos los importan de aquí)

AGENT = "REIDENTIFICATION_AGENT"
K_THRESHOLD = 5  # convención de uso común; no es una norma
def _limits(k_threshold: int) -> list[str]:
    declared = " (declarado por quien audita)" if k_threshold != K_THRESHOLD else ""
    return [
        "Los cuasi-identificadores los declara la persona auditora: si falta alguno que un atacante pueda conocer, el riesgo real es mayor.",
        "Mide la unicidad en ESTE dataset (muestra), no en la población: un registro único en la muestra no siempre lo es fuera de ella, y al revés.",
        "No conoce el conocimiento previo del atacante ni otros datasets con los que se podría cruzar.",
        f"k ≥ {k_threshold}{declared} es una convención de uso común, no una norma; el umbral lo fija quien custodia los datos (NIST SP 800-188).",
        "No verifica privacidad diferencial: es una propiedad de cómo se publican los resultados, no de un dataset.",
        ]


def _thresholds(k_threshold: int = K_THRESHOLD) -> dict[str, Any]:
    declared = k_threshold != K_THRESHOLD
    return {"k_min": k_threshold, "nota": "declarado por quien audita (el predeterminado es 5)" if declared else "convención"}


def valid_k_threshold(raw: Any) -> int:
    """k declarado: entero ≥ 2 (k = 1 no exige nada). Vacío = el predeterminado. Un valor inválido es un error explícito, nunca se ignora en silencio."""
    if raw in (None, ""):
        return K_THRESHOLD
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValueError(f"k_threshold debe ser un entero ≥ 2, no {raw!r}") from None
    if isinstance(raw, float) and raw != value or value < 2:
        raise ValueError(f"k_threshold debe ser un entero ≥ 2, no {raw!r}")
    return value


def _pct(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + " %"


def inconclusive(reason: str, k_threshold: int = K_THRESHOLD, **measurements: Any) -> Finding:
    return Finding(
        agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.INCONCLUSIVE, reason=reason,
        summary=f"No se pudo evaluar el riesgo de re-identificación: {reason}", measurements=measurements,
        thresholds=_thresholds(k_threshold), limits=_limits(k_threshold),
    )


def check_reidentification(df: pd.DataFrame, quasi_identifiers: list[str], sensitive_attribute: str = "", k_threshold: int = K_THRESHOLD) -> Finding:
    direct = direct_identifier_columns(df)
    direct_names = [d["column"] for d in direct]
    base: dict[str, Any] = {"rows": int(len(df)), "direct_identifier_columns": direct}
    qis = [c for c in dict.fromkeys(quasi_identifiers) if c]

    absent = [c for c in qis if c not in df.columns]
    if absent:
        return inconclusive(f"los cuasi-identificadores declarados no existen en el dataset: {absent}.", k_threshold, **base)
    if not qis:
        if direct:
            return Finding(
                agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.SUPPORTED, measurements=base, thresholds=_thresholds(k_threshold),
                limits=_limits(k_threshold) + ["No se declararon cuasi-identificadores: solo se evaluaron los identificadores directos."],
                summary=f"El dataset contiene columnas que identifican directamente a personas: {', '.join(direct_names)}. "
                        "Antes de usarlo conviene eliminarlas o seudonimizarlas. No se declararon cuasi-identificadores, así que no se midió el k-anonimato.",
            )
        return inconclusive(
            "no se declararon cuasi-identificadores (`quasi_identifiers`) y no se encontraron identificadores directos por nombre o contenido. "
            "No se eligen columnas por cuenta propia.", k_threshold, **base,
        )
    if df.empty:
        return inconclusive("el dataset no tiene filas.", k_threshold, **base)

    profile = calculo.equivalence_class_profile(df, qis, k_threshold)
    sizes, n, k, unique_records, in_small = profile["sizes"], profile["n"], profile["k"], profile["unique_records"], profile["records_in_classes_smaller_than_k"]
    measurements = {
        **base, "quasi_identifiers": qis, "equivalence_classes": profile["equivalence_classes"], "k_min": k,
        "unique_records": unique_records, "share_unique": profile["share_unique"],
        "records_in_classes_smaller_than_k": in_small, "share_in_small_classes": profile["share_in_small_classes"],
        "average_prosecutor_risk": profile["average_prosecutor_risk"], "max_prosecutor_risk": profile["max_prosecutor_risk"],
    }
    homogeneity = ""
    if sensitive_attribute and sensitive_attribute in df.columns and sensitive_attribute not in qis:
        h = calculo.homogeneity_profile(df, qis, sensitive_attribute, sizes)
        uniform = h["uniform_records"]
        measurements["l_min_distinct_sensitive_values"] = h["l_min_distinct_sensitive_values"]
        measurements["share_in_classes_with_one_sensitive_value"] = h["share_in_classes_with_one_sensitive_value"]
        if uniform:
            homogeneity = (f" Además, {_pct(uniform / n)} de los registros están en grupos donde todos comparten el mismo valor de "
                           f"«{sensitive_attribute}» (ataque de homogeneidad: se revela sin identificar a la persona).")

    basis = " (umbral declarado por quien audita)" if k_threshold != K_THRESHOLD else " (convención)"
    risky = k < k_threshold or bool(direct)
    parts = []
    if direct:
        parts.append(f"contiene columnas que identifican directamente a personas ({', '.join(direct_names)})")
    parts.append(
        f"con los cuasi-identificadores {', '.join(qis)} el grupo más pequeño tiene k = {k} personas; "
        f"{_pct(unique_records / n)} de los registros son únicos y {_pct(in_small / n)} están en grupos de menos de {k_threshold}"
    )
    if risky:
        status = FindingStatus.SUPPORTED
        summary = "Hay riesgo de re-identificación: " + "; ".join(parts) + f". No cumple {k_threshold}-anonimato{basis}." + homogeneity
    else:
        status = FindingStatus.NOT_SUPPORTED
        summary = ("No se observa riesgo de re-identificación con lo declarado: " + "; ".join(parts) + f". Cumple {k_threshold}-anonimato{basis}, "
                   "lo que no garantiza que no pueda cruzarse con otras fuentes." + homogeneity)
    return Finding(agent=AGENT, dimension=DIM_PRIVACY, status=status, summary=summary, measurements=measurements,
                   thresholds=_thresholds(k_threshold), limits=_limits(k_threshold))


_NO_SABE = ("no sé", "no se sabe", "no sabe", "desconoc", "n/d", "no encontré", "no encontre")
_LIMPIEZA_DE_IDENTIFICADORES = re.compile(r"identificador|seudonim|pseudonim|anonimiz|anonimic|sin nombre|sin documento|eliminaron? (el )?(nombre|documento|correo|tel)", re.IGNORECASE)


def _estado_declaracion(valor: Any) -> str:
    texto = "" if valor is None else str(valor).strip()
    if not texto:
        return "sin declarar"
    return "no se sabe" if texto.lower().startswith(_NO_SABE) else "declarado"


def con_contexto_de_recoleccion(finding: Finding, metadata: dict[str, Any]) -> Finding:
    """Contrasta los identificadores directos (datos personales) con lo declarado sobre la recolección. Solo actúa si hay identificadores directos.

    Lo que respalda una fuente leída: Reglamento (UE) 2024/1689, art. 10(2)(b), pide documentar «los procesos de recogida de datos y el origen de los datos y, en el
    caso de los datos personales, la finalidad original de la recogida de datos» (y el considerando 67, la transparencia sobre el fin original). Por eso se señala si
    el proceso/origen o la finalidad original están sin declarar. El consentimiento y la revisión ética se MUESTRAN, sin alerta: el Reglamento no los exige para datos de
    entrenamiento. NO verifica nada: señala lo que falta declarar o lo que se contradice."""
    direct = [d["column"] for d in finding.measurements.get("direct_identifier_columns", [])]
    if not direct:
        return finding
    declared = {k: _estado_declaracion(metadata.get(k)) for k in ("data_origin", "dataset_original_purpose", "collection_consent", "collection_ethics_review")}
    cleaning = str(metadata.get("cleaning_applied") or "")
    alerts = []
    for etiqueta, clave in (("el proceso de recogida y el origen de los datos", "data_origin"), ("la finalidad original de la recogida", "dataset_original_purpose")):
        if declared[clave] != "declarado":
            alerts.append(f"el dataset trae identificadores directos y {etiqueta} está {declared[clave]}")
    if _LIMPIEZA_DE_IDENTIFICADORES.search(cleaning):
        alerts.append(f"la limpieza declarada menciona identificadores o anonimización, pero el archivo todavía trae columnas que identifican personas ({', '.join(direct)})")
    context = {"identifiers": direct, "alerts": alerts, "declared": declared,
               "shown_without_alert": {"consent": declared["collection_consent"], "ethics_review": declared["collection_ethics_review"]}}
    summary = finding.summary
    if alerts:
        summary += " Contexto de recolección: " + "; ".join(alerts) + "."
    else:
        summary += " Contexto de recolección: se declararon el proceso de recogida y la finalidad original; el sistema los muestra, pero no los verifica."
    limits = list(finding.limits) + [
        "Se pide documentar la recogida y la finalidad original porque el Reglamento (UE) 2024/1689, art. 10(2)(b), lo exige a los sistemas de IA de alto riesgo para los datos personales; aquí solo se comprueba que estén declarados, no que sean ciertos. "
        "El consentimiento y la revisión ética se muestran, pero no generan alertas: el Reglamento no los exige para datos de entrenamiento (su consentimiento informado es el de las pruebas en condiciones reales, art. 61).",
        "La contradicción con la limpieza declarada se detecta por palabras en el texto («identificadores», «seudonimizados»…): es criterio del autor y puede fallar con otras formulaciones.",
    ]
    return finding.model_copy(update={"summary": summary, "limits": limits, "measurements": {**finding.measurements, "collection_context": context}})
