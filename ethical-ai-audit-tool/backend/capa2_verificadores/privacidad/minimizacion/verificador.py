"""Verificación de minimización de datos (dimensión «Privacidad diferencial y anonimización»).

Fuente del criterio: Hoyos (2025), «Minimización de datos»: «sólo se debe recoger y procesar la cantidad mínima de datos personales que se necesite
para un objetivo específico y legítimo […] Si un dato no es esencial para el modelo, no se debe recoger ni guardar» (documento académico, no norma);
Reglamento de IA de la UE, considerando 69: los principios de minimización de datos y de protección de datos desde el diseño y por defecto son
aplicables cuando se tratan datos personales.

Lo que se puede y no se puede hacer con un CSV: el sistema NO sabe si una columna es necesaria para el objetivo; eso lo declara la persona auditora
(`necessary_columns`). El verificador compara las columnas presentes con las declaradas, separa las que la auditoría necesita por otro motivo
(Y, resultado real, atributo protegido) y clasifica lo que sobra según el riesgo que se puede ver con los datos. Sin declaración, es INCONCLUSIVE:
no se eligen columnas necesarias por cuenta propia.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from ....esquemas.contexto import DIM_PRIVACY
from ....esquemas.hallazgos import Finding, FindingStatus
import re

from ..reidentificacion.verificador import direct_identifier_columns

_BIRTH_PARTS = {"dob", "birth", "birthdate", "birthday", "born", "nacimiento"}  # criterio del autor: la fecha de nacimiento es un cuasi-identificador clásico


AGENT = "MINIMIZATION_AGENT"
_LIMITS = [
    "Si una columna es necesaria para el objetivo lo declara la persona auditora; el sistema no puede decidirlo. Hoyos pide «analizar rigurosamente si cada dato es realmente necesario»: esto solo contrasta esa declaración con lo que hay en el archivo.",
    "No sabe si una columna contiene datos personales: solo reconoce identificadores directos por el nombre de la columna o por su forma (correos, criterio del autor), fechas de nacimiento por el nombre y los cuasi-identificadores que se hayan declarado. Una columna «no reconocida» puede ser un dato personal.",
    "El atributo protegido y el resultado real se conservan porque la auditoría los necesita (el Reglamento, art. 10, permite tratar categorías especiales de datos «en la medida en que sea estrictamente necesario» para detectar y corregir sesgos); eso no prueba que el modelo los necesite.",
    "No verifica base legal, finalidad ni consentimiento: son declaraciones, no se ven en las filas. Tampoco prueba cumplimiento del Reglamento ni de la ley de protección de datos.",
]


_LEVEL_TEXT = {"identificador_directo": "identificador directo", "cuasi_identificador": "cuasi-identificador declarado", "cuasi_identificador_probable": "cuasi-identificador probable por su nombre"}


def _thresholds() -> dict[str, Any]:
    return {"nota": "sin umbrales numéricos: compara las columnas presentes con las declaradas como necesarias"}


def inconclusive(reason: str, **measurements: Any) -> Finding:
    return Finding(
        agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.INCONCLUSIVE, reason=reason,
        summary=f"No se pudo verificar la minimización de datos: {reason}", measurements=measurements,
        thresholds=_thresholds(), limits=list(_LIMITS),
    )


def _names(values: Any) -> list[str]:
    return [str(v).strip() for v in dict.fromkeys(values or []) if str(v).strip()]


def check_minimization(
    df: pd.DataFrame, necessary_columns: list[str], target_column: str = "", ground_truth_column: str = "", sensitive_attribute: str = "",
    quasi_identifiers: list[str] | None = None, legitimate_factors: list[str] | None = None,
) -> Finding:
    necessary = _names(necessary_columns)
    if not necessary:
        return inconclusive(
            "no se declaró qué columnas necesita el modelo para su objetivo (`necessary_columns`). No se eligen por cuenta propia.",
            columns_in_file=[str(c) for c in df.columns],
        )
    missing = [c for c in necessary if c not in df.columns]
    if missing:
        return inconclusive(f"las columnas declaradas como necesarias no existen en el dataset: {missing}.")

    columns = [str(c) for c in df.columns]
    needed_by_audit = {c: why for c, why in (
        (target_column, "la variable objetivo Y"), (ground_truth_column, "el resultado real declarado"), (sensitive_attribute, "el atributo protegido, que la auditoría necesita para comparar grupos"),
    ) if c and c in columns}
    legit = [c for c in _names(legitimate_factors) if c in columns]
    qis = [c for c in _names(quasi_identifiers) if c in columns]
    direct = {d["column"]: d["reason"] for d in direct_identifier_columns(df)}

    accounted = set(necessary) | set(needed_by_audit) | set(legit)
    extra = [c for c in columns if c not in accounted]
    rows = []
    for column in extra:
        if column in direct:
            level, why = "identificador_directo", direct[column]
        elif column in qis:
            level, why = "cuasi_identificador", "la persona auditora lo declaró cuasi-identificador"
        elif set(re.split(r"[^a-záéíóúñü]+", column.lower())) & _BIRTH_PARTS:
            level, why = "cuasi_identificador_probable", "el nombre sugiere una fecha de nacimiento, cuasi-identificador clásico"
        else:
            level, why = "no_reconocido", "el sistema no lo reconoce como dato personal por su nombre o forma (reconoce pocas pistas); revísalo, no equivale a que no lo sea"
        rows.append({"column": column, "level": level, "reason": why})
    constant = [c for c in extra if df[c].nunique(dropna=False) <= 1]
    seen: dict[Any, str] = {}
    duplicated_of: dict[str, str] = {}
    for column in extra:
        key = tuple(df[column].astype(str).tolist())
        if key in seen:
            duplicated_of[column] = seen[key]
        else:
            seen[key] = column
    for r in rows:
        if r["column"] in constant:
            r["redundancy"] = "tiene un solo valor: no aporta información"
        elif r["column"] in duplicated_of:
            r["redundancy"] = f"repite exactamente la columna «{duplicated_of[r['column']]}»"

    personal = [r for r in rows if r["level"] != "no_reconocido"]
    measurements = {
        "columns_total": len(columns), "necessary_declared": necessary, "needed_by_audit": needed_by_audit, "legitimate_factors_counted_as_needed": legit,
        "without_declared_need": rows, "personal_indicators": [r["column"] for r in personal], "share_without_declared_need": round(len(extra) / len(columns), 4) if columns else 0.0,
    }
    if not rows:
        return Finding(
            agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.NOT_SUPPORTED,
            summary=f"Todas las columnas del archivo ({len(columns)}) tienen una necesidad declarada: para el modelo o para la auditoría. No se observa exceso de datos frente a lo declarado.",
            measurements=measurements, thresholds=_thresholds(), limits=list(_LIMITS),
        )
    listed = ", ".join(f"«{r['column']}»" for r in rows[:8]) + (" y otras" if len(rows) > 8 else "")
    risk = (
        f" De ellas, {len(personal)} con indicio de dato personal: " + ", ".join(f"«{r['column']}» ({_LEVEL_TEXT[r['level']]})" for r in personal) + ". Las demás no las reconoce como dato personal por su nombre, y eso no equivale a que no lo sean: revísalas."
        if personal else " El sistema no las reconoce como dato personal por su nombre o forma (reconoce pocas pistas), y eso no equivale a que no lo sean: revísalas."
    )
    summary = (
        f"Hay {len(rows)} de {len(columns)} columnas sin necesidad declarada para el objetivo: {listed}.{risk} "
        "Si no son esenciales para el modelo, el principio de minimización pide no recogerlas ni guardarlas; si lo son, hay que declararlas."
    )
    return Finding(
        agent=AGENT, dimension=DIM_PRIVACY, status=FindingStatus.SUPPORTED, summary=summary, measurements=measurements,
        thresholds=_thresholds(), limits=list(_LIMITS),
    )
