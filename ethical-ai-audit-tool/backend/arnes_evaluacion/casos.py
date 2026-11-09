"""Casos de evaluación: un JSON por caso, con la respuesta correcta fijada por una persona ANTES de ejecutar el agente.

Formato (ver `evaluacion/plantilla_caso.json`):

    {
      "id": "compas_reincidencia",
      "fuente": "de dónde sale el caso",
      "origen": "independiente | desarrollo",           # 'desarrollo' = lo escribió quien construyó el detector
      "dataset": "ruta/al/datos.csv",                    # opcional (se resuelve respecto al archivo del caso)
      "columnas": ["a", "b"],                            # alternativa a `dataset`: solo los nombres de columna
      "contexto": { ...variables del agente de contexto... },
      "etiqueta_humana": {"alcance": "IN_SCOPE|OUT_OF_SCOPE",
                          "sesgos": {"FRAMING": true|false|null, "HISTORICAL": true|false|null, "SELECTION": true|false|null},
                          "riesgo": "HIGH"|null, "justificacion": "..."},
        # true = hay evidencia textual del mecanismo en lo declarado; false = lo declarado muestra que no está;
        # null = indeterminado. (Compatibilidad: `sesgo_de_encuadre` sin `sesgos` equivale a solo FRAMING.)
      "etiquetadores": {"A": {<igual que etiqueta_humana>}, "B": {...}},   # opcional: acuerdo entre personas
      "variantes_de_redaccion": [ {"intended_objective": "...", "target_description": "..."} ]   # opcional
    }
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from ..esquemas.contexto import ProblemContextInput
from ..nucleo.herramientas.lectura_csv import leer_csv

SCOPES = {"IN_SCOPE", "OUT_OF_SCOPE"}
RISKS = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
BIAS_TYPES = ("FRAMING", "HISTORICAL", "SELECTION")
REQUIRED_CONTEXT = ("application_domain", "intended_objective", "target_column", "target_description")
CONTEXT_FIELDS = set(ProblemContextInput.model_fields)


@dataclass
class Label:
    scope: str
    biases: dict[str, Optional[bool]]  # tipo de sesgo -> True / False / None (indeterminado)
    risk: Optional[str]
    justification: str = ""

    @property
    def framing(self) -> Optional[bool]:  # compatibilidad con código anterior
        return self.biases.get("FRAMING")


@dataclass
class EvalCase:
    case_id: str
    path: Path
    origin: str
    source: str
    context: dict[str, Any]
    label: Label
    columns: list[str]
    raters: dict[str, Label] = field(default_factory=dict)
    variants: list[dict[str, Any]] = field(default_factory=list)

    def inputs(self, overrides: Optional[dict[str, Any]] = None) -> ProblemContextInput:
        return ProblemContextInput(**{**self.context, **(overrides or {})})


def _label(raw: Any, where: str, errors: list[str]) -> Optional[Label]:
    if not isinstance(raw, dict):
        errors.append(f"{where}: falta o no es un objeto.")
        return None
    scope, risk = raw.get("alcance"), raw.get("riesgo")
    if "sesgos" in raw:
        declared = raw["sesgos"] if isinstance(raw["sesgos"], dict) else {}
        if not isinstance(raw["sesgos"], dict):
            errors.append(f"{where}.sesgos debe ser un objeto con las claves {list(BIAS_TYPES)}.")
        unknown = sorted(set(declared) - set(BIAS_TYPES))
        if unknown:
            errors.append(f"{where}.sesgos: tipos desconocidos {unknown} (válidos: {list(BIAS_TYPES)}).")
    else:  # compatibilidad: `sesgo_de_encuadre` equivale a la etiqueta FRAMING
        declared = {"FRAMING": raw.get("sesgo_de_encuadre")}
    biases = {t: declared.get(t) for t in BIAS_TYPES}
    for t, value in biases.items():
        if value is not None and not isinstance(value, bool):
            errors.append(f"{where}.sesgos.{t} debe ser true, false o null (es {value!r}).")
    if scope not in SCOPES:
        errors.append(f"{where}.alcance debe ser uno de {sorted(SCOPES)} (es {scope!r}).")
    if risk is not None and risk not in RISKS:
        errors.append(f"{where}.riesgo debe ser {sorted(RISKS)} o null (es {risk!r}).")
    if scope == "OUT_OF_SCOPE" and (any(v is not None for v in biases.values()) or risk is not None):
        errors.append(f"{where}: un caso OUT_OF_SCOPE no lleva etiquetas de sesgo ni riesgo (deben ser null).")
    return Label(scope, biases, risk, str(raw.get("justificacion", "")))


def load_case(path: Path) -> tuple[Optional[EvalCase], list[str]]:
    """Carga y valida un caso. Devuelve (caso, errores); si hay errores el caso no se evalúa."""
    errors: list[str] = []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"no se pudo leer el JSON: {exc}"]

    context = raw.get("contexto", {})
    missing = [k for k in REQUIRED_CONTEXT if not str(context.get(k, "")).strip()]
    if missing:
        errors.append(f"contexto: faltan {', '.join(missing)}.")
    unknown = sorted(set(context) - CONTEXT_FIELDS - {k for k in context if k.startswith("_")})
    if unknown:
        errors.append(f"contexto: campos desconocidos {unknown} (válidos: {sorted(CONTEXT_FIELDS)}).")
    context = {k: v for k, v in context.items() if not k.startswith("_")}

    columns: list[str] = []
    if raw.get("dataset"):
        csv = (path.parent / raw["dataset"]).resolve()
        if csv.is_file():
            columns = list(leer_csv(csv, nrows=0).columns)
        else:
            errors.append(f"dataset: no existe {csv}.")
    elif raw.get("columnas"):
        columns = [str(c) for c in raw["columnas"]]
    else:
        errors.append("falta `dataset` (CSV) o `columnas` (lista de nombres de columna).")
    if columns:
        declared = [context.get("target_column"), context.get("sensitive_attribute"),
                    *context.get("proxy_feature_columns", []), *context.get("quasi_identifiers", [])]
        absent = sorted({str(c) for c in declared if c and str(c) not in columns})
        if absent:
            errors.append(f"contexto: columnas declaradas que no existen: {absent}.")

    label = _label(raw.get("etiqueta_humana"), "etiqueta_humana", errors)
    raters = {}
    for name, raw_label in (raw.get("etiquetadores") or {}).items():
        parsed = _label(raw_label, f"etiquetadores.{name}", errors)
        if parsed:
            raters[name] = parsed
    variants = raw.get("variantes_de_redaccion") or []
    for i, variant in enumerate(variants, start=1):
        bad = sorted(set(variant) - CONTEXT_FIELDS)
        if bad:
            errors.append(f"variantes_de_redaccion[{i}]: campos desconocidos {bad}.")

    if errors or label is None:
        return None, errors
    return EvalCase(
        case_id=str(raw.get("id") or path.stem), path=path, origin=str(raw.get("origen", "sin declarar")),
        source=str(raw.get("fuente", "")), context=context, label=label, columns=columns, raters=raters, variants=variants,
    ), []


def load_cases(folder: Path) -> tuple[list[EvalCase], dict[str, list[str]]]:
    cases, problems = [], {}
    for path in sorted(folder.glob("*.json")):
        if path.name.startswith("plantilla"):
            continue
        case, errors = load_case(path)
        if errors:
            problems[path.name] = errors
        if case:
            cases.append(case)
    return cases, problems
