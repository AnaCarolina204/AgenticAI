"""Informe completo en Markdown, autocontenido: para compartirlo, adjuntarlo a la tesis o conservarlo sin la interfaz.

Es determinista y solo reordena lo que el informe de la interfaz (`ChatSession.report()`) ya tiene: no calcula nada nuevo ni añade afirmaciones. Cada hallazgo lleva sus límites y la
procedencia de sus umbrales, y lo que no se pudo evaluar se dice igual que en la interfaz.
"""
from __future__ import annotations

from typing import Any

_STATUS = {"SUPPORTED": "respaldado (se observa la brecha o el riesgo)", "NOT_SUPPORTED": "no respaldado (no se observa)", "INCONCLUSIVE": "no concluyente"}
_PROV = {"leida": "fuente leída", "convencion": "convención", "criterio_autor": "criterio de la autora", "no_leida": "fuente sin leer"}
_DICTAMEN = {"APROBADO": "Aprobado", "REPROBADO": "Reprobado", "INCOMPLETO_CON_ALERTAS": "Incompleto con alertas"}


def _cell(text: Any) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def _findings_section(title: str, findings: list[dict[str, Any]]) -> list[str]:
    if not findings:
        return []
    out = [f"## {title}", ""]
    for f in findings:
        out += [f"### {f['agent']} · {_STATUS.get(str(f['status']), f['status'])}", "", f.get("summary", ""), ""]
        plan = (f.get("measurements") or {}).get("reweighing")
        if f.get("agent") == "MITIGATION_AGENT" and plan:
            num = lambda x: "—" if x is None else f"{x:.2f}".replace(".", ",")  # noqa: E731
            pct = lambda x: "—" if x is None else f"{x * 100:.1f} %".replace(".", ",")  # noqa: E731
            out += ["| Grupo | Registros | Tasa favorable observada | Peso si fue favorable | Peso si no lo fue | Tasa ponderada |", "|---|---|---|---|---|---|"]
            out += [f"| {_cell(g['group'])} | {g['n']} | {pct(g['rate'])} | {num(g['weight_favorable'])} | {num(g['weight_unfavorable'])} | {pct(g['weighted_rate'])} |" for g in plan["groups"]]
            out += ["", f"Pesos de {num(plan['min_weight'])} a {num(plan['max_weight'])}; tamaño efectivo de la muestra: {pct(plan['effective_n_share'])} del original. Es una propuesta: no se aplicó a los datos ni se midió su efecto en un modelo.", ""]
        if f.get("limits"):
            out += ["**Qué este cálculo no puede decir:**", ""] + [f"- {x}" for x in f["limits"]] + [""]
        th = f.get("thresholds") or {}
        if th:
            out += ["**Umbrales usados:** " + "; ".join(f"{k}: {v}" for k, v in th.items()), ""]
        prov = f.get("provenance") or []
        if prov:
            out += ["**Procedencia de cada elemento:**", "", "| Elemento | Respaldo | Fuente |", "|---|---|---|"]
            out += [f"| {_cell(p['element'])} | {_PROV.get(p['status'], p['status'])} | {_cell(p['source'])} |" for p in prov] + [""]
    return out


def render_report_markdown(report: dict[str, Any], dataset: str = "") -> str:
    decl = report.get("declarations") or {}
    out = [f"# Informe de auditoría ética de datos{f' · {dataset}' if dataset else ''}", "",
           "> Son **indicios**, no pruebas de discriminación. Cada umbral es una convención y se muestra con su fuente. Lo que no se pudo evaluar se dice como tal.", ""]

    out += ["## Lo declarado por quien audita", ""]
    out += [f"- `{k}`: {v}" for k, v in decl.items() if v not in (None, "", [])] or ["- (nada declarado)"]
    out += [""]

    ctx = report.get("context") or {}
    out += ["## Contexto del problema (Capa 1)", ""]
    if ctx.get("available"):
        out += [f"- Alcance: {ctx.get('scope_status')} · categoría de riesgo normativo: {ctx.get('normative_risk_category')}",
                f"- Modelo de lenguaje: {ctx.get('llm_status')}" + (f" ({ctx.get('llm_error')})" if ctx.get("llm_error") else "")]
        for h in ctx.get("hypotheses") or []:
            out.append(f"- Hipótesis {h['bias_type']}: {'sospechada' if h['suspected'] else 'no sospechada'}")
    else:
        out.append("- La Capa 1 no entregó ficha de contexto.")
    out += [""]

    gov = report.get("governance") or {}
    out += ["## Dictamen y métricas (Capa 3)", ""]
    if gov.get("available"):
        m = gov["metrics"]
        out += [f"**Estado:** {_DICTAMEN.get(gov['state'], gov['state'])}", "", gov["summary"], "",
                f"- ICA (provisional): {m['indice_coincidencia_auditoria_ica']} %. {m['nota_ica']}",
                f"- TCD por dimensiones: {m['tasa_cobertura_dimensiones_tcd']} % ({len(m['dimensiones_evaluadas'])} de 4: {', '.join(m['dimensiones_evaluadas'])})",
                f"- Latencia total: {m['latencia_total_segundos']:.1f} s"]
        t = m.get("tcd_por_criterios")
        if t:
            out.append(f"- TCD por criterios de Hoyos: {t['evaluados']} de {t['criterios_total']} ({t['porcentaje_con_parciales']} % con parciales; {t['porcentaje_solo_completos']} % solo completos). {t['nota']}")
        c = gov.get("consistency")
        if c:
            out += ["", "**Contraste con los verificadores.** " + (" ".join(c["alertas"]) if c["alertas"] else "Sin discrepancias."),
                    f"Con brecha: {', '.join(c['con_brecha']) or 'ninguno'}. Sin brecha: {', '.join(c['sin_brecha']) or 'ninguno'}. No concluyentes: {', '.join(c['no_concluyentes']) or 'ninguno'}."]
    else:
        out.append(f"No hay dictamen: {gov.get('reason', '')}")
    out += [""]

    coord = report.get("coordination")
    if coord:
        out += ["## Coordinación entre dimensiones (orquestador raíz)", ""]
        out += [d["summary"] for d in coord.get("decisions", [])]
        out += [f"**Tensión:** {x['summary']}" for x in coord.get("tensions", [])]
        off = [m["label"] for m in coord.get("modules", []) if not m.get("enabled")]
        if off:
            out += ["", "**Módulos desconectados en esta corrida:** " + "; ".join(off) + "."]
        cov = coord.get("coverage") or {}
        if cov.get("criteria"):
            out += ["", f"**Cobertura por criterios de Hoyos:** {cov['evaluated']} de {cov['total']} evaluados.", "", "| Dimensión | Criterio | Cobertura del verificador | Evaluado |", "|---|---|---|---|"]
            out += [f"| {r['dimension']} | {r['criterion']} | {r['level']} | {'sí' if r['evaluated'] else 'no'} |" for r in cov["criteria"]]
            out += ["", cov.get("note", "")]
        out += ["", f"_Fuente de la regla:_ {coord.get('source', '')}", ""]

    plan = report.get("audit_plan")
    if plan:
        out += ["## Plan previo de la auditoría", "", plan["note"], "", "| Agente | Estado | Falta declarar |", "|---|---|---|"]
        out += [f"| {s['agent']} | {s['status']} | {', '.join(s['missing_required']) or '—'} |" for s in plan["steps"]] + [""]

    rows = (report.get("bias_report") or {}).get("rows") or []
    if rows:
        out += ["## Sesgos: lo que sospechaba la Capa 1 frente a lo que midieron los datos", "", "| Sesgo | ¿La Capa 1 lo sospechaba? | Verificador | Lectura |", "|---|---|---|---|"]
        out += [f"| {r['bias_type']} | {'sí' if r.get('context_suspected') else 'no'} | {r['verifier_status']} | {_cell(r['reading'])} |" for r in rows] + [""]

    findings = report.get("findings") or []
    bias = [f for f in findings if f["dimension"].startswith("Detección")]
    priv = [f for f in findings if f["dimension"].startswith("Privacidad")]
    mods = [f for f in findings if f["dimension"].startswith(("Explicabilidad", "Gobernanza"))]
    out += _findings_section("Detección y mitigación de sesgos", bias) + _findings_section("Privacidad", priv)
    out += _findings_section("Módulos opcionales: explicabilidad y gobernanza", mods)

    tim = report.get("timings") or {}
    if tim.get("per_node"):
        out += ["## Tiempos de ejecución", "", f"Capa 1 (modelo de lenguaje): {tim['model_seconds']} s · verificadores y capas deterministas (suma): {tim['deterministic_seconds']} s.", "", tim["note"], ""]

    if report.get("errors"):
        out += ["## Registro de errores", ""] + [f"- {e}" for e in report["errors"]] + [""]
    return "\n".join(out).rstrip() + "\n"
