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
from typing import Any, Optional

from ..knowledge.coverage import coverage_snapshot
from ..knowledge.retriever import Retriever, get_retriever
from ..llm.client import get_llm, is_llm_available
from ..ontology.enums import RiskLevel
from .grounding import GroundingBundle, build_grounding, excerpt, render_passages
from .knowledge_base import get_domain_entry, is_known_domain, render_knowledge_base
from .prompt import CONTEXT_AGENT_SYSTEM_PROMPT, build_context_user_prompt
from .schema import NormCitation, ProblemContextAnalysis, ProblemContextInput
from .scope import ESCALATION_STATUS, IN_SCOPE, OUT_OF_SCOPE, ScopeDecision, classify_scope

logger = logging.getLogger(__name__)

_RISK_ORDER = {RiskLevel.LOW: 0, RiskLevel.MEDIUM: 1, RiskLevel.HIGH: 2, RiskLevel.CRITICAL: 3}


def max_risk(a: RiskLevel, b: RiskLevel) -> RiskLevel:
    return a if _RISK_ORDER[a] >= _RISK_ORDER[b] else b


def _matched_antipatterns(inputs: ProblemContextInput) -> list[str]:
    """Antipatrones del dominio cuyo vocabulario aparece en Y (nombre o descripción)."""
    haystack = f"{inputs.target_column} {inputs.target_description}".lower()
    entry = get_domain_entry(inputs.application_domain)
    return [
        pattern["issue"]
        for pattern in entry["framing_antipatterns"]
        if any(keyword in haystack for keyword in pattern["keywords"])
    ]


_RISK_IN_WORDS = {
    "LOW": "riesgo bajo",
    "MEDIUM": "riesgo medio",
    "HIGH": "riesgo ALTO",
    "CRITICAL": "riesgo CRÍTICO",
}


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
    """Explica el contexto sin jerga: qué se quiere decidir, qué se midió, por qué importa y qué comprobar."""
    entry = get_domain_entry(inputs.application_domain)
    risk = analysis["risk_level"]
    detected = analysis["framing_bias_detected"]
    plains = _matched_plain(inputs)
    y, goal = inputs.target_column, inputs.intended_objective

    points = [
        f"Lo que se quiere decidir: «{goal}»",
        f"Lo que realmente está registrado en la columna «{y}»: {inputs.target_description or '(sin descripción)'}",
    ]
    if detected:
        points.append(
            "⚠️ Estas dos cosas no son lo mismo. "
            + (" ".join(plains) if plains else "El análisis detectó que lo registrado puede no reflejar fielmente lo que se quiere decidir.")
        )
    else:
        points.append(
            "No se detectó una diferencia evidente entre ambas. Eso no la descarta: solo significa que no apareció en este análisis."
        )
    points.append(f"Por el tipo de uso ({entry['label'].lower()}), este sistema es de {_RISK_IN_WORDS[risk]}.")

    grounding = analysis.get("grounding", {})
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
    if detected:
        checks.append(f"Comprobar si «{y}» refleja de verdad «{goal}» o solo repite decisiones pasadas.")

    headline = (
        f"Atención: lo que está registrado («{y}») no coincide del todo con lo que se quiere decidir, y el uso es de {_RISK_IN_WORDS[risk]}."
        if detected else f"El uso es de {_RISK_IN_WORDS[risk]} según la normativa."
    )
    return {
        "title": "Lo que se quiere decidir frente a lo que realmente se registró",
        "headline": headline,
        "points": points,
        "norms": norms,
        "what_to_check": checks,
    }


def _profiler_instructions(inputs: ProblemContextInput, matched: list[str]) -> list[str]:
    """Instrucciones deterministas para el Data Profiler a partir de las columnas declaradas."""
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
    if matched:
        instructions.append(
            f"Verificar si '{y}' sustituye al objetivo real: contrastar '{y}' con cualquier columna que "
            f"mida directamente '{inputs.intended_objective}' y reportar la discrepancia."
        )
    return instructions


def build_baseline_analysis(inputs: ProblemContextInput, bundle: Optional[GroundingBundle] = None) -> ProblemContextAnalysis:
    """
    Análisis determinista: piso de riesgo del dominio respaldado por el texto del Anexo III (citado) y
    antipatrones por vocabulario. Es el resultado final sin LLM y el piso del riesgo con LLM.
    """
    bundle = bundle or GroundingBundle()
    entry = get_domain_entry(inputs.application_domain)
    matched = _matched_antipatterns(inputs)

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

    dimensions = ["responsabilidad", "transparencia"]
    if inputs.sensitive_attribute or matched:
        dimensions.insert(0, "equidad")
    if inputs.quasi_identifiers:
        dimensions.append("privacidad")

    if matched:
        explanation = (
            f"Intención declarada (Y*): '{inputs.intended_objective}'. Variable registrada (Y): "
            f"'{inputs.target_column}'. Antipatrones del dominio detectados por vocabulario: "
            + " | ".join(matched)
        )
    else:
        explanation = (
            f"No se detectó un antipatrón catalogado entre Y* ('{inputs.intended_objective}') y "
            f"Y ('{inputs.target_column}'). Esto NO descarta sesgo de encuadre: la evaluación semántica "
            "requiere el LLM o revisión humana."
        )

    return ProblemContextAnalysis(
        framing_bias_detected=bool(matched),
        risk_level=entry["baseline_risk"],
        framing_bias_explanation=explanation,
        affected_dimensions=dimensions,
        domain_compliance_notes=notes,
        instructions_for_data_profiler=_profiler_instructions(inputs, matched),
        chain_of_thought_summary=(
            f"Análisis determinista: dominio '{inputs.application_domain}' -> piso "
            f"{entry['baseline_risk'].value} respaldado por {len(bundle.risk_evidence)} pasaje(s) del Anexo III; "
            f"{len(matched)} antipatrón(es) por vocabulario en Y."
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
        "limitations": limitations,
    }


def _coverage_note(audit: dict[str, Any]) -> str:
    """Una línea en palabras simples sobre en qué normas se apoyó el dictamen y cuáles faltan."""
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
    """Dictamen NEUTRO: sin nivel de riesgo, sin juicio sobre el encuadre y sin llamar al LLM."""
    audit = _coverage_audit(decision, None)
    hints = [f"{h['clause']} (similitud {h['similarity']})" for h in decision.suggested_annex_points]
    y, goal = inputs.target_column, inputs.intended_objective
    checks = []
    if inputs.sensitive_attribute:
        checks.append(f"Comparar qué porcentaje de cada grupo de «{inputs.sensitive_attribute}» recibe el resultado favorable en «{y}».")
    checks.append("Describir el uso con más precisión (o elegir uno de los dominios catalogados) y volver a ejecutar, o evaluarlo con una persona especialista.")
    plain = {
        "title": "El agente no puede clasificar este caso",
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
        "framing_bias_detected": None,
        "risk_level": None,
        "framing_bias_explanation": "No evaluado: el uso está fuera de la cobertura del agente.",
        "affected_dimensions": [],
        "domain_compliance_notes": [decision.reason],
        "instructions_for_data_profiler": _profiler_instructions(inputs, []),
        "chain_of_thought_summary": f"Fuera de cobertura ({decision.basis}): no se asigna riesgo ni se consulta al LLM; se escala a revisión humana.",
        "citations": [],
        "human_escalation": {
            "required": True,
            "status": ESCALATION_STATUS,
            "reason": decision.reason,
            "candidate_areas": decision.candidate_areas,
            "suggested_annex_iii_points": decision.suggested_annex_points,
        },
        "coverage_audit": audit,
        "grounding": {
            "status": "not_applicable", "llm_status": "skipped_out_of_scope", "retrieval_backend": "none",
            "risk_floor_evidence": [], "citations": [], "rejected_citations": [], "retrieved_passages": [],
        },
        "plain_language": plain,
    }


def analyze_problem_context(
    inputs: ProblemContextInput, retriever: Optional[Retriever] = None
) -> tuple[dict[str, Any], str]:
    """
    Devuelve `(análisis, fuente)`. Primero decide el ALCANCE: si el uso no está en una de las áreas catalogadas
    del Anexo III, emite un dictamen neutro `OUT_OF_SCOPE` (fuente `'out_of_scope'`) sin riesgo ni LLM. Si lo
    está, fuente `'llm+normativas'` o `'deterministic_baseline'`, con `grounding` (citas verificadas, pasajes
    recuperados y estado) y `coverage_audit`. Nunca lanza por fallos del LLM ni de la recuperación.
    """
    decision = classify_scope(inputs)
    if decision.status == OUT_OF_SCOPE:
        return _out_of_scope_result(inputs, decision), "out_of_scope"
    return _analyze_in_scope(inputs, retriever, decision)


def _analyze_in_scope(
    inputs: ProblemContextInput, retriever: Optional[Retriever], decision: ScopeDecision
) -> tuple[dict[str, Any], str]:
    retriever = retriever if retriever is not None else get_retriever()
    bundle = build_grounding(inputs, retriever)
    baseline = build_baseline_analysis(inputs, bundle)
    floor = baseline.risk_level

    def deterministic(llm_status: str, rejected: Optional[list[str]] = None) -> tuple[dict[str, Any], str]:
        result = baseline.model_dump(mode="json")
        result["grounding"] = _grounding_report(inputs, bundle, baseline.citations, rejected or [], llm_status)
        result["plain_language"] = build_plain_context(inputs, result, bundle)
        return _attach_scope(result, decision, bundle), "deterministic_baseline"

    if not is_llm_available():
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
                        retrieved_norms_block=render_passages(bundle),
                        risk_floor=floor.value,
                    ),
                ),
            ]
        )
    except Exception:  # noqa: BLE001 - degradar, nunca romper la auditoría
        logger.warning("analyze_problem_context: fallo del LLM, se usa el análisis determinista.", exc_info=True)
        return deterministic("error")

    citable = bundle.citable_ids
    normalized = [NormCitation(chunk_id=_normalize_id(c.chunk_id), supports=c.supports) for c in llm_result.citations]
    valid = list({c.chunk_id: c for c in normalized if c.chunk_id in citable}.values())
    rejected = [c.chunk_id for c in normalized if c.chunk_id not in citable]
    if not valid:
        logger.warning("analyze_problem_context: respuesta del LLM sin citas válidas; se rechaza (%s).", rejected)
        return deterministic("rejected_no_valid_citations", rejected)

    all_citations = list({c.chunk_id: c for c in [*baseline.citations, *valid]}.values())
    merged = llm_result.model_copy(
        update={
            # El LLM no puede bajar el riesgo normativo del dominio.
            "risk_level": max_risk(llm_result.risk_level, floor),
            # Un antipatrón catalogado no se puede "des-detectar" por juicio del LLM.
            "framing_bias_detected": llm_result.framing_bias_detected or baseline.framing_bias_detected,
            "domain_compliance_notes": list(
                dict.fromkeys([*baseline.domain_compliance_notes, *llm_result.domain_compliance_notes])
            ),
            "instructions_for_data_profiler": list(
                dict.fromkeys([*llm_result.instructions_for_data_profiler, *baseline.instructions_for_data_profiler])
            ),
            "citations": all_citations,
        }
    )
    result = merged.model_dump(mode="json")
    result["grounding"] = _grounding_report(inputs, bundle, all_citations, rejected, "accepted")
    result["plain_language"] = build_plain_context(inputs, result, bundle)
    return _attach_scope(result, decision, bundle), "llm+normativas"
