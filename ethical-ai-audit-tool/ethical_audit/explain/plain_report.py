"""Reporte en palabras simples: veredicto, resumen por área, lo más importante y lo que no se pudo evaluar.

Se arma a partir de `final_report` (hallazgos + contexto) sin recalcular nada ni consultar un LLM.
"""
from __future__ import annotations

import re
from typing import Any

from .templates import DIMENSION_LABELS, SEVERITY_ICONS, SEVERITY_LABELS, explain_finding

_ORDER = {"CRITICAL": 3, "HIGH": 2, "MEDIUM": 1, "LOW": 0}
_PRESCRIPTION_METRICS = {
    "fairness_prescription_violation_count", "privacy_prescription_violation_count",
    "Accountability_Prescription", "Transparency_Prescription",
}
_VERDICTS = {
    "CRITICAL": "Hay problemas graves. Estos datos no deberían usarse para tomar decisiones sobre personas sin corregir antes los puntos señalados.",
    "HIGH": "Hay problemas que deben corregirse antes de usar estos datos para decidir sobre personas.",
    "MEDIUM": "No hay problemas graves, pero hay puntos que conviene vigilar.",
    "LOW": "No se encontraron señales de alerta en lo que se pudo revisar.",
}
_NOT_EVALUATED = {
    "equalized_odds_difference": ("si el sistema acierta y se equivoca igual en todos los grupos", "falta indicar qué columna contiene la verdad y cuál la decisión del sistema"),
    "pii_detection": ("si hay datos personales visibles", "no se indicó qué columnas de texto revisar"),
    "k_anonymity": ("si se puede reconocer a personas combinando columnas", "no se indicó qué columnas combinadas podrían identificar a alguien"),
}
_AGENT_NAMES = {
    "FAIRNESS_AGENT": "equidad", "PRIVACY_AGENT": "privacidad", "ACCOUNTABILITY_AGENT": "calidad de datos",
    "TRANSPARENCY_AGENT": "transparencia", "CONTEXT_AGENT": "contexto",
}
_HOW_TO_READ = "  ".join(f"{SEVERITY_ICONS[k]} {SEVERITY_LABELS[k]}" for k in ("LOW", "MEDIUM", "HIGH", "CRITICAL"))
LIMITS = [
    "Esta herramienta diagnostica: no corrige ni decide. Lo que se haga con este diagnóstico lo decide una persona.",
    "Cada explicación se arma con plantillas a partir de los números reales de la auditoría; no la redacta una inteligencia artificial generativa, así que el mismo dato produce siempre el mismo texto.",
    "Solo se evaluó lo que se declaró sobre los datos. Que algo no aparezca aquí no prueba que no exista.",
]


def _first_sentences(text: str, count: int = 2) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(parts[:count])


def _translate_note(note: str) -> str:
    match = re.match(r"\[(\w+)\] NO_EVALUADO (\w+):", note)
    if match and match.group(2) in _NOT_EVALUATED:
        what, why = _NOT_EVALUATED[match.group(2)]
        return f"No se evaluó {what}: {why}."
    match = re.match(r"\[(\w+)\] (\w+): (.*)", note)
    if match:
        area = _AGENT_NAMES.get(match.group(1), match.group(1))
        return f"Hubo un error técnico al revisar {area}, así que esa parte no se pudo evaluar ({match.group(3)[:160]})."
    return note


def build_plain_report(report: dict[str, Any]) -> dict[str, Any]:
    findings = sorted(
        (explain_finding(f) for f in report["findings"]),
        key=lambda x: (-_ORDER[x["severity"]], x["dimension"]),
    )
    overall = report["overall_risk_level"]

    by_dimension = []
    for raw_dim, risk in report["risk_by_dimension"].items():
        label = DIMENSION_LABELS.get(raw_dim, raw_dim)
        own = [x for x in findings if x["dimension"] == label and x["technical_name"] not in _PRESCRIPTION_METRICS]
        flagged = [x for x in own if _ORDER[x["severity"]] >= 1]
        by_dimension.append(
            {
                "dimension": label, "severity": risk, "severity_label": SEVERITY_LABELS[risk],
                "summary": (
                    f"{len(flagged)} de {len(own)} revisiones con alerta."
                    + (f" La más importante: {flagged[0]['title']}" if flagged else " Todo en orden en lo revisado.")
                ),
            }
        )
    by_dimension.sort(key=lambda d: -_ORDER[d["severity"]])

    top = [x for x in findings if x["technical_name"] not in _PRESCRIPTION_METRICS and _ORDER[x["severity"]] >= 1][:3]
    context = (report.get("context") or {}).get("plain_language")
    summary = [_VERDICTS[overall]]
    if context and context.get("headline"):
        summary.append(context["headline"])
    summary += [f"{SEVERITY_ICONS[x['severity']]} {_first_sentences(x['what_we_found'], 2)}" for x in top]

    return {
        "overall_severity": overall,
        "overall_label": SEVERITY_LABELS[overall],
        "verdict": _VERDICTS[overall],
        "summary": summary,
        "by_dimension": by_dimension,
        "context": context,
        "findings": findings,
        "not_evaluated": [_translate_note(n) for n in report.get("errors", [])],
        "how_to_read": _HOW_TO_READ,
        "limits": LIMITS,
    }


def render_markdown(report: dict[str, Any]) -> str:
    """El reporte en palabras simples como documento Markdown (para leer o compartir)."""
    plain = report["plain_language"] if "plain_language" in report else build_plain_report(report)
    out = [
        "# Informe de auditoría ética de datos",
        "",
        f"**Resultado general: {SEVERITY_ICONS[plain['overall_severity']]} {plain['overall_label']}**",
        "",
        plain["verdict"],
        "",
        f"*Cómo leer los colores:* {plain['how_to_read']}",
        "",
        "## Lo más importante",
        "",
        *[f"- {line}" for line in plain["summary"][1:]],
        "",
        "## Resumen por área",
        "",
        "| Área | Resultado | Detalle |",
        "|---|---|---|",
        *[f"| {d['dimension']} | {SEVERITY_ICONS[d['severity']]} {d['severity_label']} | {d['summary']} |" for d in plain["by_dimension"]],
        "",
    ]
    ctx = plain.get("context")
    if ctx:
        out += ["## El contexto: qué se quiere decidir y qué se midió", ""]
        out += [f"**{ctx['title']}**", ""] if ctx.get("title") else []
        out += [f"- {line}" for line in ctx["points"]]
        if ctx.get("norms"):
            out += ["", "**Qué dice la normativa:**", "", *[f"- {line}" for line in ctx["norms"]]]
        if ctx.get("what_to_check"):
            out += ["", "**Qué conviene comprobar en los datos:**", "", *[f"- {line}" for line in ctx["what_to_check"]]]
        out.append("")
    out += ["## Cada revisión, explicada", ""]
    for x in plain["findings"]:
        if x["technical_name"] in _PRESCRIPTION_METRICS:
            continue
        out += [
            f"### {SEVERITY_ICONS[x['severity']]} {x['title']}",
            f"*{x['dimension']} — {x['severity_label']}*",
            "",
            f"**Qué encontramos.** {x['what_we_found']}",
            "",
            f"**Por qué importa.** {x['why_it_matters']}",
            "",
            f"**Cómo se calculó.** {x['how_calculated']}",
            "",
            f"**Qué hacer.** {x['what_to_do']}",
            "",
            f"<sub>Dato técnico: {x['technical_name']} = {x['technical_value']} (límite de referencia {x['technical_threshold']})</sub>",
            "",
        ]
    if plain["not_evaluated"]:
        out += ["## Lo que no se pudo evaluar", "", *[f"- {line}" for line in plain["not_evaluated"]], ""]
    out += ["## Alcance y límites", "", *[f"- {line}" for line in plain["limits"]], ""]
    return "\n".join(out)
