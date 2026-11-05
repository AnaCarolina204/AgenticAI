"""Lógica del dictamen: estado global (Reprobado, Incompleto con alertas, Aprobado), resumen ejecutivo y acciones recomendadas.

Estado global (se queda con el más grave de los componentes):
    REPROBADO              la Capa 2 reprobó, o el riesgo de reidentificación es CRÍTICO
    INCOMPLETO_CON_ALERTAS la Capa 2 quedó incompleta o sin pruebas, la privacidad es ALTO o no evaluable, o la clasificación legal de la Capa 1 es NO_DETERMINABLE
    APROBADO               ninguno de los anteriores
La especificación solo pide heredar el estado de la Capa 2; las otras tres reglas evitan emitir «APROBADO» con un riesgo de privacidad crítico o con partes del análisis sin evaluar.
"""
from __future__ import annotations

from typing import Any, Optional

from ..capa2_verificadores.cuantitativa.evaluador_cuantitativo import ReporteCapa2Cuantitativo
from ..esquemas.dictamen import ConsistenciaConHallazgos, CoberturaPorCriterios, _Plan1
from ..nucleo.modulos import ALL_MODULE_AGENTS
from .formato import _num, _recortar, _registros_unicos
from .metricas_ica_tcd import IDC_PREVISTO, _familia, _reprobadas

K_RECOMENDADO = 5  # objetivo mínimo de k-anonimato en las recomendaciones (10 es más exigente)

_GRAVEDAD = {"APROBADO": 0, "INCOMPLETO_CON_ALERTAS": 1, "REPROBADO": 2}


def calcular_estado(plan: _Plan1, reporte: ReporteCapa2Cuantitativo) -> str:
    estados = {
        "REPROBADO": "REPROBADO",
        "INCOMPLETO": "INCOMPLETO_CON_ALERTAS",
        "SIN_PRUEBAS": "INCOMPLETO_CON_ALERTAS",
        "APROBADO": "APROBADO",
    }
    candidatos = [estados.get(reporte.resumen_ejecucion.get("estado_general"), "INCOMPLETO_CON_ALERTAS")]
    riesgo = reporte.evaluacion_privacidad.riesgo_reidentificacion
    candidatos.append("REPROBADO" if riesgo == "CRÍTICO" else "INCOMPLETO_CON_ALERTAS" if riesgo in ("ALTO", "NO_EVALUABLE") else "APROBADO")
    if plan.clasificacion_riesgo_eu_ai_act.nivel_riesgo.upper() == "NO_DETERMINABLE":
        candidatos.append("INCOMPLETO_CON_ALERTAS")
    return max(candidatos, key=_GRAVEDAD.__getitem__)


def _resumen_ejecutivo(plan: _Plan1, reporte: ReporteCapa2Cuantitativo, estado: str, ica: float, tcd: float) -> str:
    sesgo, legal = plan.evaluacion_sesgo_medicion, plan.clasificacion_riesgo_eu_ai_act
    res, priv = reporte.resumen_ejecucion, reporte.evaluacion_privacidad
    uso = f"riesgo {legal.nivel_riesgo.lower()} según el EU AI Act" + (f" ({legal.categoria_anexo_iii})" if legal.categoria_anexo_iii else "")
    partes = [
        f"Dictamen: {estado.replace('_', ' ')}.",
        f"El uso evaluado tiene {uso}. La variable objetivo «{sesgo.variable_Y}» se aleja de lo que se quiere decidir "
        f"(«{sesgo.constructo_Y_star}») con un IDC de {sesgo.idc}/100 (riesgo de medición {sesgo.nivel_riesgo.lower()}).",
        f"La Capa 2 ejecutó {res.get('total_pruebas', 0)} pruebas: {res.get('aprobadas', 0)} cumplen, {res.get('fallidas', 0)} no cumplen"
        + (f" y {res['no_concluyentes']} no fueron concluyentes" if res.get("no_concluyentes") else "") + ".",
    ]
    if priv.riesgo_reidentificacion == "NO_EVALUABLE":
        partes.append("El riesgo de reidentificación no pudo evaluarse (no hay cuasi-identificadores).")
    else:
        partes.append(
            f"Privacidad: k mínimo {priv.k_anonymity_minimo} y {_registros_unicos(priv.proporcion_registros_unicos, priv.datasheet_resumen.get('registros_unicos'))}; "
            f"riesgo de reidentificación {priv.riesgo_reidentificacion.lower()}."
        )
        qi = priv.datasheet_resumen.get("cuasi_identificadores_usados")
        if qi:
            partes.append(f"Cuasi-identificadores {priv.datasheet_resumen.get('cuasi_identificadores_origen') or 'usados'}: {', '.join(qi)}.")
    partes.append(
        f"El análisis cualitativo previó el {ica:.1f} % de las pruebas reprobadas (ICA) y se evaluó el {tcd:.0f} % de las dimensiones (TCD)."
    )
    partes.append(
        "El ICA aquí es la coincidencia interna entre capas, no el acierto frente a expertos; el proyecto evalúa 2 de las 4 dimensiones "
        "(equidad y privacidad), por lo que el TCD no puede superar el 50 %."
    )
    partes.append("Los umbrales son convenciones: una alerta es una señal que investigar antes de entrenar, no un veredicto de discriminación.")
    return " ".join(partes)


def _acciones(plan: _Plan1, reporte: ReporteCapa2Cuantitativo, estado: str) -> list[str]:
    """Recomendaciones técnicas para el equipo de datos, ordenadas de más a menos grave y sin duplicados."""
    priv, res = reporte.evaluacion_privacidad, reporte.resumen_ejecucion
    acciones: list[str] = []

    if priv.riesgo_reidentificacion in ("CRÍTICO", "ALTO"):
        cuasi = ", ".join(priv.datasheet_resumen.get("cuasi_identificadores_usados") or []) or "los cuasi-identificadores"
        acciones.append(
            f"PRIVACIDAD ({priv.riesgo_reidentificacion}): k mínimo {priv.k_anonymity_minimo}, {_registros_unicos(priv.proporcion_registros_unicos, priv.datasheet_resumen.get('registros_unicos'))}. "
            f"Antes de entrenar, generaliza o agrupa ({cuasi}) o suprime las clases de equivalencia con k < {K_RECOMENDADO} hasta alcanzar k ≥ {K_RECOMENDADO}; "
            "si la utilidad lo exige, considera privacidad diferencial."
        )
    elif priv.riesgo_reidentificacion == "NO_EVALUABLE":
        acciones.append("PRIVACIDAD: declara los cuasi-identificadores (atributos sensibles y proxies) para poder evaluar el k-anonimato; hoy no se evaluó.")

    for r in _reprobadas(reporte):
        familia = _familia(r.prueba)
        base = f"{r.prueba} · {r.variable_evaluada} ~ {r.atributo_sensible} = {_num(r.valor_calculado)} (criterio {r.umbral_referencia}). "
        if familia in ("DIR", "SPD"):
            acciones.append(
                "EQUIDAD: " + base + f"Revisa cómo se generó «{r.variable_evaluada}» y si mide lo que se quiere decidir; contrasta las tasas entre grupos con una medida "
                "independiente de decisiones pasadas y valora remuestreo o reponderación antes de entrenar. Comprueba además si la diferencia tiene una justificación legítima documentada."
            )
        elif familia == "PROXY":
            acciones.append(
                "PROXY: " + base + f"«{r.variable_evaluada}» permite inferir «{r.atributo_sensible}». Evalúa excluirla, transformarla o documentar por qué es necesaria; "
                "quitarla no garantiza equidad si otras variables también la delatan."
            )
        elif familia == "FALTANTES":
            acciones.append(
                "FALTANTES: " + base + "Investiga por qué faltan más valores en unos grupos que en otros antes de imputar; no imputes con una media global, "
                "y registra el mecanismo de ausencia en el datasheet."
            )
        else:
            acciones.append("REVISAR: " + base)

    for r in reporte.evaluaciones_sesgo:
        if not r.concluyente:
            acciones.append(f"COMPLETAR: {r.prueba} · {r.variable_evaluada} ~ {r.atributo_sensible} no fue concluyente. {_recortar(r.observacion, 300)}")
    if res.get("pruebas_no_soportadas"):
        acciones.append("EJECUTAR MANUALMENTE: la Capa 2 no implementa estas pruebas que pidió la Capa 1: " + "; ".join(res["pruebas_no_soportadas"]) + ".")
    if res.get("parametros_no_confirmados"):
        acciones.append(
            "CONFIRMAR PARÁMETROS: el umbral de resultado favorable o el grupo de referencia los propuso el LLM, no una persona. "
            "Decláralos (`favorable_threshold` / `favorable_outcome` / `reference_groups`) y vuelve a ejecutar. Pruebas afectadas: " + "; ".join(res["parametros_no_confirmados"]) + "."
        )

    legal = plan.clasificacion_riesgo_eu_ai_act
    if legal.nivel_riesgo.upper() == "NO_DETERMINABLE":
        acciones.append("REVISIÓN LEGAL: el uso no pudo clasificarse en el Anexo III del Reglamento (UE) 2024/1689; requiere evaluación humana especializada.")
    elif legal.nivel_riesgo.upper() in ("ALTO", "PROHIBIDO"):
        acciones.append(
            f"CUMPLIMIENTO: el uso es de riesgo {legal.nivel_riesgo.lower()} según el EU AI Act; verifica los requisitos de datos y gobernanza aplicables antes de entrenar."
        )

    sesgo = plan.evaluacion_sesgo_medicion
    if sesgo.idc >= IDC_PREVISTO:
        acciones.append(
            f"MEDICIÓN: IDC {sesgo.idc}/100. Evalúa una variable objetivo más cercana a «{sesgo.constructo_Y_star}» o documenta explícitamente por qué «{sesgo.variable_Y}» es un sustituto aceptable."
        )

    if not acciones:
        acciones.append("Sin acciones críticas. Documenta las decisiones de preparación de datos en el datasheet y repite la auditoría si cambian los datos.")
    return list(dict.fromkeys(acciones))


# ---------------------------------------------------------------------------------------------
# Contraste con los hallazgos de los verificadores y segunda lectura del TCD
# ---------------------------------------------------------------------------------------------

# Los hallazgos de los módulos opcionales miden documentación y declaraciones: no son una brecha de datos y no cuentan para el contraste del estado.
_MODULOS = ALL_MODULE_AGENTS
_NOTA_CONSISTENCIA = (
    "El estado global se calcula con el reporte del evaluador cuantitativo y el plan de la Capa 1, no con estos hallazgos; este contraste no lo cambia. "
    "Las dos reglas de alerta (APROBADO con una brecha observada; REPROBADO sin ninguna) son criterio de la autora."
)


def evaluar_consistencia(estado: str, hallazgos: list[dict[str, Any]]) -> ConsistenciaConHallazgos:
    """Contrasta el estado global con lo que observaron los verificadores de sesgos y privacidad."""
    verificadores = [h for h in hallazgos if h.get("agent") not in _MODULOS]
    por_estado = {"SUPPORTED": [], "NOT_SUPPORTED": [], "INCONCLUSIVE": []}
    for h in verificadores:
        por_estado.setdefault(str(getattr(h.get("status"), "value", h.get("status"))), []).append(str(h.get("agent")))
    alertas: list[str] = []
    if estado == "APROBADO" and por_estado["SUPPORTED"]:
        alertas.append("El dictamen es APROBADO pero los verificadores observaron una brecha o un riesgo en: " + ", ".join(sorted(por_estado["SUPPORTED"])) + ". Revisar antes de darlo por aprobado.")
    if estado == "REPROBADO" and not por_estado["SUPPORTED"]:
        alertas.append("El dictamen es REPROBADO pero ningún verificador de sesgos o privacidad observó una brecha: la reprobación viene de las pruebas del evaluador cuantitativo. Revisar cuál.")
    return ConsistenciaConHallazgos(
        hallazgos_considerados=len(verificadores), con_brecha=sorted(por_estado["SUPPORTED"]), sin_brecha=sorted(por_estado["NOT_SUPPORTED"]),
        no_concluyentes=sorted(por_estado["INCONCLUSIVE"]), alertas=alertas, nota=_NOTA_CONSISTENCIA,
    )


def cobertura_por_criterios(cobertura: Optional[dict[str, Any]]) -> Optional[CoberturaPorCriterios]:
    """Segunda lectura del TCD a partir de la cobertura por criterios que calcula el orquestador raíz (`orquestador_raiz/cobertura.py`)."""
    if not cobertura or not cobertura.get("total"):
        return None
    return CoberturaPorCriterios(
        criterios_total=int(cobertura["total"]), evaluados=int(cobertura["evaluated"]), evaluados_completos=int(cobertura["evaluated_complete"]),
        porcentaje_con_parciales=round(100.0 * float(cobertura["share_evaluated"]), 2), porcentaje_solo_completos=round(100.0 * float(cobertura["share_evaluated_complete"]), 2),
        nota="Es la segunda lectura del TCD: proporción de criterios evaluados sobre el total. El TCD de arriba cuenta dimensiones (2 de 4 en el alcance del proyecto). Cuál adoptar lo decide el director.",
    )
