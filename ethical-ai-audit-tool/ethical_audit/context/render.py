"""Presentación del análisis de contexto: texto para terminal y Markdown para compartir."""
from __future__ import annotations

import textwrap
from typing import Any

_ICONS = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🟠", "CRITICAL": "🔴"}
_RISK_LABELS = {"LOW": "Riesgo bajo", "MEDIUM": "Riesgo medio", "HIGH": "Riesgo alto", "CRITICAL": "Riesgo crítico"}


def _wrap(prefix: str, text: str, width: int = 100) -> str:
    return textwrap.fill(f"{prefix}{text}", width, subsequent_indent=" " * len(prefix))


def render_context_text(analysis: dict[str, Any], technical: bool = False) -> str:
    plain = analysis["plain_language"]
    grounding = analysis["grounding"]
    risk = analysis["risk_level"]
    out = [f"{_ICONS[risk]} CONTEXTO: {_RISK_LABELS[risk].upper()}", textwrap.fill(plain["headline"], 100), ""]
    out += [_wrap("  • ", p) for p in plain["points"]]
    out += ["", "QUÉ DICE LA NORMATIVA", *[_wrap("  • ", n) for n in plain["norms"]]]
    if plain["what_to_check"]:
        out += ["", "QUÉ CONVIENE COMPROBAR EN LOS DATOS", *[_wrap("  • ", c) for c in plain["what_to_check"]]]
    if technical:
        out += [
            "", f"DETALLE TÉCNICO (fuente: {analysis['analysis_source']}; fundamentación: {grounding['status']}; "
            f"LLM: {grounding['llm_status']}; recuperación: {grounding['retrieval_backend']})",
        ]
        out += [_wrap("  cita ", f"[{c['standard']} | {c['clause']}] {c['supports']}") for c in grounding["citations"]]
        if grounding["rejected_citations"]:
            out.append(f"  citas rechazadas (no estaban entre los pasajes recuperados): {grounding['rejected_citations']}")
        out += ["", "INSTRUCCIONES PARA EL SIGUIENTE AGENTE (Data Profiler)"]
        out += [_wrap("  - ", i) for i in analysis["instructions_for_data_profiler"]]
    return "\n".join(out)


def render_context_markdown(analysis: dict[str, Any]) -> str:
    plain = analysis["plain_language"]
    grounding = analysis["grounding"]
    risk = analysis["risk_level"]
    out = [
        "# Contexto de la auditoría",
        "",
        f"**{_ICONS[risk]} {_RISK_LABELS[risk]}.** {plain['headline']}",
        "",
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
    out += ["## Normas citadas", ""]
    out += [f"- **{c['standard']} — {c['clause']}** ({'texto de la norma' if c['kind'] == 'primary' else 'síntesis propia'}): {c['supports']}" for c in grounding["citations"]]
    out += ["", f"<sub>Fundamentación: {grounding['status']} · recuperación: {grounding['retrieval_backend']} · LLM: {grounding['llm_status']}</sub>", ""]
    return "\n".join(out)
