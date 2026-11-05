"""Presentación del análisis de contexto: texto para terminal y Markdown para compartir."""
from __future__ import annotations

import textwrap
from typing import Any

_ICONS = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🟠", "CRITICAL": "🔴", "OUT_OF_SCOPE": "⚪"}
_RISK_LABELS = {
    "LOW": "Uso de riesgo bajo", "MEDIUM": "Uso de riesgo medio", "HIGH": "Uso de riesgo alto", "CRITICAL": "Uso de riesgo crítico",
    "OUT_OF_SCOPE": "Fuera de cobertura",
}


def _risk_key(analysis: dict[str, Any]) -> str:
    return analysis["normative_risk_category"] or "OUT_OF_SCOPE"


def _wrap(prefix: str, text: str, width: int = 100) -> str:
    return textwrap.fill(f"{prefix}{text}", width, subsequent_indent=" " * len(prefix))


def render_context_text(analysis: dict[str, Any], technical: bool = False) -> str:
    plain = analysis["plain_language"]
    grounding = analysis["grounding"]
    risk = _risk_key(analysis)
    out = [f"{_ICONS[risk]} FICHA DE CONTEXTO · {_RISK_LABELS[risk].upper()}", textwrap.fill(plain["headline"], 100)]
    if plain.get("note"):
        out.append(textwrap.fill(plain["note"], 100))
    out.append("")
    out += [_wrap("  • ", p) for p in plain["points"]]
    out += ["", "QUÉ DICE LA NORMATIVA", *[_wrap("  • ", n) for n in plain["norms"]]]
    if plain["what_to_check"]:
        out += ["", "QUÉ CONVIENE COMPROBAR EN LOS DATOS", *[_wrap("  • ", c) for c in plain["what_to_check"]]]
    if plain.get("coverage_note"):
        out += ["", "COBERTURA", _wrap("  • ", plain["coverage_note"])]
    if analysis.get("human_escalation", {}).get("required"):
        out += ["", f"STATUS: {analysis['human_escalation']['status']}"]
    if technical:
        out += [
            "", f"DETALLE TÉCNICO (fuente: {analysis['analysis_source']}; fundamentación: {grounding['status']}; "
            f"LLM: {grounding['llm_status']}; recuperación: {grounding['retrieval_backend']})",
        ]
        out += [_wrap("  cita ", f"[{c['standard']} | {c['clause']}] {c['supports']}") for c in grounding["citations"]]
        if grounding["rejected_citations"]:
            out.append(f"  citas rechazadas (no estaban entre los pasajes recuperados): {grounding['rejected_citations']}")
        out += ["", "LIMITACIONES DE COBERTURA", *[_wrap("  - ", l) for l in analysis["coverage_audit"]["limitations"]]]
        out += ["", "INSTRUCCIONES PARA EL SIGUIENTE AGENTE (Data Profiler)"]
        out += [_wrap("  - ", i) for i in analysis["instructions_for_data_profiler"]]
    return "\n".join(out)


def render_context_markdown(analysis: dict[str, Any]) -> str:
    plain = analysis["plain_language"]
    grounding = analysis["grounding"]
    risk = _risk_key(analysis)
    out = [
        "# Ficha de contexto de la auditoría",
        "",
        f"**{_ICONS[risk]} {_RISK_LABELS[risk]}.** {plain['headline']}",
        "",
        *([f"> {plain['note']}", ""] if plain.get("note") else []),
        f"## {plain['title']}",
        "",
        *[f"- {p}" for p in plain["points"]],
        "",
        "## Qué dice la normativa",
        "",
        *[f"- {n}" for n in plain["norms"]],
        "",
    ]
    if plain["what_to_check"]:
        out += ["## Qué conviene comprobar en los datos", "", *[f"- {c}" for c in plain["what_to_check"]], ""]
    if plain.get("coverage_note"):
        out += ["## Cobertura", "", plain["coverage_note"], ""]
    if analysis.get("human_escalation", {}).get("required"):
        out += [f"> **STATUS: {analysis['human_escalation']['status']}**", ""]
    out += ["## Normas citadas", ""]
    out += [f"- **{c['standard']} — {c['clause']}** ({ {'primary': 'texto de la norma', 'academic': 'documento académico'}.get(c['kind'], 'síntesis propia') }): {c['supports']}" for c in grounding["citations"]]
    out += ["", f"<sub>Fundamentación: {grounding['status']} · recuperación: {grounding['retrieval_backend']} · LLM: {grounding['llm_status']}</sub>", ""]
    return "\n".join(out)
