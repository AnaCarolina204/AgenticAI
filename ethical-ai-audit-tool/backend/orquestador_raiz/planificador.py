"""Plan de la auditoría: qué se puede evaluar con lo declarado, qué no y qué declaración lo desbloquearía. Es determinista y se calcula ANTES de ejecutar.

No cambia qué agentes corren (todos corren, y cada uno explica por qué no puede si no puede): anticipa el resultado de esa decisión y lo hace visible, para que la persona
sepa qué falta declarar y no descubra al final un «no concluyente». Las condiciones de cada agente son las que ese agente lee de las declaraciones; una prueba comprueba que
no se desfasan del código de los agentes.

Estados: `lista` (tiene lo que necesita), `limitada` (corre, pero cubre menos de lo posible), `bloqueada` (sin una declaración imprescindible: saldrá «no concluyente» o se omitirá),
`desconectada` (módulo opcional apagado) y `depende_del_modelo` (necesita el plan de la Capa 1, que solo entrega el modelo de lenguaje).
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

from ..esquemas.declaraciones import LAYER1_REQUIRED
from ..nucleo.modulos import MODULES, normalize as normalize_modules

BIAS_BASE = ("target_column", "sensitive_attribute", "favorable_outcome")

# agent -> (dimensión, qué hace, declaraciones imprescindibles, declaraciones que amplían lo que cubre, qué pasa si faltan las imprescindibles)
SPECS: list[dict[str, Any]] = [
    {"agent": "context_agent", "dimension": "Capa 1 · contexto", "does": "Clasifica el uso (Anexo III) y plantea hipótesis de sesgo a partir de lo declarado.",
     "requires": LAYER1_REQUIRED, "optional": ("sensitive_attribute",), "if_missing": "El nodo se omite: sin dominio declarado no hay ficha de contexto."},
    {"agent": "disparity_agent", "dimension": "Sesgos · histórico", "does": "Compara la tasa del resultado favorable entre grupos.",
     "requires": BIAS_BASE, "optional": ("reference_group",), "if_missing": "Sale «no concluyente» y dice qué falta."},
    {"agent": "conditional_disparity_agent", "dimension": "Sesgos · histórico", "does": "Repite la comparación controlando por los factores que declares legítimos.",
     "requires": (*BIAS_BASE, "legitimate_factors"), "optional": (), "if_missing": "Sale «no concluyente»: sin factores legítimos no se puede controlar."},
    {"agent": "error_disparity_agent", "dimension": "Sesgos · medición/encuadre", "does": "Compara los errores de la decisión (TPR y FPR) entre grupos contra un resultado real.",
     "requires": (*BIAS_BASE, "ground_truth_column", "ground_truth_positive"), "optional": ("reference_group",), "if_missing": "Sale «no concluyente»: sin resultado real no se pueden medir errores."},
    {"agent": "missingness_agent", "dimension": "Sesgos · selección", "does": "Mira de qué depende que Y esté registrada (filas sin Y).",
     "requires": ("target_column",), "optional": ("sensitive_attribute",), "if_missing": "Sale «no concluyente».",
     "note": "Solo es concluyente si el archivo tiene filas sin Y; eso no se sabe hasta correrlo."},
    {"agent": "reidentification_agent", "dimension": "Privacidad · reidentificación", "does": "Mide k-anonimato sobre los cuasi-identificadores y busca identificadores directos.",
     "requires": (), "optional": ("quasi_identifiers", "sensitive_attribute", "k_threshold"), "if_missing": "",
     "limited_without": ("quasi_identifiers",), "limited_note": "Sin cuasi-identificadores solo busca identificadores directos por nombre o forma; no mide k."},
    {"agent": "minimization_agent", "dimension": "Privacidad · minimización", "does": "Contrasta las columnas presentes con las que declaras necesarias para el modelo.",
     "requires": ("necessary_columns",), "optional": ("quasi_identifiers", "legitimate_factors", "target_column", "ground_truth_column", "sensitive_attribute"), "if_missing": "Sale «no concluyente»: el sistema no elige por su cuenta qué columnas necesita el modelo."},
    {"agent": "quantitative_evaluator", "dimension": "Capa 2 · pruebas cuantitativas", "does": "Ejecuta con los datos el plan de pruebas que arma la Capa 1.",
     "requires": (), "optional": (), "if_missing": "", "needs_model_plan": True},
    {"agent": "mitigation_agent", "dimension": "Sesgos · mitigación (módulo)", "does": "Si hay una brecha, propone reponderar los registros por grupo y resultado antes de entrenar; no cambia los datos ni mide el efecto en un modelo.",
     "requires": ("target_column", "sensitive_attribute", "favorable_outcome"), "optional": ("reference_group",),
     "if_missing": "Sale «no concluyente»: sin esas declaraciones no se sabe si hay brecha que mitigar.", "module": "mitigation"},
    {"agent": "qi_sensitivity_agent", "dimension": "Privacidad · sensibilidad a los cuasi-identificadores (módulo)", "does": "Recalcula k quitando un cuasi-identificador por vez, para ver cuánto depende el riesgo del conjunto declarado.",
     "requires": ("quasi_identifiers",), "optional": ("k_threshold",),
     "if_missing": "Sale «no concluyente»: hacen falta al menos dos cuasi-identificadores declarados; el sistema no los elige por su cuenta.", "module": "qi_sensitivity"},
    {"agent": "l_diversity_agent", "dimension": "Privacidad · diversidad-l (módulo)", "does": "Busca grupos de registros que comparten el mismo valor de un atributo sensible (ataque de homogeneidad).",
     "requires": ("quasi_identifiers", "privacy_sensitive_attribute"), "optional": ("l_threshold",),
     "if_missing": "Sale «no concluyente»: sin cuasi-identificadores y sin el atributo sensible declarado no hay grupos ni valor que proteger. El atributo sensible de privacidad no es el protegido de los sesgos.", "module": "l_diversity"},
    {"agent": "anonymization_simulation_agent", "dimension": "Privacidad · simulación de anonimización (módulo)", "does": "Calcula qué k se alcanzaría suprimiendo las clases pequeñas o agrupando columnas numéricas en rangos, y cuántos registros se pierden; no cambia los datos.",
     "requires": ("quasi_identifiers",), "optional": ("k_threshold", "generalization_bins"),
     "if_missing": "Sale «no concluyente»: sin cuasi-identificadores no hay k que mejorar.", "module": "anonymization_simulation"},
    {"agent": "explainability_agent", "dimension": "Explicabilidad (módulo)", "does": "Mide qué tan documentado está el dataset y deja la huella de la auditoría.",
     "requires": (), "optional": ("data_origin", "known_limitations", "dataset_creator", "dataset_funder", "dataset_source_reference", "collection_consent", "collection_ethics_review", "dataset_unsuitable_uses"), "if_missing": "", "module": "explainability",
     "limited_without": ("data_origin", "known_limitations", "dataset_creator", "dataset_funder", "dataset_source_reference", "collection_consent", "collection_ethics_review", "dataset_unsuitable_uses"), "limited_note": "Sin origen, limitaciones, creador, financiador, fuente, consentimiento, revisión ética o usos no recomendados declarados reporta esas secciones como vacías."},
    {"agent": "governance_risk_agent", "dimension": "Gobernanza (módulo)", "does": "Comprueba que estén declarados responsable, políticas y condiciones del art. 10(5), y arma el registro de riesgos.",
     "requires": (), "optional": ("accountable_party", "human_oversight", "policies", "audit_scope", "art10_5_conditions"), "if_missing": "", "module": "governance",
     "limited_without": ("accountable_party", "policies", "audit_scope"), "limited_note": "Sin esas declaraciones las reporta como faltantes."},
]


def _declared(declarations: Mapping[str, Any], field: str) -> bool:
    value = declarations.get(field)
    return value not in (None, "", [], ())


def plan_de_auditoria(declarations: Mapping[str, Any], modules: Optional[Mapping[str, bool]] = None, llm_available: bool = False) -> dict[str, Any]:
    enabled = normalize_modules(modules)
    steps = []
    for spec in SPECS:
        missing = [f for f in spec["requires"] if not _declared(declarations, f)]
        absent_optional = [f for f in spec["optional"] if not _declared(declarations, f)]
        module = spec.get("module")
        status, why = "lista", ""
        if module and not enabled.get(module, True):
            status, why = "desconectada", f"El módulo «{MODULES[module]['label']}» está desconectado: sus criterios no se evaluarán."
            missing = []
        elif missing:
            status, why = "bloqueada", spec["if_missing"]
        elif spec.get("needs_model_plan"):
            if llm_available:
                status, why = "lista", "Necesita el plan de la Capa 1: lo entrega el modelo de lenguaje, que hoy responde."
            else:
                status, why = "depende_del_modelo", "Necesita el plan de la Capa 1, que solo entrega el modelo de lenguaje (no hay clave configurada). Sin él tampoco hay dictamen."
        elif spec.get("limited_without") and all(f in absent_optional for f in spec["limited_without"]):
            status, why = "limitada", spec["limited_note"]
        steps.append({
            "agent": spec["agent"], "dimension": spec["dimension"], "does": spec["does"], "status": status, "why": why or spec.get("note", ""),
            "missing_required": missing, "missing_optional": [f for f in absent_optional if f not in missing], "note": spec.get("note", ""),
        })
    counts: dict[str, int] = {}
    for s in steps:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    can_run = not any(s["agent"] == "context_agent" and s["status"] == "bloqueada" for s in steps)
    return {
        "steps": steps, "counts": counts, "can_run": can_run,
        "to_unlock": sorted({f for s in steps if s["status"] == "bloqueada" for f in s["missing_required"]}),
        "note": "Es una anticipación, no una promesa: todos los agentes corren y cada uno explica por qué no puede si no puede. Algunos resultados (por ejemplo «faltantes») dependen de los datos y no se saben hasta ejecutar.",
    }


def audit_planner_node(state) -> dict:
    """Nodo del grafo: deja el plan en el estado para que el informe lo muestre junto a lo que realmente pasó."""
    from ..nucleo.configuracion import llm_disponible

    return {"audit_plan": plan_de_auditoria(state.dataset_metadata, state.optional_modules, llm_disponible())}
