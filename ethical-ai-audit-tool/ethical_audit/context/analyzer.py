"""Análisis de contexto basado en normativas: piso determinista + refinamiento opcional con LLM.

El agente decide SOBRE pasajes recuperados de las normativas indexadas (`grounding.py`):
- El piso de riesgo del dominio se respalda con el texto exacto del Anexo III del Reglamento (UE)
  2024/1689 y se cita. No depende de ningún LLM.
- Con LLM (Gemini), el modelo recibe esos pasajes y DEBE citarlos. Una respuesta sin citas válidas
  (ids que no están entre los pasajes entregados) se RECHAZA y se conserva el resultado determinista.
- El LLM puede subir el riesgo, nunca bajarlo, ni "des-detectar" un antipatrón catalogado.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Optional

from ..knowledge.coverage import coverage_snapshot
from ..knowledge.retriever import Retriever, get_retriever
from ..llm.client import get_llm, is_llm_available
from ..ontology.enums import RiskLevel
from .grounding import GroundingBundle, build_grounding, excerpt, render_passages
from .knowledge_base import get_domain_entry, is_known_domain, render_knowledge_base
from .prompt import CONTEXT_AGENT_SYSTEM_PROMPT, build_context_user_prompt
from .schema import (
    DIM_BIAS, DIM_PRIVACY, FOCUS_DIMENSIONS, NOT_COVERED_DIMENSIONS, BiasHypothesis, BiasType, NormCitation,
    ProblemContextAnalysis, ProblemContextInput,
)
from .scope import ESCALATION_STATUS, IN_SCOPE, OUT_OF_SCOPE, ScopeDecision, classify_scope

logger = logging.getLogger(__name__)

_RISK_ORDER = {RiskLevel.LOW: 0, RiskLevel.MEDIUM: 1, RiskLevel.HIGH: 2, RiskLevel.CRITICAL: 3}


def max_risk(a: RiskLevel, b: RiskLevel) -> RiskLevel:
    return a if _RISK_ORDER[a] >= _RISK_ORDER[b] else b


_BIAS_NAMES = {"FRAMING": "de encuadre", "HISTORICAL": "histórico", "SELECTION": "de selección"}
_BIAS_DEFINITIONS = {
    "FRAMING": "lo que se mide podría no equivaler a lo que se quiere decidir",
    "HISTORICAL": "el valor registrado podría reflejar desigualdades o prejuicios pasados",
    "SELECTION": "el valor podría estar registrado solo para quien superó un filtro o decisión previa",
}


def _quote(text: str, start: int, end: int, margin: int = 25) -> str:
    """Fragmento LITERAL de `text` alrededor de [start, end), ampliado a límites de palabra."""
    lo, hi = max(0, start - margin), min(len(text), end + margin)
    while lo > 0 and not text[lo - 1].isspace():
        lo -= 1
    while hi < len(text) and not text[hi].isspace():
        hi += 1
    return text[lo:hi].strip()


def _rule_matches(inputs: ProblemContextInput) -> list[dict[str, Any]]:
    """
    Antipatrones del dominio cuyo vocabulario aparece en lo DECLARADO sobre Y (nombre de la columna o su descripción).
    Cada coincidencia lleva la evidencia textual (fragmentos literales de lo declarado) y los tipos de sesgo que
    activa (`bias_types`: uno o varios de FRAMING, HISTORICAL, SELECTION).
    """
    entry = get_domain_entry(inputs.application_domain)
    fields = (inputs.target_column, inputs.target_description)
    matches = []
    for pattern in entry["antipatterns"]:
        evidence = []
        for keyword in pattern["keywords"]:
            for text in fields:
                found = re.search(re.escape(keyword), text, re.IGNORECASE)
                if found:
                    evidence.append(_quote(text, found.start(), found.end()))
                    break
        if evidence:
            matches.append({"pattern": pattern, "evidence": list(dict.fromkeys(evidence))})
    return matches


def _rule_hypotheses(matches: list[dict[str, Any]]) -> list[BiasHypothesis]:
    """Una hipótesis por tipo de sesgo, evaluado de forma independiente por las reglas."""
    hypotheses = []
    for bias in BiasType:
        hits = [m for m in matches if bias.value in m["pattern"]["bias_types"]]
        if hits:
            text = " | ".join(dict.fromkeys(m["pattern"]["issue"] for m in hits))
            evidence = list(dict.fromkeys(e for m in hits for e in m["evidence"]))
        else:
            text = (
                "No apareció en lo declarado un antipatrón catalogado de este tipo (reglas por vocabulario). "
                "Eso NO lo descarta: la evaluación semántica requiere el modelo o revisión humana."
            )
            evidence = []
        hypotheses.append(BiasHypothesis(bias_type=bias, suspected=bool(hits), hypothesis=text, textual_evidence=evidence))
    return hypotheses


def _rule_plain(matches: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Versión en palabras simples de los antipatrones activados, por tipo de sesgo."""
    plain: dict[str, list[str]] = {bias.value: [] for bias in BiasType}
    for match in matches:
        for bias in match["pattern"]["bias_types"]:
            plain[bias].append(match["pattern"]["plain"])
    return {bias: list(dict.fromkeys(texts)) for bias, texts in plain.items()}


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def _declared_text(inputs: ProblemContextInput) -> str:
    """Todo lo que el auditor declaró, normalizado: es lo ÚNICO que puede servir de evidencia textual."""
    parts = [
        inputs.application_domain, inputs.intended_objective, inputs.target_column, inputs.target_description,
        inputs.sensitive_attribute, *inputs.proxy_feature_columns, *inputs.quasi_identifiers, *inputs.organizational_values,
    ]
    return _normalize_text(" ".join(p for p in parts if p))


def _in_declared(quote: str, declared: str) -> bool:
    """¿El fragmento citado aparece LITERALMENTE en lo declarado? (ignora mayúsculas, espacios y comillas de la cita)."""
    needle = _normalize_text(quote.strip(" «»\"'"))
    return len(needle) >= 3 and needle in declared


_RISK_IN_WORDS = {
    "LOW": "riesgo bajo",
    "MEDIUM": "riesgo medio",
    "HIGH": "riesgo ALTO",
    "CRITICAL": "riesgo CRÍTICO",
}
FICHA_NOTE = (
    "Esto es una ficha de contexto: describe cómo se entiende el problema y plantea sospechas. "
    "Sus alertas son hipótesis que deben verificarse con los datos; no son un veredicto sobre el dataset."
)


def _matched_plain(inputs: ProblemContextInput) -> list[str]:
    """Versión en palabras simples de los antipatrones detectados."""
    haystack = f"{inputs.target_column} {inputs.target_description}".lower()
    entry = get_domain_entry(inputs.application_domain)
    return [
        pattern["plain"]
        for pattern in entry["framing_antipatterns"]
        if any(keyword in haystack for keyword in pattern["keywords"])
    ]


def build_plain_context(inputs: ProblemContextInput, analysis: dict[str, Any], bundle: GroundingBundle) -> dict[str, Any]:
    """Explica el contexto sin jerga: qué se quiere decidir, qué se midió, qué sospechas hay y qué comprobar."""
    entry = get_domain_entry(inputs.application_domain)
    risk = analysis["normative_risk_category"]
    suspected = list(analysis.get("suspected_biases") or [])
    hypotheses = {h["bias_type"]: h for h in analysis.get("bias_hypotheses", [])}
    rule_plain = _rule_plain(_rule_matches(inputs))
    y, goal = inputs.target_column, inputs.intended_objective

    points = [
        f"Lo que se quiere decidir: «{goal}»",
        f"Lo que realmente está registrado en la columna «{y}»: {inputs.target_description or '(sin descripción)'}",
    ]
    for bias in suspected:
        line = f"⚠️ Sospecha de sesgo {_BIAS_NAMES[bias]} (a verificar con los datos): {_BIAS_DEFINITIONS[bias]}."
        if rule_plain[bias]:
            line += " " + " ".join(rule_plain[bias])
        evidence = hypotheses.get(bias, {}).get("textual_evidence") or []
        if evidence:
            line += " Evidencia en lo declarado: " + "; ".join(f"«{q}»" for q in evidence[:3]) + "."
        points.append(line)
    if not suspected:
        points.append(
            "No apareció señal de ninguno de los tres sesgos revisados (encuadre, histórico, selección) en lo declarado. "
            "Eso no los descarta: solo se revisó cómo está declarado el problema, no los datos."
        )
    points.append(
        f"Por el tipo de uso ({entry['label'].lower()}), la normativa lo clasifica como de {_RISK_IN_WORDS[risk]}: "
        "es la categoría del uso, no una evaluación de este dataset."
    )

    grounding = analysis.get("grounding", {})
    llm_status = grounding.get("llm_status")
    if llm_status == "error":
        points.append(
            "Atención: el modelo de lenguaje no respondió"
            + (f" ({grounding['llm_error']})" if grounding.get("llm_error") else "")
            + ". Esta ficha se basa SOLO en las reglas y puede pasar por alto sesgos que requieren juicio semántico."
        )
    elif llm_status == "rejected_no_valid_citations":
        points.append(
            "Atención: se descartó la respuesta del modelo de lenguaje porque no citó las normativas recuperadas. "
            "Esta ficha se basa SOLO en las reglas."
        )
    cited = len(grounding.get("citations", []))
    status = grounding.get("status")
    if status == "grounded":
        points.append(f"Esta evaluación se apoya en {cited} pasaje{'' if cited == 1 else 's'} de las normativas, que quedan citados en el informe técnico.")
    else:
        points.append("Atención: esta evaluación NO pudo apoyarse del todo en las normativas; trátala como orientativa y revísala con un especialista.")

    norms = [entry["norm_plain"]] if entry.get("norm_plain") and bundle.risk_evidence else []
    if not norms:
        norms = ["No se pudo verificar en las normativas disponibles cómo se clasifica este tipo de uso; hay que revisarlo manualmente."]
    norms.append(entry["scope_note"]) if entry.get("norm_chunk_ids") else None

    checks = []
    if inputs.sensitive_attribute:
        checks.append(f"Comparar qué porcentaje de cada grupo de «{inputs.sensitive_attribute}» recibe el resultado favorable en «{y}».")
    candidates = [c for c in (*inputs.proxy_feature_columns, *inputs.quasi_identifiers) if c != inputs.sensitive_attribute]
    if candidates and inputs.sensitive_attribute:
        cols = ", ".join(f"«{c}»" for c in dict.fromkeys(candidates))
        checks.append(f"Revisar si {cols} permiten adivinar «{inputs.sensitive_attribute}»; si es así, funcionan como sustituto.")
    if "FRAMING" in suspected:
        checks.append(f"Comprobar si «{y}» refleja de verdad «{goal}» o solo un sustituto.")
    if "HISTORICAL" in suspected:
        checks.append(f"Contrastar «{y}» con una medida de «{goal}» que no dependa de decisiones o resultados pasados, y comparar sus tasas entre grupos.")
    if "SELECTION" in suspected:
        checks.append(f"Determinar para qué filas existe «{y}» y qué filtro o decisión previa las seleccionó; compararlas con la población completa si se dispone de ella.")

    names = ", ".join(_BIAS_NAMES[b] for b in suspected)
    headline = (
        f"Posibles sesgos a verificar con los datos: {names}. Además, la normativa clasifica este tipo de uso como de {_RISK_IN_WORDS[risk]}."
        if suspected else f"La normativa clasifica este tipo de uso como de {_RISK_IN_WORDS[risk]}."
    )
    return {
        "title": "Lo que se quiere decidir frente a lo que realmente se registró",
        "note": FICHA_NOTE,
        "headline": headline,
        "points": points,
        "norms": norms,
        "what_to_check": checks,
    }


def _profiler_instructions(inputs: ProblemContextInput, suspected: set[str]) -> list[str]:
    """Instrucciones deterministas para el Data Profiler, según las columnas declaradas y los sesgos sospechados."""
    y = inputs.target_column
    instructions: list[str] = []
    if inputs.sensitive_attribute:
        s = inputs.sensitive_attribute
        instructions.append(
            f"Calcular el Disparate Impact de '{y}' cruzado con el atributo protegido '{s}' "
            "(y la prueba chi-cuadrado de independencia)."
        )
        instructions.append(
            f"Calcular la tasa de '{y}' por subgrupo de '{s}' y comparar contra la tasa global "
            "para ver si Y penaliza a algún grupo."
        )
    candidates = [
        c for c in (*inputs.proxy_feature_columns, *inputs.quasi_identifiers) if c != inputs.sensitive_attribute
    ]
    if candidates:
        cols = ", ".join(f"'{c}'" for c in dict.fromkeys(candidates))
        target = f"'{inputs.sensitive_attribute}'" if inputs.sensitive_attribute else "los atributos protegidos"
        instructions.append(
            f"Evaluar la información mutua o correlación entre {target} y las variables proxy candidatas: {cols}."
        )
    if "FRAMING" in suspected:
        instructions.append(
            f"[FRAMING] Verificar si '{y}' sustituye al objetivo real: contrastar '{y}' con cualquier columna que "
            f"mida directamente '{inputs.intended_objective}' y reportar la discrepancia."
        )
    if "HISTORICAL" in suspected:
        instructions.append(
            f"[HISTORICAL] Contrastar las diferencias de '{y}' entre grupos con desigualdades históricas conocidas del "
            f"dominio y, si existe, con una medida de '{inputs.intended_objective}' independiente de decisiones pasadas."
        )
    if "SELECTION" in suspected:
        instructions.append(
            f"[SELECTION] Determinar para qué filas existe '{y}' y qué filtro o decisión previa las seleccionó; comparar "
            "la composición de esas filas con la de la población completa, si está disponible."
        )
    return instructions


def build_baseline_analysis(inputs: ProblemContextInput, bundle: Optional[GroundingBundle] = None) -> ProblemContextAnalysis:
    """
    Análisis determinista: piso de riesgo del dominio respaldado por el texto del Anexo III (citado) y una hipótesis
    por tipo de sesgo según los antipatrones por vocabulario. Es el resultado final sin LLM y el piso con LLM.
    """
    bundle = bundle or GroundingBundle()
    entry = get_domain_entry(inputs.application_domain)
    matches = _rule_matches(inputs)
    hypotheses = _rule_hypotheses(matches)
    suspected = {h.bias_type.value for h in hypotheses if h.suspected}

    notes: list[str] = []
    citations: list[NormCitation] = []
    for chunk in bundle.risk_evidence:
        notes.append(f"[{chunk.citation}] {excerpt(chunk.text)}")
        citations.append(NormCitation(chunk_id=chunk.chunk_id, supports="Piso de riesgo del dominio (alto riesgo, Anexo III)."))
    if entry["norm_chunk_ids"] and not bundle.risk_evidence:
        notes.append(
            "Piso de riesgo NO verificado: los pasajes del Anexo III no están en las normativas indexadas "
            "(base_de_conocimiento/)."
        )
    notes.append(entry["scope_note"])
    if not is_known_domain(inputs.application_domain):
        notes.append(f"Dominio '{inputs.application_domain}' no catalogado: riesgo asignado por defecto.")

    # Solo las dos dimensiones de Hoyos en las que se especializa el proyecto.
    dimensions = []
    if inputs.sensitive_attribute or suspected:
        dimensions.append(DIM_BIAS)
    if inputs.quasi_identifiers:
        dimensions.append(DIM_PRIVACY)

    if suspected:
        summary = (
            f"Intención declarada (Y*): '{inputs.intended_objective}'. Variable registrada (Y): "
            f"'{inputs.target_column}'. Sospechas por vocabulario: sesgo "
            + ", ".join(_BIAS_NAMES[t] for t in (b.value for b in BiasType) if t in suspected) + "."
        )
    else:
        summary = (
            f"No se detectó un antipatrón catalogado entre Y* ('{inputs.intended_objective}') y "
            f"Y ('{inputs.target_column}'). Esto NO descarta ningún sesgo: la evaluación semántica "
            "requiere el LLM o revisión humana."
        )

    return ProblemContextAnalysis(
        bias_hypotheses=hypotheses,
        normative_risk_category=entry["baseline_risk"],
        hypothesis_summary=summary,
        affected_dimensions=dimensions,
        domain_compliance_notes=notes,
        instructions_for_data_profiler=_profiler_instructions(inputs, suspected),
        chain_of_thought_summary=(
            f"Análisis determinista: dominio '{inputs.application_domain}' -> piso "
            f"{entry['baseline_risk'].value} respaldado por {len(bundle.risk_evidence)} pasaje(s) del Anexo III; "
            f"{len(matches)} antipatrón(es) por vocabulario en lo declarado sobre Y."
        ),
        citations=citations,
    )


def _render_inputs(inputs: ProblemContextInput) -> str:
    return "\n".join(
        [
            f"Dominio de aplicación: {inputs.application_domain}",
            f"Y* (intención del negocio): {inputs.intended_objective}",
            f"Y (columna objetivo): {inputs.target_column}",
            f"Descripción de Y: {inputs.target_description or '(no provista)'}",
            f"Atributo protegido: {inputs.sensitive_attribute or '(no declarado)'}",
            f"Columnas proxy candidatas: {', '.join(inputs.proxy_feature_columns) or '(ninguna)'}",
            f"Cuasi-identificadores: {', '.join(inputs.quasi_identifiers) or '(ninguno)'}",
            f"Valores organizacionales: {'; '.join(inputs.organizational_values) or '(no declarados)'}",
        ]
    )


def _normalize_id(chunk_id: str) -> str:
    """El LLM suele devolver el id tal como se le muestra, con corchetes o comillas: se limpia antes de validar."""
    return chunk_id.strip().strip("[]`'\" ").strip()


def _citation_records(citations: list[NormCitation], bundle: GroundingBundle) -> list[dict[str, str]]:
    records = []
    for citation in citations:
        chunk = bundle.resolve(citation.chunk_id)
        if chunk is None:
            continue
        records.append(
            {
                "chunk_id": chunk.chunk_id,
                "standard": chunk.standard,
                "clause": chunk.clause,
                "kind": chunk.kind,
                "supports": citation.supports,
                "excerpt": excerpt(chunk.text),
            }
        )
    return records


def _grounding_report(
    inputs: ProblemContextInput,
    bundle: GroundingBundle,
    valid: list[NormCitation],
    rejected: list[str],
    llm_status: str,
) -> dict[str, Any]:
    entry = get_domain_entry(inputs.application_domain)
    floor_missing = bool(entry["norm_chunk_ids"]) and not bundle.risk_evidence
    if not valid:
        status = "ungrounded"
    elif rejected or floor_missing:
        status = "partial"
    else:
        status = "grounded"
    facet_of = {cid: facet for facet, ids in bundle.facets.items() for cid in ids}
    return {
        "status": status,
        "llm_status": llm_status,
        "retrieval_backend": bundle.backend,
        "risk_floor_evidence": [c.chunk_id for c in bundle.risk_evidence],
        "citations": _citation_records(valid, bundle),
        "rejected_citations": rejected,
        "retrieved_passages": [
            {
                "chunk_id": cid,
                "standard": hit.chunk.standard,
                "clause": hit.chunk.clause,
                "kind": hit.chunk.kind,
                "facet": facet_of.get(cid, ""),
                "score": round(hit.score, 4),
            }
            for cid, hit in bundle.passages.items()
        ],
    }


def _coverage_audit(decision: ScopeDecision, bundle: Optional[GroundingBundle]) -> dict[str, Any]:
    """Qué normas hay, cuáles se consultaron y cuáles NO pueden respaldar esta decisión."""
    snapshot = coverage_snapshot()
    consulted = sorted({c.standard for c in bundle.all_chunks()}) if bundle else (
        ["EU_AI_ACT"] if decision.suggested_annex_points else []
    )
    limitations = [
        "El agente solo clasifica el riesgo de los usos que caen en las áreas de alto riesgo del Anexo III del Reglamento (UE) 2024/1689; fuera de ellas no asigna un nivel de riesgo.",
        "La cobertura normativa es el Reglamento de la UE y marcos internacionales (NIST, IEEE, ISO); no incluye normas locales o sectoriales.",
        "La validación de citas comprueba que el pasaje exista entre los recuperados, no que respalde la afirmación.",
        "El agente emite una ficha de contexto con hipótesis a verificar con los datos, no un veredicto sobre el dataset.",
        "Del marco de Hoyos (2025) el agente solo se especializa en «" + FOCUS_DIMENSIONS[0] + "» y «" + FOCUS_DIMENSIONS[1]
        + "»; no cubre «" + NOT_COVERED_DIMENSIONS[0] + "» ni «" + NOT_COVERED_DIMENSIONS[1] + "».",
    ]
    limitations += [f"{a['label']}: {a['note']}" for a in snapshot["available"] if a["note"].upper().startswith("ADVERTENCIA")]
    limitations += [f"No disponible en disco: {m['label']}." for m in snapshot["missing_from_disk"]]
    return {
        "scope_status": decision.status,
        "classification_basis": decision.basis,
        "domain_resolved_as": decision.domain_key,
        "annex_iii_points": [c.clause for c in (bundle.risk_evidence if bundle else [])],
        "norms_available": snapshot["available"],
        "norms_consulted": consulted,
        "norms_missing_from_disk": snapshot["missing_from_disk"],
        "norms_not_yet_indexed": snapshot["not_yet_indexed"],
        "hoyos_dimensions": {"especializacion": list(FOCUS_DIMENSIONS), "no_cubiertas": list(NOT_COVERED_DIMENSIONS)},
        "limitations": limitations,
    }


def _coverage_note(audit: dict[str, Any]) -> str:
    """Una línea en palabras simples sobre en qué normas se apoyó la ficha y cuáles faltan."""
    labels = {a["standard"]: a["label"] for a in audit["norms_available"]}
    consulted = ", ".join(labels.get(s, s) for s in audit["norms_consulted"]) or "ninguna"
    missing = [m["label"] for m in audit["norms_missing_from_disk"]]
    text = f"Normas consultadas: {consulted}."
    warnings = [
        f"{a['label']}: {a['note'].split(':', 1)[1].strip()}"
        for a in audit["norms_available"]
        if a["standard"] in audit["norms_consulted"] and a["note"].upper().startswith("ADVERTENCIA")
    ]
    if warnings:
        text += " Advertencia: " + " ".join(warnings)
    if missing:
        text += f" No estaban disponibles en esta ejecución: {', '.join(missing)}."
    h = audit["hoyos_dimensions"]
    text += (
        f" Del marco de Hoyos, el agente se especializa en «{h['especializacion'][0]}» y «{h['especializacion'][1]}»; "
        f"no cubre «{h['no_cubiertas'][0]}» ni «{h['no_cubiertas'][1]}»."
    )
    text += " Aún no incorporadas: " + "; ".join(audit["norms_not_yet_indexed"]) + "."
    return text


def _attach_scope(result: dict[str, Any], decision: ScopeDecision, bundle: GroundingBundle) -> dict[str, Any]:
    audit = _coverage_audit(decision, bundle)
    result["scope_status"] = IN_SCOPE
    result["human_escalation"] = {"required": False}
    result["coverage_audit"] = audit
    result["plain_language"]["coverage_note"] = _coverage_note(audit)
    return result


def _out_of_scope_result(inputs: ProblemContextInput, decision: ScopeDecision) -> dict[str, Any]:
    """Ficha NEUTRA: sin nivel de riesgo, sin juicio sobre el encuadre y sin llamar al LLM."""
    audit = _coverage_audit(decision, None)
    hints = [f"{h['clause']} (similitud {h['similarity']})" for h in decision.suggested_annex_points]
    y, goal = inputs.target_column, inputs.intended_objective
    checks = []
    if inputs.sensitive_attribute:
        checks.append(f"Comparar qué porcentaje de cada grupo de «{inputs.sensitive_attribute}» recibe el resultado favorable en «{y}».")
    checks.append("Describir el uso con más precisión (o elegir uno de los dominios catalogados) y volver a ejecutar, o evaluarlo con una persona especialista.")
    plain = {
        "title": "El agente no puede clasificar este caso",
        "note": FICHA_NOTE,
        "headline": "Fuera de cobertura: el agente no puede clasificar el riesgo de este uso. Requiere evaluación cualitativa humana.",
        "points": [
            decision.reason,
            "Por eso no se asigna un nivel de riesgo: no se quiere dar una falsa tranquilidad ni una falsa alarma.",
            f"Lo que se quiere decidir: «{goal}»",
            f"Lo que realmente está registrado en la columna «{y}»: {inputs.target_description or '(sin descripción)'}",
            "No se evaluó si lo registrado refleja lo que se quiere decidir: en este caso requiere criterio humano.",
        ],
        "norms": (
            ["Apartados del Anexo III parecidos (solo como pista para quien revise; NO es una clasificación): " + "; ".join(hints) + "."]
            if hints else ["No se encontró ningún apartado del Anexo III parecido."]
        ),
        "what_to_check": checks,
        "coverage_note": _coverage_note(audit),
    }
    return {
        "scope_status": OUT_OF_SCOPE,
        "framing_bias_suspected": None,
        "suspected_biases": None,  # None = no evaluado (no confundir con [] = evaluado y sin sospechas)
        "bias_hypotheses": [],
        "normative_risk_category": None,
        "hypothesis_summary": "No evaluado: el uso está fuera de la cobertura del agente.",
        "affected_dimensions": [],
        "domain_compliance_notes": [decision.reason],
        "instructions_for_data_profiler": _profiler_instructions(inputs, set()),
        "chain_of_thought_summary": f"Fuera de cobertura ({decision.basis}): no se asigna riesgo ni se consulta al LLM; se escala a revisión humana.",
        "citations": [],
        "human_escalation": {
            "required": True,
            "status": ESCALATION_STATUS,
            "reason": decision.reason,
            "candidate_areas": decision.candidate_areas,
            "suggested_annex_iii_points": decision.suggested_annex_points,
        },
        "decision_trace": {"rules": None, "llm": None, "llm_suspicions_dropped": {}, "final": {"suspected_biases": None, "normative_risk_category": None}},
        "coverage_audit": audit,
        "grounding": {
            "status": "not_applicable", "llm_status": "skipped_out_of_scope", "retrieval_backend": "none",
            "risk_floor_evidence": [], "citations": [], "rejected_citations": [], "retrieved_passages": [],
        },
        "plain_language": plain,
    }


def analyze_problem_context(
    inputs: ProblemContextInput,
    retriever: Optional[Retriever] = None,
    *,
    use_llm: Optional[bool] = None,
    use_norms: bool = True,
    require_citations: bool = True,
) -> tuple[dict[str, Any], str]:
    """
    Devuelve `(análisis, fuente)`. Primero decide el ALCANCE: si el uso no está en una de las áreas catalogadas
    del Anexo III, emite una ficha neutra `OUT_OF_SCOPE` (fuente `'out_of_scope'`) sin riesgo ni LLM. Si lo
    está, fuente `'llm+normativas'` o `'deterministic_baseline'`, con `grounding` (citas verificadas, pasajes
    recuperados y estado) y `coverage_audit`. Nunca lanza por fallos del LLM ni de la recuperación.

    Los parámetros solo existen para EVALUAR qué aporta cada componente (ablación); el uso normal no los toca:
    `use_llm` (None = según haya clave), `use_norms=False` no recupera pasajes ni se los da al LLM, y
    `require_citations=False` acepta la respuesta del LLM aunque no cite pasajes.
    """
    decision = classify_scope(inputs)
    if decision.status == OUT_OF_SCOPE:
        return _out_of_scope_result(inputs, decision), "out_of_scope"
    return _analyze_in_scope(inputs, retriever, decision, use_llm, use_norms, require_citations)


def _trace(
    rules: ProblemContextAnalysis, llm: Optional[ProblemContextAnalysis], final: dict[str, Any],
    dropped: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    """Qué decidió cada componente por separado (reglas, LLM) y qué quedó al fusionarlos, por tipo de sesgo."""
    side = lambda a: None if a is None else {  # noqa: E731
        "suspected_biases": [b.value for b in a.suspected_biases],
        "normative_risk_category": a.normative_risk_category.value,
    }
    return {
        "rules": side(rules),
        "llm": side(llm),
        "llm_suspicions_dropped": dropped or {},
        "final": {"suspected_biases": final["suspected_biases"], "normative_risk_category": final["normative_risk_category"]},
    }


def _as_result(model: ProblemContextAnalysis) -> dict[str, Any]:
    """Serializa la ficha y añade el booleano derivado de compatibilidad `framing_bias_suspected`."""
    result = model.model_dump(mode="json")
    result["framing_bias_suspected"] = BiasType.FRAMING.value in result["suspected_biases"]
    return result


def _analyze_in_scope(
    inputs: ProblemContextInput, retriever: Optional[Retriever], decision: ScopeDecision,
    use_llm: Optional[bool] = None, use_norms: bool = True, require_citations: bool = True,
) -> tuple[dict[str, Any], str]:
    if use_norms:
        retriever = retriever if retriever is not None else get_retriever()
    else:
        retriever = None  # ablación: sin recuperación (el piso del Anexo III sigue siendo evidencia exacta, no recuperada)
    bundle = build_grounding(inputs, retriever)
    baseline = build_baseline_analysis(inputs, bundle)
    floor = baseline.normative_risk_category

    def deterministic(
        llm_status: str, rejected: Optional[list[str]] = None, llm_error: Optional[str] = None
    ) -> tuple[dict[str, Any], str]:
        result = _as_result(baseline)
        result["grounding"] = _grounding_report(inputs, bundle, baseline.citations, rejected or [], llm_status)
        result["grounding"]["llm_error"] = llm_error
        result["plain_language"] = build_plain_context(inputs, result, bundle)
        result["decision_trace"] = _trace(baseline, None, result)
        return _attach_scope(result, decision, bundle), "deterministic_baseline"

    llm_enabled = is_llm_available() if use_llm is None else (use_llm and is_llm_available())
    if not llm_enabled:
        return deterministic("unavailable")

    try:
        structured_llm = get_llm().with_structured_output(ProblemContextAnalysis)
        llm_result: ProblemContextAnalysis = structured_llm.invoke(
            [
                ("system", CONTEXT_AGENT_SYSTEM_PROMPT),
                (
                    "human",
                    build_context_user_prompt(
                        inputs_block=_render_inputs(inputs),
                        knowledge_base_block=render_knowledge_base(inputs.application_domain),
                        retrieved_norms_block=(
                            render_passages(bundle) if use_norms
                            else "(sin pasajes: en esta configuración no hay normativas disponibles; decide con tu conocimiento y deja `citations` vacío)"
                        ),
                        risk_floor=floor.value,
                    ),
                ),
            ]
        )
    except Exception as exc:  # noqa: BLE001 - degradar, nunca romper la auditoría
        logger.warning("analyze_problem_context: fallo del LLM, se usa el análisis determinista.", exc_info=True)
        quota = "RESOURCE_EXHAUSTED" in str(exc) or "429" in str(exc)
        return deterministic("error", llm_error="límite de uso del servicio (cuota)" if quota else type(exc).__name__)

    citable = bundle.citable_ids
    declared = _declared_text(inputs)

    def split_citations(cites: list[NormCitation]) -> tuple[list[NormCitation], list[str]]:
        normalized = [NormCitation(chunk_id=_normalize_id(c.chunk_id), supports=c.supports) for c in cites]
        return [c for c in normalized if c.chunk_id in citable], [c.chunk_id for c in normalized if c.chunk_id not in citable]

    top_valid, rejected = split_citations(llm_result.citations)
    rules_by_type = {h.bias_type: h for h in baseline.bias_hypotheses}
    merged_hypotheses: list[BiasHypothesis] = []
    hypothesis_citations: list[NormCitation] = []
    dropped: dict[str, str] = {}
    for h in llm_result.bias_hypotheses:
        valid_here, rejected_here = split_citations(h.citations)
        rejected += rejected_here
        hypothesis_citations += valid_here
        rules_h = rules_by_type[h.bias_type]
        evidence_ok = [q for q in h.textual_evidence if _in_declared(q, declared)]
        llm_suspects = h.suspected
        # Regla estricta de evidencia: una sospecha del modelo solo cuenta si cita lo DECLARADO (verificado
        # literalmente) y si tiene respaldo normativo (o ya la sospechan las reglas).
        if llm_suspects and not evidence_ok:
            dropped[h.bias_type.value], llm_suspects = "sin evidencia textual verificable en lo declarado", False
        elif llm_suspects and not valid_here and not rules_h.suspected:
            dropped[h.bias_type.value], llm_suspects = "sin cita normativa válida", False
        final_suspected = rules_h.suspected or llm_suspects
        if final_suspected:
            text = " | ".join(dict.fromkeys([*([rules_h.hypothesis] if rules_h.suspected else []), *([h.hypothesis] if llm_suspects else [])]))
        else:
            text = h.hypothesis + (f" (sospecha del modelo descartada: {dropped[h.bias_type.value]})" if h.bias_type.value in dropped else "")
        merged_hypotheses.append(
            BiasHypothesis(
                bias_type=h.bias_type, suspected=final_suspected, hypothesis=text,
                textual_evidence=list(dict.fromkeys([*rules_h.textual_evidence, *(evidence_ok if llm_suspects else [])])),
                citations=list({c.chunk_id: c for c in valid_here}.values()),
            )
        )

    valid = list({c.chunk_id: c for c in [*top_valid, *hypothesis_citations]}.values())
    rejected = list(dict.fromkeys(rejected))  # las citas inválidas pueden repetirse entre el nivel global y el de cada hipótesis
    if not valid and require_citations:
        logger.warning("analyze_problem_context: respuesta del LLM sin citas válidas; se rechaza (%s).", rejected)
        return deterministic("rejected_no_valid_citations", rejected)

    all_citations = list({c.chunk_id: c for c in [*baseline.citations, *valid]}.values())
    final_types = {h.bias_type.value for h in merged_hypotheses if h.suspected}
    merged = ProblemContextAnalysis(
        bias_hypotheses=merged_hypotheses,
        # El LLM no puede bajar el riesgo normativo del dominio.
        normative_risk_category=max_risk(llm_result.normative_risk_category, floor),
        hypothesis_summary=llm_result.hypothesis_summary,
        affected_dimensions=list(dict.fromkeys([*baseline.affected_dimensions, *llm_result.affected_dimensions])),
        domain_compliance_notes=list(dict.fromkeys([*baseline.domain_compliance_notes, *llm_result.domain_compliance_notes])),
        instructions_for_data_profiler=list(
            dict.fromkeys([*llm_result.instructions_for_data_profiler, *_profiler_instructions(inputs, final_types)])
        ),
        chain_of_thought_summary=llm_result.chain_of_thought_summary,
        citations=all_citations,
    )
    result = _as_result(merged)
    result["grounding"] = _grounding_report(inputs, bundle, all_citations, rejected, "accepted")
    result["plain_language"] = build_plain_context(inputs, result, bundle)
    result["decision_trace"] = _trace(baseline, llm_result, result, dropped)
    return _attach_scope(result, decision, bundle), "llm+normativas"
