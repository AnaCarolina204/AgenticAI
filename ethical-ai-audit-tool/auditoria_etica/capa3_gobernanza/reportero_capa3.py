"""Capa 3 (Visualización, Reportes y Métricas) de la auditoría de IA ética previa al entrenamiento.

Consolida el plan cualitativo de la Capa 1 y el reporte cuantitativo de la Capa 2 en un dictamen de gobernanza:
estado global, resumen ejecutivo, dos métricas de la tesis (ICA y TCD), el *Datasheet for Datasets* en Markdown y las
acciones recomendadas. Es 100 % determinista: sin LLM, sin red y sin fecha ni reloj dentro del documento, de modo que
las mismas entradas producen siempre el mismo dictamen (la latencia la mide quien orquesta el pipeline y entra como dato).

Métricas:
    ICA  Índice de Coincidencia de Auditoría = pruebas CONCLUYENTES reprobadas en la Capa 2 que la Capa 1 había
         previsto / total de reprobadas × 100 (100.0 si no hubo reprobadas). Una prueba no concluyente no es una
         reprobación: la Capa 2 le pone `cumple_criterio=False` por construcción y aquí se excluye a propósito.
    TCD  Tasa de Cobertura de Dimensiones = dimensiones realmente evaluadas / 4 × 100.

Estado global (se queda con el más grave de los componentes):
    REPROBADO              la Capa 2 reprobó, o el riesgo de reidentificación es CRÍTICO
    INCOMPLETO_CON_ALERTAS la Capa 2 quedó incompleta o sin pruebas, la privacidad es ALTO o no evaluable, o la
                           clasificación legal de la Capa 1 es NO_DETERMINABLE
    APROBADO               ninguno de los anteriores
La especificación solo pide heredar el estado de la Capa 2; las otras tres reglas evitan emitir «APROBADO» con un riesgo
de privacidad crítico o con partes del análisis sin evaluar.

Uso:
    python -m auditoria_etica.capa3_gobernanza.reportero_capa3      # ejemplo sintético
"""
from __future__ import annotations

import copy
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..capa2_verificacion.cuantitativa.evaluador_cuantitativo import ReporteCapa2Cuantitativo, ResultadoMetricaSesgo, clasificar_prueba

# ---------------------------------------------------------------------------------------------
# Convenciones (no las fija la especificación de forma única: están aquí para poder cambiarlas)
# ---------------------------------------------------------------------------------------------

IDC_PREVISTO = 50  # un IDC >= 50 (o un riesgo de medición no BAJO) cuenta como «la Capa 1 previó sesgo en la etiqueta»
SUBTIPOS_PREVEN_FALTANTES = ("MEDICION_DIFERENCIAL", "RUI_ETIQUETA")  # RUI_ETIQUETA no existe en la Capa 1 actual; se acepta si llega
DIMENSIONES = ("Equidad", "Transparencia", "Responsabilidad", "Privacidad")
# Alcance declarado del proyecto (marco de Hoyos): se especializa en «Detección y mitigación de sesgos» (Equidad) y «Privacidad diferencial y
# anonimización» (Privacidad). Transparencia (explicabilidad) y Responsabilidad (gobernanza) son trabajo futuro: ningún agente las evalúa con
# datos, así que NO cuentan en el TCD aunque Y*, Y y la clasificación legal estén declarados (eso es contexto, no una evaluación).
DIMENSIONES_EN_ALCANCE = ("Equidad", "Privacidad")
DIMENSIONES_FUERA_DE_ALCANCE = tuple(d for d in DIMENSIONES if d not in DIMENSIONES_EN_ALCANCE)
K_RECOMENDADO = 5  # objetivo mínimo de k-anonimato en las recomendaciones (10 es más exigente)
_MAX_NOTA = 400


# ---------------------------------------------------------------------------------------------
# Esquemas de salida (Pydantic v2)
# ---------------------------------------------------------------------------------------------


class MetricasEvaluacionTesis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    indice_coincidencia_auditoria_ica: float = Field(ge=0.0, le=100.0, description="% de pruebas reprobadas que la Capa 1 había previsto.")
    tasa_cobertura_dimensiones_tcd: float = Field(ge=0.0, le=100.0, description="% de las 4 dimensiones realmente evaluadas (el proyecto solo evalúa 2: máximo 50 %).")
    latencia_total_segundos: float = Field(ge=0.0)
    dimensiones_evaluadas: List[str]
    dimensiones_fuera_de_alcance: List[str] = Field(default_factory=list, description="Dimensiones que el proyecto no evalúa (trabajo futuro): no cuentan en el TCD.")
    ica_validado_por_expertos: Optional[float] = Field(default=None, description="Acierto frente a validación experta: no calculable en una auditoría individual (requiere etiquetas de expertos, fase de evaluación).")
    nota_ica: str = Field(default="El ICA de este dictamen es la coincidencia interna entre la Capa 1 y la Capa 2 (la Capa 1 elige las pruebas que la Capa 2 ejecuta): es un indicador provisional, NO el acierto frente a validación experta.")
    detalle_ica: List[str] = Field(
        description="Una línea por prueba reprobada: si la Capa 1 la previó y por qué. Extensión sobre la especificación, para poder auditar el ICA."
    )


class DictamenFinalGobernanza(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado_global: Literal["APROBADO", "REPROBADO", "INCOMPLETO_CON_ALERTAS"]
    resumen_ejecutivo: str
    metricas_tesis: MetricasEvaluacionTesis
    datasheet_markdown: str
    puntos_accion_recomendados: List[str]


class EntradaInvalidaError(ValueError):
    """El plan de la Capa 1, el reporte de la Capa 2 o la latencia no tienen la forma que la Capa 3 necesita."""


# ---------------------------------------------------------------------------------------------
# Lectura del plan de la Capa 1 (solo lo que se usa; sin importar la Capa 1, que arrastra LangChain)
# ---------------------------------------------------------------------------------------------


class _Legal(BaseModel):
    model_config = ConfigDict(extra="ignore")

    nivel_riesgo: str
    categoria_anexo_iii: Optional[str] = None
    justificacion_legal: str = ""


class _Sesgo(BaseModel):
    model_config = ConfigDict(extra="ignore")

    constructo_Y_star: str
    variable_Y: str
    idc: int = Field(ge=0, le=100)
    nivel_riesgo: str
    subtipos_sesgo_detectados: List[str] = Field(default_factory=list)
    fundamentacion_teorica: str = ""


class _Proxy(BaseModel):
    model_config = ConfigDict(extra="ignore")

    variable: str
    atributo_sensible_relacionado: str = ""


class _Atributos(BaseModel):
    model_config = ConfigDict(extra="ignore")

    atributos_directos: List[str] = Field(default_factory=list)
    proxies_sospechosas: List[_Proxy] = Field(default_factory=list)


class _Instrucciones(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ejecutar_capa_2: bool = False
    pruebas_estadisticas_solicitadas: List[Dict[str, Any]] = Field(default_factory=list)


class _Plan1(BaseModel):
    model_config = ConfigDict(extra="ignore")

    clasificacion_riesgo_eu_ai_act: _Legal
    evaluacion_sesgo_medicion: _Sesgo
    atributos_y_proxies_identificados: _Atributos
    instrucciones_para_capa_2: _Instrucciones


def _como_dict(entrada: Any, nombre: str) -> dict[str, Any]:
    """Acepta un dict o una instancia Pydantic (se vuelca a tipos JSON: los enums quedan como texto)."""
    if hasattr(entrada, "model_dump"):
        return entrada.model_dump(mode="json")
    if isinstance(entrada, dict):
        return copy.deepcopy(entrada)
    raise EntradaInvalidaError(f"{nombre} debe ser un dict o una instancia Pydantic, no {type(entrada).__name__}.")


def _leer_plan(layer1_plan: Any) -> _Plan1:
    try:
        return _Plan1.model_validate(_como_dict(layer1_plan, "layer1_plan"))
    except ValidationError as error:
        faltan = sorted({".".join(str(p) for p in e["loc"]) for e in error.errors()})
        raise EntradaInvalidaError(f"layer1_plan inválido (campos con problemas: {faltan}).") from error


def _leer_reporte(layer2_report: Any) -> ReporteCapa2Cuantitativo:
    try:
        return ReporteCapa2Cuantitativo.model_validate(_como_dict(layer2_report, "layer2_report"))
    except ValidationError as error:
        faltan = sorted({".".join(str(p) for p in e["loc"]) for e in error.errors()})
        raise EntradaInvalidaError(f"layer2_report inválido (campos con problemas: {faltan}).") from error


# ---------------------------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------------------------


def _familia(prueba: str) -> Optional[str]:
    """DIR, SPD, PROXY o FALTANTES según el nombre de la prueba de la Capa 2 (None si no se reconoce)."""
    familias = clasificar_prueba(prueba)
    for candidata in ("PROXY", "FALTANTES", "DIR", "SPD"):
        if candidata in familias:
            return candidata
    return None


def _celda(texto: Any) -> str:
    """Texto seguro para una celda de tabla Markdown (sin `|` ni saltos de línea)."""
    return re.sub(r"\s+", " ", str(texto)).replace("|", "\\|").strip()


def _num(valor: Optional[float], decimales: int = 3) -> str:
    return "n/d" if valor is None or (isinstance(valor, float) and math.isnan(valor)) else f"{valor:.{decimales}f}"


def _recortar(texto: str, limite: int = _MAX_NOTA) -> str:
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto if len(texto) <= limite else texto[: limite - 1].rstrip() + "…"


def _reprobadas(reporte: ReporteCapa2Cuantitativo) -> list[ResultadoMetricaSesgo]:
    """Reprobaciones REALES: pruebas concluyentes que no cumplen. Una no concluyente no es una reprobación."""
    return [r for r in reporte.evaluaciones_sesgo if r.concluyente and not r.cumple_criterio]


# ---------------------------------------------------------------------------------------------
# Métricas de la tesis
# ---------------------------------------------------------------------------------------------


def calcular_ica(plan: _Plan1, reporte: ReporteCapa2Cuantitativo) -> tuple[float, list[str]]:
    """(ICA, detalle). Previsión por familia de prueba:

    DIR / SPD    la Capa 1 previó sesgo en la etiqueta: IDC >= 50 o riesgo de medición distinto de BAJO.
    PROXY        la columna evaluada está en `proxies_sospechosas`.
    FALTANTES    se detectó MEDICION_DIFERENCIAL o RUI_ETIQUETA.
    (otras)      no se puede decir que se previeran: cuentan como no previstas.
    """
    sesgo = plan.evaluacion_sesgo_medicion
    proxies = {p.variable for p in plan.atributos_y_proxies_identificados.proxies_sospechosas}
    prevision_etiqueta = sesgo.idc >= IDC_PREVISTO or sesgo.nivel_riesgo.upper() != "BAJO"
    subtipos_faltantes = [s for s in sesgo.subtipos_sesgo_detectados if s in SUBTIPOS_PREVEN_FALTANTES]

    reprobadas = _reprobadas(reporte)
    detalle: list[str] = []
    previstas = 0
    for r in reprobadas:
        familia = _familia(r.prueba)
        if familia in ("DIR", "SPD"):
            prevista = prevision_etiqueta
            motivo = f"IDC {sesgo.idc} y riesgo de medición {sesgo.nivel_riesgo}" + (" (previsto)" if prevista else " (no previsto: IDC < 50 y riesgo BAJO)")
        elif familia == "PROXY":
            prevista = r.variable_evaluada in proxies
            motivo = f"«{r.variable_evaluada}» " + ("estaba en proxies_sospechosas" if prevista else "no estaba en proxies_sospechosas")
        elif familia == "FALTANTES":
            prevista = bool(subtipos_faltantes)
            motivo = ("subtipo detectado: " + ", ".join(subtipos_faltantes)) if prevista else "no se detectó MEDICION_DIFERENCIAL ni RUI_ETIQUETA"
        else:
            prevista, motivo = False, "tipo de prueba sin regla de previsión"
        previstas += prevista
        detalle.append(f"{r.prueba} · {r.variable_evaluada} ~ {r.atributo_sensible}: {'PREVISTA' if prevista else 'NO PREVISTA'} — {motivo}.")

    ica = 100.0 if not reprobadas else round(100.0 * previstas / len(reprobadas), 2)
    if not reprobadas:
        detalle.append("Ninguna prueba concluyente reprobada: el ICA es 100.0 por definición.")
    return ica, detalle


def calcular_tcd(plan: _Plan1, reporte: ReporteCapa2Cuantitativo) -> tuple[float, list[str]]:
    """(TCD, dimensiones cubiertas). Una dimensión cuenta solo si el sistema la EVALUÓ con datos, no si solo estaba prevista ni si solo
    está declarada en el contexto. El denominador sigue siendo 4 (propuesta); el máximo posible es el 50 % del alcance declarado.

    Equidad     al menos una prueba de sesgo CONCLUYENTE en la Capa 2 (una no concluyente no evaluó nada).
    Privacidad  k-anonimato evaluado (riesgo distinto de NO_EVALUABLE).
    Transparencia y Responsabilidad quedan fuera del alcance del proyecto (trabajo futuro) y no suman.
    """
    cubiertas = {
        "Equidad": any(r.concluyente for r in reporte.evaluaciones_sesgo),
        "Privacidad": reporte.evaluacion_privacidad.riesgo_reidentificacion != "NO_EVALUABLE",
    }
    evaluadas = [d for d in DIMENSIONES if cubiertas.get(d, False)]
    return round(100.0 * len(evaluadas) / len(DIMENSIONES), 2), evaluadas


# ---------------------------------------------------------------------------------------------
# Estado global, resumen y acciones
# ---------------------------------------------------------------------------------------------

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
            f"Privacidad: k mínimo {priv.k_anonymity_minimo} y {priv.proporcion_registros_unicos:.1%} de registros únicos; "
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
            f"PRIVACIDAD ({priv.riesgo_reidentificacion}): k mínimo {priv.k_anonymity_minimo}, {priv.proporcion_registros_unicos:.1%} de registros únicos. "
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
# Datasheet for Datasets (Gebru et al., 2021)
# ---------------------------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------------------------
# Clase principal
# ---------------------------------------------------------------------------------------------


class Capa3ReporteroGobernanza:
    """Consolida las Capas 1 y 2 en un `DictamenFinalGobernanza`. Sin estado: se puede reutilizar."""

    def __init__(self) -> None:
        pass

    def generar_dictamen(
        self, layer1_plan: Dict[str, Any], layer2_report: Dict[str, Any], latencia_segundos: float
    ) -> DictamenFinalGobernanza:
        """`layer1_plan` y `layer2_report` pueden ser dicts (p. ej. `context_analysis['layer1_plan']` y
        `layer2_report` del estado del grafo) o las instancias Pydantic. `latencia_segundos` es el tiempo total
        del pipeline, medido por quien lo orquesta."""
        if isinstance(latencia_segundos, bool) or not isinstance(latencia_segundos, (int, float)) or not math.isfinite(latencia_segundos) or latencia_segundos < 0:
            raise EntradaInvalidaError(f"latencia_segundos debe ser un número finito >= 0, no {latencia_segundos!r}.")
        plan, reporte = _leer_plan(layer1_plan), _leer_reporte(layer2_report)

        ica, detalle = calcular_ica(plan, reporte)
        tcd, dimensiones = calcular_tcd(plan, reporte)
        estado = calcular_estado(plan, reporte)
        return DictamenFinalGobernanza(
            estado_global=estado,
            resumen_ejecutivo=_resumen_ejecutivo(plan, reporte, estado, ica, tcd),
            metricas_tesis=MetricasEvaluacionTesis(
                indice_coincidencia_auditoria_ica=ica, tasa_cobertura_dimensiones_tcd=tcd,
                latencia_total_segundos=float(latencia_segundos), dimensiones_evaluadas=dimensiones, dimensiones_fuera_de_alcance=list(DIMENSIONES_FUERA_DE_ALCANCE), detalle_ica=detalle,
            ),
            datasheet_markdown=renderizar_datasheet(plan, reporte),
            puntos_accion_recomendados=_acciones(plan, reporte, estado),
        )

    def exportar_json(self, dictamen: DictamenFinalGobernanza, filepath: Path) -> Path:
        """Escribe el dictamen completo como JSON (UTF-8, sin NaN). Crea las carpetas que falten. Devuelve la ruta."""
        ruta = Path(filepath)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(dictamen.model_dump_json(indent=2), encoding="utf-8")
        return ruta

    def exportar_datasheet_markdown(self, dictamen: DictamenFinalGobernanza, filepath: Path) -> Path:
        """Escribe solo el `datasheet_markdown` en un archivo `.md` (UTF-8). Crea las carpetas que falten. Devuelve la ruta."""
        ruta = Path(filepath)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(dictamen.datasheet_markdown, encoding="utf-8")
        return ruta


# ---------------------------------------------------------------------------------------------
# Ejemplo ejecutable
# ---------------------------------------------------------------------------------------------


def _ejemplo() -> tuple[Dict[str, Any], Dict[str, Any]]:
    """Plan de la Capa 1 y reporte de la Capa 2 sintéticos y válidos: la Capa 2 se ejecuta de verdad sobre 100 aspirantes
    sintéticos, así que el reporte trae hallazgos de sesgo y k-anonimato crítico."""
    from ..capa2_verificacion.cuantitativa.evaluador_cuantitativo import Capa2EvaluadorCuantitativo, _dataframe_ejemplo, _plan_ejemplo

    plan = _plan_ejemplo()
    plan["clasificacion_riesgo_eu_ai_act"]["justificacion_legal"] = (
        "Sistemas de IA para determinar el acceso a la educación o evaluar a personas [ReglamentoIAUE.md · ANEXO III]."
    )
    plan["evaluacion_sesgo_medicion"].update(
        constructo_Y_star="Mérito y potencial académico del aspirante",
        fundamentacion_teorica="El promedio de notas simplifica el mérito y arrastra desigualdades de acceso [ISO_24027_Sintesis.md · 3.1].",
    )
    plan["instrucciones_para_capa_2"]["parametros_evaluacion"] = {
        "origen": "DECLARADO", "resultado_favorable": None, "umbral_favorable": 4.0, "grupos_referencia": [], "justificacion": "Declarado por quien audita.",
    }
    reporte = Capa2EvaluadorCuantitativo(_dataframe_ejemplo()).ejecutar_plan_auditoria(plan).model_dump(mode="json")
    return plan, reporte


if __name__ == "__main__":
    plan_ejemplo, reporte_ejemplo = _ejemplo()
    dictamen_ejemplo = Capa3ReporteroGobernanza().generar_dictamen(plan_ejemplo, reporte_ejemplo, latencia_segundos=12.4)
    print("=== DICTAMEN (JSON) ===")
    print(dictamen_ejemplo.model_dump_json(indent=2))
    print("\n=== DATASHEET (Markdown) ===")
    print(dictamen_ejemplo.datasheet_markdown)
