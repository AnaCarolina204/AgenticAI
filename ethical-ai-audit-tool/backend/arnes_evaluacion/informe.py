"""Resumen en Markdown de una evaluación."""
from __future__ import annotations

from typing import Any, Optional

from .casos import BIAS_TYPES
from .ejecutor import CONFIGS, _predicted_bias

_BIAS_NAMES = {"FRAMING": "Encuadre (FRAMING)", "HISTORICAL": "Histórico (HISTORICAL)", "SELECTION": "Selección (SELECTION)"}
_BIAS_LETTER = {"FRAMING": "E", "HISTORICAL": "H", "SELECTION": "S"}
_LABELS = {
    "reglas": "Solo reglas (sin LLM)",
    "llm_sin_normas": "LLM sin normativas",
    "llm_con_normas": "LLM con normativas (RAG)",
}


def _fmt(value: Optional[float]) -> str:
    return "—" if value is None else f"{value:.2f}"


def _mark(label: bool, pred: Optional[bool]) -> str:
    if pred is None:
        return "·"
    return "✓" if label == pred else "✗"


def render_summary(meta: dict[str, Any], metrics: dict[str, Any], results: list[dict[str, Any]], problems: dict[str, list[str]]) -> str:
    out = ["# Evaluación del agente de contexto", ""]
    out += [
        f"- **Fecha:** {meta['fecha']} · **Versión:** `{meta['git_commit']}`" + (" (con cambios sin commitear)" if meta["git_cambios_sin_commitear"] else ""),
        f"- **LLM:** {meta['modelo_llm']} (temperatura {meta['temperatura_llm']}) · **Recuperador:** {meta['recuperador']} · **Repeticiones por caso:** {meta['repeticiones_llm']}" + (" · **Caché de respuestas del LLM: activada** (parte de las respuestas pueden venir de una corrida anterior)" if meta.get("cache_llm") else ""),
        f"- **Casos:** {meta['casos']} · **Configuraciones:** {', '.join(meta['configuraciones'])}",
        "- **Corpus:** " + "; ".join(f"{c['norma']} ({c['pasajes']})" for c in meta["corpus"]),
        "",
    ]
    warnings = []
    if meta["casos"] < 30:
        warnings.append(f"Con {meta['casos']} casos las métricas son **exploratorias**: una diferencia de un caso mueve los porcentajes mucho; no hay potencia para inferencia estadística.")
    dev = [r["id"] for r in results if r["origen"] == "desarrollo"]
    if dev:
        warnings.append(f"{len(dev)} caso(s) son de **desarrollo** (escritos por quien construyó el detector): miden que el código hace lo diseñado, no que detecte sesgo en casos independientes → {', '.join(dev)}.")
    for config, health in metrics["llm"].items():
        states = health["estados_del_llm"]
        failed = {k: v for k, v in states.items() if k in ("error", "unavailable", "rejected_no_valid_citations")}
        if failed:
            warnings.append(
                f"En «{_LABELS[config]}» hubo ejecuciones donde el LLM falló o su respuesta se descartó ({failed}); esas caen a las reglas "
                "y **contaminan las filas de LLM**: no las interpretes como resultados del modelo (causa frecuente: límite diario del nivel gratuito)."
                + (f" Motivos registrados: {health['motivos_de_error']}." if health.get("motivos_de_error") else "")
            )
    if not meta["llm_disponible"]:
        warnings.append("No hay clave de LLM: las configuraciones con LLM caen al análisis determinista y sus resultados NO son válidos.")
    if problems:
        warnings.append("Casos con errores de formato, **no evaluados**: " + "; ".join(f"{f} → {' / '.join(e)}" for f, e in problems.items()))
    if warnings:
        out += ["## Advertencias", "", *[f"- {w}" for w in warnings], ""]

    a = metrics["alcance"]
    out += ["## Alcance (dentro / fuera de cobertura)", "", f"Exactitud: **{_fmt(a['accuracy'])}** sobre {a['n']} casos." + (f" Errores: {', '.join(a['errores'])}." if a["errores"] else ""), ""]

    out += ["## Sospecha de sesgos (clase positiva = hay sesgo)", "",
            "Solo casos en cobertura con etiqueta definida (true/false) para ese tipo; las etiquetas «indeterminado» no cuentan. «Sin resp.» = el agente no emitió juicio (fuera de cobertura o el LLM no respondió).", ""]
    # Resumen de F1 (una fila por configuración/fuente).
    out += ["### Resumen de F1", "", "| Configuración / fuente | F1 encuadre | F1 histórico | F1 selección | F1 global |", "|---|---|---|---|---|"]
    for key, f1 in metrics["resumen_f1"].items():
        config, source = key.split("/")
        name = _LABELS[config] + (" — resultado final" if source == "final" else " — solo el LLM")
        out.append(f"| {name} | {_fmt(f1['F1_framing'])} | {_fmt(f1['F1_historical'])} | {_fmt(f1['F1_selection'])} | {_fmt(f1['F1_global'])} |")
    # Matriz de confusión y métricas desagregadas, por tipo de sesgo y global.
    for scope_name in (*BIAS_TYPES, "global"):
        title = "Global (todos los tipos juntos)" if scope_name == "global" else _BIAS_NAMES[scope_name]
        out += ["", f"### {title}", "", "| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for key, per in metrics["sesgos"].items():
            m = per["global"] if scope_name == "global" else per["por_tipo"][scope_name]
            config, source = key.split("/")
            name = _LABELS[config] + (" — resultado final" if source == "final" else " — solo el LLM")
            out.append(f"| {name} | {m['n']} | {_fmt(m['accuracy'])} | {_fmt(m['precision'])} | {_fmt(m['recall'])} | {_fmt(m['f1'])} | {m['tp']} | {m['fp']} | {m['tn']} | {m['fn']} | {m['sin_respuesta']} |")
    out += ["", "*«Resultado final» = lo que entrega el producto (reglas y LLM combinados: el LLM nunca quita un antipatrón detectado por las reglas, y una sospecha del LLM sin evidencia textual verificable se descarta). «Solo el LLM» = su juicio antes de combinarlo. La diferencia entre filas mide qué aporta cada componente.*", ""]

    risk = metrics["riesgo"]
    if any(v["n"] for v in risk.values()):
        out += ["## Nivel de riesgo (casos con riesgo etiquetado)", "", "| Configuración | n | Exactitud |", "|---|---|---|"]
        out += [f"| {_LABELS[c]} | {v['n']} | {_fmt(v['accuracy'])} |" for c, v in risk.items()]
        out.append("")

    if metrics["llm"]:
        out += ["## Comportamiento del LLM", "", "| Configuración | Consistencia entre repeticiones | Citas válidas del LLM por respuesta | Latencia media (s) | Estados del LLM |", "|---|---|---|---|---|"]
        out += [f"| {_LABELS[c]} | {_fmt(v['consistencia_media_del_llm'])} | {_fmt(v['citas_validas_por_respuesta'])} | {_fmt(v['latencia_media_s'])} | {v['estados_del_llm']} |" for c, v in metrics["llm"].items()]
        out += ["", "*Citas del LLM = pasajes recuperados que citó el modelo, sin contar el piso de reglas del Anexo III (que siempre se cita). Consistencia = fracción de repeticiones que coinciden con la mayoritaria (1.00 = siempre igual). Estados: `accepted` (usable), `rejected_no_valid_citations` (descartado, cae a las reglas), `error`, `unavailable`.*", ""]

    w = metrics["sensibilidad_a_la_redaccion"]
    if any(v["casos_con_variantes"] for v in w.values()):
        out += ["## Sensibilidad a la redacción", "", "¿Cambia el resultado al describir lo mismo con otras palabras?", "", "| Configuración | Casos con variantes | Casos donde cambia el resultado |", "|---|---|---|"]
        out += [f"| {_LABELS[c]} | {v['casos_con_variantes']} | {v['casos_donde_cambia_el_resultado']} |" for c, v in w.items()]
        out.append("")

    if "acuerdo_entre_personas" in metrics:
        p = metrics["acuerdo_entre_personas"]
        out += ["## Acuerdo entre las personas que etiquetaron", "", f"Casos con dos etiquetadores: {p['casos']}.", "",
                f"- Alcance: acuerdo {_fmt(p['alcance']['acuerdo'])}, kappa de Cohen {_fmt(p['alcance']['kappa'])}"]
        out += [f"- {_BIAS_NAMES[b]} (n={p[b]['n']}): acuerdo {_fmt(p[b]['acuerdo'])}, kappa de Cohen {_fmt(p[b]['kappa'])}" for b in BIAS_TYPES]
        out += ["", "*Si las personas no coinciden entre sí, el agente no puede superar ese techo: la etiqueta «correcta» es discutible.*", ""]

    out += ["## Caso por caso", "", "Por tipo de sesgo: E = encuadre, H = histórico, S = selección. ✓ acierta · ✗ falla · · sin respuesta; solo se muestran los tipos con etiqueta. Resultado final (mayoría de las repeticiones).", "",
            "| Caso | Etiqueta (alcance · sesgos) | " + " | ".join(_LABELS[c] for c in meta["configuraciones"]) + " |",
            "|---|---|" + "---|" * len(meta["configuraciones"])]
    for r in results:
        label = r["etiqueta"]
        labelled = [b for b in BIAS_TYPES if label["biases"][b] is not None]
        label_text = label["scope"] + (" · " + " ".join(f"{_BIAS_LETTER[b]}={'sí' if label['biases'][b] else 'no'}" for b in labelled) if labelled else "")
        cells = []
        for config in meta["configuraciones"]:
            item = r["items"]["base"]
            agg = item[config]["agregado"]
            if label["scope"] == "OUT_OF_SCOPE" or not labelled:
                cells.append("alcance " + ("✓" if agg["scope"] == label["scope"] else f"✗ ({agg['scope']})"))
            else:
                marks = " ".join(f"{_BIAS_LETTER[b]}{_mark(label['biases'][b], _predicted_bias(item, config, 'final', b))}" for b in labelled)
                if CONFIGS[config]["llm"]:
                    agreements = [agg["bias_final_agreement"][b] for b in labelled if agg["bias_final_agreement"][b] is not None]
                    if agreements:
                        marks += f" (acuerdo {min(agreements):.2f})"
                cells.append(marks)
        out.append(f"| {r['id']} | {label_text} | " + " | ".join(cells) + " |")
    out += ["", "El detalle de cada ejecución (explicaciones, citas, estados) está en `resultados.json`.", ""]
    return "\n".join(out)
