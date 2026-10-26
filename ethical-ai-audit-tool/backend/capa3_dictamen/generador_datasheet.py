"""Generación del *Datasheet for Datasets* en Markdown, determinista (sin fecha ni reloj): las mismas entradas dan siempre el mismo texto."""
from __future__ import annotations

from ..capa2_verificadores.cuantitativa.evaluador_cuantitativo import ReporteCapa2Cuantitativo, ResultadoMetricaSesgo
from ..esquemas.dictamen import _Plan1
from .evaluador_dictamen import K_RECOMENDADO
from .formato import _celda, _num, _recortar
from .metricas_ica_tcd import DIMENSIONES_FUERA_DE_ALCANCE, _familia, _reprobadas

_ICONO = {True: "✅ cumple", False: "❌ no cumple"}


def _tabla_pruebas(pruebas: list[ResultadoMetricaSesgo]) -> list[str]:
    filas = ["| Variable | Atributo | Valor | Criterio | Resultado |", "|---|---|---|---|---|"]
    for r in pruebas:
        resultado = _ICONO[r.cumple_criterio] if r.concluyente else "⚪ no concluyente"
        filas.append(f"| {_celda(r.variable_evaluada)} | {_celda(r.atributo_sensible)} | {_num(r.valor_calculado)} | {_celda(r.umbral_referencia)} | {resultado} |")
    return filas


def renderizar_datasheet(plan: _Plan1, reporte: ReporteCapa2Cuantitativo) -> str:
    """Markdown determinista (sin fecha) con las cuatro secciones de la especificación y un apartado de límites."""
    sesgo, legal, atributos = plan.evaluacion_sesgo_medicion, plan.clasificacion_riesgo_eu_ai_act, plan.atributos_y_proxies_identificados
    ficha, priv, res = reporte.evaluacion_privacidad.datasheet_resumen, reporte.evaluacion_privacidad, reporte.resumen_ejecucion
    out: list[str] = ["# Datasheet for Dataset", ""]

    out += ["## 1. Motivation & Intended Use", ""]
    out += [
        f"- **Intención (Y\\*):** {_celda(sesgo.constructo_Y_star)}",
        f"- **Columna objetivo (Y):** `{_celda(sesgo.variable_Y)}`",
        f"- **Divergencia entre Y\\* e Y (IDC):** {sesgo.idc}/100 — riesgo de medición {sesgo.nivel_riesgo}"
        + (f"; subtipos detectados: {', '.join(sesgo.subtipos_sesgo_detectados)}" if sesgo.subtipos_sesgo_detectados else ""),
        f"- **Nivel de riesgo (EU AI Act):** {legal.nivel_riesgo}" + (f" — {_celda(legal.categoria_anexo_iii)}" if legal.categoria_anexo_iii else ""),
    ]
    if legal.justificacion_legal.strip():
        out.append(f"- **Justificación legal:** {_recortar(legal.justificacion_legal, 600)}")
    if atributos.atributos_directos:
        out.append("- **Atributos sensibles:** " + ", ".join(f"`{a}`" for a in atributos.atributos_directos))
    if atributos.proxies_sospechosas:
        out.append("- **Proxies sospechosos:** " + ", ".join(f"`{p.variable}`" + (f" (→ `{p.atributo_sensible_relacionado}`)" if p.atributo_sensible_relacionado else "") for p in atributos.proxies_sospechosas))
    out.append("")

    out += ["## 2. Dataset Composition & Completeness", ""]
    out += [
        f"- **Total de registros:** {ficha.get('total_registros', 'n/d')}",
        f"- **Total de columnas:** {ficha.get('total_columnas', 'n/d')}",
        f"- **Completitud general:** {_num(ficha.get('completitud_general_pct'), 2)} %",
    ]
    if ficha.get("columnas_con_nulos"):
        out.append("- **Columnas con nulos:** " + ", ".join(f"`{c}` ({n})" for c, n in ficha["columnas_con_nulos"].items()))
    out += ["", f"### Distribución de la etiqueta `{_celda(sesgo.variable_Y)}`", ""]
    dist = ficha.get("distribucion_y")
    if not dist:
        out.append("No disponible.")
    elif dist.get("tipo") == "categorica":
        out += ["| Clase | n | % |", "|---|---|---|"] + [f"| {_celda(k)} | {v['n']} | {_num(v['pct'], 2)} |" for k, v in dist["clases"].items()]
    else:
        out += ["Variable numérica (estadísticos):", ""] + [f"- {_celda(k)}: {_num(v, 4)}" for k, v in dist.items() if k != "tipo"]
    if ficha.get("grupos_protegidos"):
        out += ["", "### Recuento por grupo protegido", ""]
        for atributo, grupos in ficha["grupos_protegidos"].items():
            out.append(f"- `{_celda(atributo)}`: " + ", ".join(f"{_celda(g)} = {n}" for g, n in grupos.items()))
    out.append("")

    out += ["## 3. Bias & Fairness Evaluation", ""]
    secciones = (
        ("DIR", "Disparate Impact Ratio (DIR)"), ("SPD", "Statistical Parity Difference (SPD)"),
        ("PROXY", "Dependencia de variables proxy (información mutua y V de Cramér)"), ("FALTANTES", "Disparidad de datos faltantes"),
    )
    agrupadas: dict[str, list[ResultadoMetricaSesgo]] = {}
    for r in reporte.evaluaciones_sesgo:
        agrupadas.setdefault(_familia(r.prueba) or "OTRAS", []).append(r)
    if not reporte.evaluaciones_sesgo:
        out += ["La Capa 2 no ejecutó pruebas de sesgo.", ""]
    for clave, titulo in (*secciones, ("OTRAS", "Otras pruebas")):
        if clave in agrupadas:
            out += [f"### {titulo}", ""] + _tabla_pruebas(agrupadas[clave]) + [""]
    notas = [f"- **{_celda(r.prueba)} · {_celda(r.variable_evaluada)} ~ {_celda(r.atributo_sensible)}:** {_recortar(r.observacion)}" for r in reporte.evaluaciones_sesgo]
    if notas:
        out += ["### Notas de las pruebas", ""] + notas + [""]
    out += [
        f"**Resumen de la Capa 2:** {res.get('aprobadas', 0)} cumplen, {res.get('fallidas', 0)} no cumplen, {res.get('no_concluyentes', 0)} no concluyentes — estado {res.get('estado_general', 'n/d')}.",
        "",
    ]

    out += ["## 4. Privacy & Anonymity Analysis", ""]
    out += [
        f"- **k-anonimato mínimo:** {priv.k_anonymity_minimo}",
        f"- **Registros únicos expuestos (k = 1):** {priv.proporcion_registros_unicos:.2%}",
        f"- **Riesgo de reidentificación:** {priv.riesgo_reidentificacion}",
    ]
    if ficha.get("cuasi_identificadores_usados"):
        out.append("- **Cuasi-identificadores usados:** " + ", ".join(f"`{c}`" for c in ficha["cuasi_identificadores_usados"]))
    if ficha.get("clases_de_equivalencia") is not None:
        out.append(f"- **Clases de equivalencia:** {ficha['clases_de_equivalencia']}")
    for aviso in ficha.get("advertencias") or []:
        out.append(f"- ⚠️ {_celda(aviso)}")
    out.append("")

    out += ["## 5. Notas y límites", ""]
    out += [
        "- Este datasheet incluye solo los campos **cuantitativos** (Gebru et al., 2021). Proceso de recolección, preprocesamiento, usos previstos, distribución y mantenimiento los declara quien audita.",
        "- Los umbrales (DIR ≥ 0.80, SPD ≤ 0.10, MI < 0.10, V < 0.30, faltantes ≤ 0.05, k ≥ 5) son convenciones, no pruebas de discriminación.",
    ]
    if res.get("pruebas_no_soportadas"):
        out.append("- Pruebas pedidas por la Capa 1 y no implementadas en la Capa 2: " + "; ".join(_celda(p) for p in res["pruebas_no_soportadas"]) + ".")
    if res.get("parametros_no_confirmados"):
        out.append("- ⚠️ Parámetros propuestos por el LLM (no confirmados por una persona) en: " + "; ".join(_celda(p) for p in res["parametros_no_confirmados"]) + ".")
    return "\n".join(out).rstrip() + "\n"
