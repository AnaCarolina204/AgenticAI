"""Sesión de conversación: lo que el agente conversacional SABE y puede HACER, siempre a través de código verificable.

El LLM no accede a los datos ni calcula nada: pide utilidades, y cada herramienta (a) valida lo que el LLM propone contra
el CSV y contra lo que la persona dijo, y (b) devuelve resultados que vienen de las capas deterministas. Nada queda como
declaración hasta que la persona lo confirma.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

import pandas as pd

from ...capa2_verificadores.sesgos.disparidad_tasas.verificador import _favorable_mask
from ...capa2_verificadores.privacidad.reidentificacion.verificador import valid_k_threshold
from ...grafo.cronometro import summarize as summarize_timings
from ...esquemas.ficha import FichaInvalida, descripciones_de_columnas, ficha_a_declaraciones, validar_ficha
from ...nucleo.modulos import MODULES, normalize as normalize_modules
from ...esquemas.declaraciones import (  # noqa: F401 (se reexportan: la API, la CLI y las pruebas los importan de aquí)
    COLUMN_FIELDS, COLUMN_LIST_FIELDS, FIELDS, FREE_TEXT, LAYER1_REQUIRED, MIN_QUOTE_CHARS, MODULE_ENUM, MODULE_FIELDS, MODULE_LIST, MODULE_TEXT,
    NUMERIC_FIELDS, OTHER_FIELDS, as_list, normalize_module_value, normalize_text, valid_numeric_declaration,
)
from ..perfilado import propose_context, quick_profile
from ...nucleo.herramientas.lectura_csv import leer_csv

# El vocabulario de declaraciones (campos, tipos, normalización) vive en `esquemas/declaraciones.py`; aquí se valida contra los datos y se confirma con la persona.
_norm = normalize_text
_as_list = as_list


class ChatSession:
    def __init__(self, dataset_path: str, confirm: Callable[[str, Any], bool], llm: Any = None, require_ficha: bool = True):
        self.dataset_path = str(dataset_path)
        self.llm = llm  # cliente de chat para proponer columnas candidatas; None → el de la configuración, si hay clave
        self.df = leer_csv(dataset_path)
        self.confirm = confirm  # la PERSONA confirma cada declaración; el LLM no puede saltarse este paso
        self.declarations: dict[str, Any] = {}
        self.user_messages: list[str] = []
        self.tool_log: list[dict[str, Any]] = []
        self.evidence: list[str] = []  # todo lo que devolvieron las utilidades: es lo único de donde pueden salir cifras
        self.state: Optional[dict[str, Any]] = None
        self.ficha: Optional[dict[str, Any]] = None  # ficha de auditoría entregada con el CSV (esquemas/ficha.py)
        self.reception: dict[str, Any] = validar_ficha(None, list(self.df.columns))
        sidecar = Path(dataset_path).with_name(Path(dataset_path).stem + ".ficha.json")
        if sidecar.exists():  # la ficha que se entregó junto al CSV
            try:
                self.load_ficha(json.loads(sidecar.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                pass  # una ficha ilegible no impide abrir el dataset: la recepción queda como «sin ficha»
        self.require_ficha = require_ficha  # sin la ficha completa no se analiza el contexto (el motor, usado directamente, no lo exige)
        self.modules: dict[str, bool] = normalize_modules(None)  # módulos opcionales conectados (nucleo/modulos.py); la persona los cambia con `set_module`

    def load_ficha(self, raw: Any) -> dict[str, Any]:
        """Recibe la ficha del dataset (columnas, origen, antecedentes, limpieza). Con errores NO se aplica nada y se devuelve el informe; sin errores, lo respondido
        pasa a las declaraciones (lo vacío no se inventa) y queda rotulada su fuente. Quien audita puede corregir después cualquier declaración."""
        try:
            report = validar_ficha(raw, list(self.df.columns))
        except FichaInvalida as exc:
            return {"ok": False, "reason": str(exc)}
        if report["ok"]:
            self.ficha, self.reception = raw, report
            self.declarations.update(ficha_a_declaraciones(raw))
        return {"ok": report["ok"], "reception": report}

    def ficha_pendiente(self) -> list[str]:
        """Lo que falta de la ficha para poder auditar; vacío si no se exige o ya está completa."""
        return list(self.reception.get("pendientes", [])) if self.require_ficha and not self.reception.get("completa") else []

    # --- utilidades -----------------------------------------------------------------------------------------------
    def overview(self) -> dict[str, Any]:
        df = self.df
        descriptions = descripciones_de_columnas(self.ficha)
        proposal = propose_context(df)
        proposals = proposal.get("_proposals", {})
        binary = [c for c in df.columns if df[c].nunique(dropna=True) == 2]
        return {
            "rows": int(len(df)), "n_columns": int(df.shape[1]),
            "columns": [{"name": c, "dtype": str(df[c].dtype), "unique": int(df[c].nunique(dropna=True)), "missing": int(df[c].isna().sum()),
                         **({"description": descriptions[c]} if c in descriptions else {})}
                        for c in df.columns[:80]],
            "binary_columns_possible_outcomes": binary[:15],
            "suggestions_not_decisions": {
                "target_column": proposals.get("target_column", {}).get("value"),
                "sensitive_attribute": proposals.get("sensitive_attribute", {}).get("value"),
                "quasi_identifiers": proposals.get("quasi_identifiers", {}).get("value"),
            },
            "warnings": proposal.get("_warnings", []),
        }

    def profile(self) -> dict[str, Any]:
        """Análisis rápido y descriptivo del CSV cargado (estructura; no evalúa sesgo ni privacidad)."""
        return quick_profile(self.df)

    def suggest_targets(self, objective: str, user_quote: Optional[str] = None) -> dict[str, Any]:
        """Propone columnas candidatas a Y a partir de lo que la persona quiere predecir (ver `target/proposer.py`).
        Por chat (`user_quote` presente) el objetivo debe ser una frase LITERAL de lo que la persona escribió."""
        from ..variable_objetivo import propose_targets  # import tardío: carga LangGraph/normas solo cuando se usa

        if user_quote is not None:
            said, quote = _norm("\n".join(self.user_messages)), _norm(user_quote)
            if len(quote) < MIN_QUOTE_CHARS or quote not in said:
                return {"ok": False, "reason": "falta `objective_quote`: una frase LITERAL de lo que la persona escribió sobre lo que quiere predecir."}
            objective = user_quote
        llm = self.llm
        if llm is None:
            from ...nucleo.llm.cliente import get_llm, is_llm_available

            llm = get_llm() if is_llm_available() else None
        try:
            return {"ok": True, **propose_targets(self.df, objective, llm=llm)}
        except ValueError as exc:
            return {"ok": False, "reason": str(exc)}

    def column_values(self, column: str, top: int = 10) -> dict[str, Any]:
        if column not in self.df.columns:
            return {"ok": False, "reason": f"la columna '{column}' no existe.", "columns": list(self.df.columns)[:80]}
        series = self.df[column]
        info: dict[str, Any] = {"ok": True, "column": column, "dtype": str(series.dtype), "unique": int(series.nunique(dropna=True)),
                                "missing": int(series.isna().sum())}
        if self._identifies_people(column):
            # El resultado de esta herramienta se envía al modelo de lenguaje: nunca valores de columnas que identifican personas.
            info.update(restricted=True, reason="la columna parece identificar personas; no se muestran sus valores (solo su tipo y conteos).")
            return info
        if pd.api.types.is_numeric_dtype(series) and series.nunique() > 12:
            info["summary"] = {k: round(float(v), 4) for k, v in series.describe().items()}
        else:
            counts = series.astype(str).str.strip().value_counts().head(top)
            info["top_values"] = [{"value": v, "rows": int(n)} for v, n in counts.items()]
        return info

    def _identifies_people(self, column: str) -> bool:
        from ...capa2_verificadores.privacidad.reidentificacion.verificador import direct_identifier_columns
        from ..perfilado.perfilador import ID_KEYWORDS, _has, is_id_column

        if column in {d["column"] for d in direct_identifier_columns(self.df[[column]])}:
            return True
        series = self.df[column]
        numeric = pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)
        return _has(column, ID_KEYWORDS) if numeric else is_id_column(series, column)

    def propose(self, field: str, value: Any, user_quote: str = "") -> dict[str, Any]:
        """Registra una declaración SOLO si valida contra los datos y contra lo que la persona dijo, y ella la confirma."""
        if field not in FIELDS:
            return {"ok": False, "reason": f"campo desconocido '{field}'.", "allowed": list(FIELDS)}
        value, problem = self._validate(field, value, user_quote)
        if problem:
            return {"ok": False, "reason": problem}
        if not self.confirm(field, value):
            return {"ok": False, "reason": "la persona NO confirmó esta declaración; pregúntale qué quiere cambiar."}
        self.declarations[field] = value
        return {"ok": True, "stored": {field: value}, "missing_required": self.missing_required()}

    def declare_direct(self, field: str, value: Any) -> dict[str, Any]:
        """Declaración escrita por la propia persona (formulario): no hace falta cita ni confirmación, pero sí validar contra los datos."""
        if field not in FIELDS:
            return {"ok": False, "reason": f"campo desconocido '{field}'.", "allowed": list(FIELDS)}
        value, problem = self._validate(field, value, "", quoted=False)
        if problem:
            return {"ok": False, "reason": problem}
        self.declarations[field] = value
        return {"ok": True, "stored": {field: value}, "missing_required": self.missing_required()}

    def _validate(self, field: str, value: Any, user_quote: str, quoted: bool = True) -> tuple[Any, Optional[str]]:
        columns = set(self.df.columns)
        if field in FREE_TEXT or field == "organizational_values" or field in MODULE_FIELDS or field in NUMERIC_FIELDS:
            as_list = field in ("organizational_values",) + MODULE_LIST
            if not quoted:
                text = ", ".join(_as_list(value)) if isinstance(value, (list, tuple)) else str(value).strip()
                if not text:
                    return value, "el texto está vacío."
                return self._normalize_text_field(field, _as_list(text) if as_list else text)
            said = _norm("\n".join(self.user_messages))
            quote = _norm(user_quote)
            if len(quote) < MIN_QUOTE_CHARS or quote not in said:
                return value, ("falta `user_quote`: una frase LITERAL de lo que la persona escribió en esta conversación que respalde "
                               "esta declaración. No se declara nada que la persona no haya dicho.")
            return self._normalize_text_field(field, _as_list(value) if as_list else str(value).strip())
        if field in COLUMN_FIELDS:
            column = str(value).strip()
            if column not in columns:
                close = [c for c in columns if c.lower() == column.lower()]
                return value, f"la columna '{column}' no existe en el CSV." + (f" ¿Quisiste decir {close}?" if close else "")
            if field == "ground_truth_column" and column in (self.declarations.get("target_column"), self.declarations.get("sensitive_attribute")):
                return value, "el resultado real debe ser una columna distinta de Y (la decisión) y del atributo protegido."
            if field == "sensitive_attribute" and column == self.declarations.get("ground_truth_column"):
                return value, "el atributo protegido no puede ser la misma columna que el resultado real."
            if field == "sensitive_attribute" and column == self.declarations.get("target_column"):
                return value, "el atributo protegido no puede ser la misma columna que Y."
            if field == "target_column" and column == self.declarations.get("sensitive_attribute"):
                return value, "Y no puede ser la misma columna que el atributo protegido."
            if field == "privacy_sensitive_attribute" and column in self.declarations.get("quasi_identifiers", []):
                return value, "el atributo sensible de privacidad no puede ser también un cuasi-identificador: la diversidad-l mide qué se puede deducir de él a partir de los cuasi-identificadores."
            return column, None
        if field in COLUMN_LIST_FIELDS:
            names = _as_list(value)
            absent = [c for c in names if c not in columns]
            if absent or not names:
                return value, f"columnas inexistentes o lista vacía: {absent or names}."
            if field == "quasi_identifiers" and self.declarations.get("privacy_sensitive_attribute") in names:
                return value, f"«{self.declarations['privacy_sensitive_attribute']}» es el atributo sensible de privacidad declarado y no puede ser también cuasi-identificador."
            return names, None
        # favorable_outcome (valor de Y), ground_truth_positive (valor positivo del resultado real) o reference_group (grupo contra el que se compara): se validan contra su columna
        owner, label = {"ground_truth_positive": ("ground_truth_column", "el resultado real"), "reference_group": ("sensitive_attribute", "el atributo protegido")}.get(field, ("target_column", "Y"))
        target = self.declarations.get(owner)
        if not target:
            return value, f"primero hay que declarar la columna de {label} (`{owner}`)."
        if not _favorable_mask(self.df[target].dropna(), value).any():
            return value, f"el valor {value!r} no aparece en la columna '{target}'; mira sus valores con `column_values`. No se adivina otro."
        return str(value).strip(), None

    @staticmethod
    def _normalize_text_field(field: str, value: Any) -> tuple[Any, Optional[str]]:
        """Validaciones propias de las declaraciones de los módulos opcionales (el resto de campos de texto no tiene más reglas)."""
        if field in NUMERIC_FIELDS:
            try:
                return valid_numeric_declaration(field, value), None
            except ValueError as exc:
                return value, str(exc) + "."
        return normalize_module_value(field, value)

    def set_module(self, name: str, enabled: bool) -> dict[str, Any]:
        """Conecta o desconecta un módulo opcional para las próximas auditorías de esta sesión."""
        if name not in MODULES:
            return {"ok": False, "reason": f"módulo desconocido '{name}'.", "available": list(MODULES)}
        self.modules[name] = bool(enabled)
        return {"ok": True, "modules": dict(self.modules)}

    def audit_plan(self) -> dict[str, Any]:
        """Qué se puede evaluar con lo declarado hasta ahora (ver `orquestador_raiz/planificador.py`)."""
        from ...nucleo.configuracion import llm_disponible
        from ...orquestador_raiz.planificador import plan_de_auditoria

        return plan_de_auditoria(self.declarations, self.modules, llm_disponible())

    def missing_required(self) -> list[str]:
        return [f for f in LAYER1_REQUIRED if f not in self.declarations]

    def show(self) -> dict[str, Any]:
        return {"confirmed": self.declarations, "missing_required": self.missing_required(),
                "optional_for_data_checks": [f for f in ("sensitive_attribute", "favorable_outcome", "legitimate_factors") if f not in self.declarations]}

    def run_audit(self) -> dict[str, Any]:
        missing = self.missing_required()
        if missing:
            return {"ok": False, "reason": "faltan declaraciones confirmadas.", "missing_required": missing}
        if self.ficha_pendiente():
            return {"ok": False, "reason": "falta la ficha del dataset: sin ella no se analiza el contexto.", "ficha_pendiente": self.ficha_pendiente()}
        from ...grafo.construir_grafo import build_audit_graph  # import tardío: carga LangGraph y el índice

        self.state = build_audit_graph().invoke({"dataset_reference": self.dataset_path, "dataset_metadata": dict(self.declarations), "optional_modules": dict(self.modules)})
        context = self.state.get("context_analysis") or {}
        grounding = context.get("grounding", {})
        report = self.state.get("bias_report") or {"rows": []}
        return {
            "ok": True, "errors": self.state.get("error_log", []), "scope": context.get("scope_status"),
            "normative_risk_category": context.get("normative_risk_category"),
            "context_llm_status": grounding.get("llm_status"), "context_llm_error": grounding.get("llm_error"),
            "context_hypotheses": [{"bias_type": str(getattr(h["bias_type"], "value", h["bias_type"])), "suspected": h["suspected"],
                                    "textual_evidence": h.get("textual_evidence", [])} for h in context.get("bias_hypotheses", [])],
            "bias_report": [{"bias_type": r["bias_type"], "context_suspected": r["context_suspected"], "verdict": r["verdict"],
                             "reading": r["reading"], "summary": r["finding_summary"], "detail": r["detail"],
                             "refinements": [x["summary"] for x in r.get("refinements", [])]} for r in report["rows"]],
        }

    def report(self) -> Optional[dict[str, Any]]:
        """Resultado estructurado de la última auditoría para la interfaz (None si aún no se ejecutó)."""
        from ...nucleo.procedencia import provenance_for

        if not self.state:
            return None
        context = self.state.get("context_analysis") or {}
        grounding = context.get("grounding", {})
        findings = [{**f, "provenance": provenance_for(f["agent"])} for f in self.state.get("findings", [])]
        return {
            "declarations": dict(self.declarations),
            "profile": self.profile(),
            "context": {
                "available": bool(context), "scope_status": context.get("scope_status"),
                "normative_risk_category": context.get("normative_risk_category"),
                "llm_status": grounding.get("llm_status"), "llm_error": grounding.get("llm_error"),
                "llm_error_detail": grounding.get("llm_error_detail"),
                "hypotheses": [{"bias_type": getattr(h["bias_type"], "value", h["bias_type"]), "suspected": h["suspected"],
                                "textual_evidence": h.get("textual_evidence", [])} for h in context.get("bias_hypotheses", [])],
            },
            "bias_report": self.state.get("bias_report") or {"rows": [], "counts": {}},
            "governance": self._governance(),
            "coordination": self.state.get("coordination_report"),
            "modules": dict(self.modules),
            "timings": summarize_timings(self.state.get("node_timings") or {}),
            "audit_plan": self.state.get("audit_plan"),
            "findings": findings,
            "errors": list(self.state.get("error_log", [])),
        }

    def _governance(self) -> dict[str, Any]:
        """Dictamen y métricas de la Capa 3. Sin plan de la Capa 1 (modelo caído, uso fuera de cobertura) no se generan: se dice por qué."""
        gov, layer2 = self.state.get("governance_report"), self.state.get("layer2_report")
        if not gov:
            plan = (self.state.get("context_analysis") or {}).get("layer1_plan")
            return {"available": False, "reason": "la Capa 1 no entregó un plan de auditoría (el modelo de lenguaje no respondió, el uso está fuera de cobertura o el índice no está listo), y la Capa 2 cuantitativa y el dictamen parten de ese plan." if not plan
                    else "el dictamen no se generó; revisa el registro de errores."}
        summary = (layer2 or {}).get("resumen_ejecucion") or {}
        # La Capa 2 cuantitativa puede pedir un «análisis condicional» que no implementa; la verificación de sesgos sí lo ejecuta. Se conectan por nombre.
        conditional = next((f for f in self.state.get("findings", []) if f["agent"] == "CONDITIONAL_DISPARITY_AGENT"), None)
        requested = [t for t in summary.get("pruebas_no_soportadas", []) if "condicional" in str(t).lower()]
        resolved = [{"requested_test": t, "status": conditional["status"], "summary": conditional["summary"]} for t in requested] if conditional else []
        return {
            "available": True, "state": gov["estado_global"], "summary": gov["resumen_ejecutivo"], "metrics": gov["metricas_tesis"],
            "layer2": summary or None, "datasheet_markdown": gov.get("datasheet_markdown"), "conditional_resolution": resolved,
            "consistency": gov.get("consistencia_con_hallazgos"),
        }

    def finding_details(self, agent: str) -> dict[str, Any]:
        if not self.state:
            return {"ok": False, "reason": "todavía no se ejecutó la auditoría (`run_audit`)."}
        for finding in self.state.get("findings", []):
            if finding["agent"].lower() == agent.strip().lower():
                return {"ok": True, "agent": finding["agent"], "status": finding["status"], "reason": finding.get("reason"),
                        "measurements": finding["measurements"], "thresholds": finding["thresholds"], "limits": finding["limits"]}
        return {"ok": False, "reason": f"no hay hallazgo de '{agent}'.", "available": [f["agent"] for f in self.state.get("findings", [])]}

    # --- registro ---------------------------------------------------------------------------------------------------
    def record(self, name: str, args: dict[str, Any], result: dict[str, Any]) -> str:
        text = json.dumps(result, ensure_ascii=False, default=str)
        self.evidence.append(text)
        self.tool_log.append({"tool": name, "args": args, "ok": result.get("ok", True)})
        return text

    def save(self, path: str | Path, transcript: list[dict[str, str]], model: str = "") -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "fecha": datetime.now().isoformat(timespec="seconds"), "dataset": self.dataset_path, "modelo": model,
            "declaraciones_confirmadas": self.declarations, "utilidades_usadas": self.tool_log, "conversacion": transcript,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
        return path


_NUMBER = re.compile(r"(?<![\w.])(\d+(?:[.,]\d+)?)(\s?%)?")


def _matches(number: float, decimals: int, percent: bool, known: float) -> bool:
    """¿La cifra mostrada es `known` redondeada a sus decimales (o `known` expresado en porcentaje)?"""
    tolerance = 0.5 * 10 ** -decimals * 1.01
    if abs(number - known) <= tolerance:
        return True
    return (percent or decimals > 0) and abs(number / 100 - known) <= tolerance / 100


_THOUSANDS = re.compile(r"^[1-9]\d{0,2}(?:\.\d{3})+$")


def _acceptable(number: float, decimals: int, percent: bool, known: list[float]) -> bool:
    if decimals == 0 and not percent and (number <= 100 or 1900 <= number <= 2100):
        return True  # enteros pequeños (conteos como «3 sesgos»), el 100 de «de cada 100 personas» (el asistente debe traducir así las cifras) y años no se verifican
    return any(_matches(number, decimals, percent, k) for k in known)


def unverified_numbers(text: str, evidence: list[str]) -> list[str]:
    """Cifras del texto del asistente que NO aparecen en lo que devolvieron las utilidades (ni redondeadas, ni como porcentaje).
    «32.561» se acepta si 32561 aparece en los resultados (punto de miles) o si 32,561 aparece como decimal."""
    known = [float(m) for blob in evidence for m in re.findall(r"\d+(?:\.\d+)?", blob)]
    found = []
    for match in _NUMBER.finditer(text):
        raw, percent = match.group(1), bool(match.group(2))
        decimals = len(re.split(r"[.,]", raw)[1]) if re.search(r"[.,]", raw) else 0
        readings = [(float(raw.replace(",", ".")), decimals)]
        if _THOUSANDS.match(raw):
            readings.append((float(raw.replace(".", "")), 0))
        if not any(_acceptable(n, d, percent, known) for n, d in readings):
            found.append(match.group(0).strip())
    return found
