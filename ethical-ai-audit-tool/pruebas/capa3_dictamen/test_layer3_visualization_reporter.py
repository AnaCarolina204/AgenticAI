"""Tests de la Capa 3 (dictamen de gobernanza). Casos con resultado calculado a mano."""
from __future__ import annotations

import copy
import json

import pytest
from pydantic import ValidationError

from backend.capa3_dictamen import reportero_capa3 as l3
from backend.capa2_verificadores.cuantitativa.evaluador_cuantitativo import ReporteCapa2Cuantitativo
from backend.capa3_dictamen.reportero_capa3 import (
    Capa3ReporteroGobernanza,
    DictamenFinalGobernanza,
    EntradaInvalidaError,
    MetricasEvaluacionTesis,
)

DIR = "Disparate Impact Ratio (DIR)"
SPD = "Diferencia de Paridad Estadística (SPD)"
MI = "Información Mutua Proxy"
V = "V de Cramér Proxy"
FALT = "Disparidad de Datos Faltantes (Y)"


def _prueba(prueba, variable="y", atributo="a", valor=0.5, cumple=False, concluyente=True, observacion="obs"):
    return {
        "prueba": prueba, "variable_evaluada": variable, "atributo_sensible": atributo, "valor_calculado": valor,
        "umbral_referencia": "umbral", "cumple_criterio": cumple, "observacion": observacion, "concluyente": concluyente,
    }


def _reporte(pruebas=(), *, estado="REPROBADO", k=10, riesgo="BAJO", unicos=0.0, resumen=None, ficha=None):
    return {
        "resumen_ejecucion": {
            "total_pruebas": len(pruebas), "aprobadas": 0, "fallidas": 0, "no_concluyentes": 0, "pruebas_no_soportadas": [],
            "parametros_no_confirmados": [], "estado_general": estado, **(resumen or {}),
        },
        "evaluaciones_sesgo": list(pruebas),
        "evaluacion_privacidad": {
            "k_anonymity_minimo": k, "proporcion_registros_unicos": unicos, "riesgo_reidentificacion": riesgo,
            "datasheet_resumen": ficha if ficha is not None else {
                "total_registros": 200, "total_columnas": 4, "completitud_general_pct": 97.5, "columnas_con_nulos": {"y": 20},
                "distribucion_y": {"tipo": "categorica", "clases": {"0": {"n": 120, "pct": 60.0}, "1": {"n": 80, "pct": 40.0}}},
                "grupos_protegidos": {"a": {"p": 120, "q": 80}}, "cuasi_identificadores_usados": ["a", "x"], "clases_de_equivalencia": 4, "advertencias": [],
            },
        },
    }


def _plan(idc=60, nivel="ALTO", subtipos=(), proxies=(), legal="ALTO", categoria="3. Educación", pruebas=1, constructo="Mérito", y="y"):
    return {
        "clasificacion_riesgo_eu_ai_act": {"nivel_riesgo": legal, "categoria_anexo_iii": categoria, "justificacion_legal": "Justificación [ReglamentoIAUE.md · ANEXO III]."},
        "evaluacion_sesgo_medicion": {
            "constructo_Y_star": constructo, "variable_Y": y, "idc": idc, "nivel_riesgo": nivel,
            "subtipos_sesgo_detectados": list(subtipos), "fundamentacion_teorica": "Fundamentación.",
        },
        "atributos_y_proxies_identificados": {
            "atributos_directos": ["a"],
            "proxies_sospechosas": [{"variable": p, "atributo_sensible_relacionado": "a", "justificacion": "x"} for p in proxies],
        },
        "instrucciones_para_capa_2": {
            "ejecutar_capa_2": bool(pruebas),
            "pruebas_estadisticas_solicitadas": [{"nombre_prueba": f"p{i}", "variables_involucradas": ["y"], "justificacion": "x"} for i in range(pruebas)],
        },
    }


def _dictamen(plan=None, reporte=None, latencia=1.5):
    return Capa3ReporteroGobernanza().generar_dictamen(plan or _plan(), reporte or _reporte(), latencia)


def _ica(plan, reporte):
    return l3.calcular_ica(l3._leer_plan(plan), l3._leer_reporte(reporte))


# --- ICA ---------------------------------------------------------------------------------------------------------


def test_ica_100_si_todas_las_reprobadas_estaban_previstas():
    reporte = _reporte([_prueba(DIR), _prueba(SPD), _prueba(MI, "x"), _prueba(V, "x")])
    ica, detalle = _ica(_plan(idc=60, proxies=("x",)), reporte)
    assert ica == 100.0 and all("PREVISTA" in d and "NO PREVISTA" not in d for d in detalle)


def test_ica_es_100_por_definicion_si_no_hubo_reprobadas():
    reporte = _reporte([_prueba(DIR, cumple=True), _prueba(MI, "x", cumple=True)], estado="APROBADO")
    ica, detalle = _ica(_plan(), reporte)
    assert ica == 100.0 and "100.0 por definición" in detalle[0]
    assert _ica(_plan(), _reporte([]))[0] == 100.0


def test_ica_es_la_fraccion_de_reprobadas_previstas():
    # reprobadas: DIR (prevista por IDC 60), proxy z (no listada), proxy x (listada), faltantes (sin subtipo) -> 2 de 4
    reporte = _reporte([_prueba(DIR), _prueba(MI, "z"), _prueba(MI, "x"), _prueba(FALT)])
    ica, _ = _ica(_plan(idc=60, proxies=("x",)), reporte)
    assert ica == 50.0


def test_ica_redondea_a_dos_decimales():
    reporte = _reporte([_prueba(DIR), _prueba(MI, "z"), _prueba(MI, "w")])
    assert _ica(_plan(idc=60), reporte)[0] == 33.33


@pytest.mark.parametrize(
    "idc, nivel, prevista",
    [(60, "ALTO", True), (50, "ALTO", True), (30, "MEDIO", True), (49, "MEDIO", True), (10, "BAJO", False), (49, "BAJO", False), (50, "BAJO", True)],
)
def test_dir_y_spd_se_preven_con_idc_50_o_riesgo_de_medicion_no_bajo(idc, nivel, prevista):
    for prueba in (DIR, SPD):
        ica, _ = _ica(_plan(idc=idc, nivel=nivel), _reporte([_prueba(prueba)]))
        assert ica == (100.0 if prevista else 0.0)


def test_un_proxy_se_preve_solo_si_su_columna_esta_en_proxies_sospechosas():
    assert _ica(_plan(proxies=("x",)), _reporte([_prueba(MI, "x")]))[0] == 100.0
    assert _ica(_plan(proxies=("otro",)), _reporte([_prueba(MI, "x")]))[0] == 0.0
    assert _ica(_plan(proxies=()), _reporte([_prueba(V, "x")]))[0] == 0.0


@pytest.mark.parametrize(
    "subtipos, prevista",
    [(("MEDICION_DIFERENCIAL",), True), (("RUI_ETIQUETA",), True), (("PROXY_SIMPLIFICADO",), False), (("SESGO_DE_SELECCION",), False), ((), False)],
)
def test_faltantes_se_preve_con_medicion_diferencial_o_rui_etiqueta(subtipos, prevista):
    ica, _ = _ica(_plan(subtipos=subtipos), _reporte([_prueba(FALT)]))
    assert ica == (100.0 if prevista else 0.0)


def test_una_prueba_no_concluyente_no_cuenta_como_reprobada():
    """La Capa 2 le pone cumple_criterio=False a las no concluyentes: no deben bajar ni subir el ICA."""
    reporte = _reporte([_prueba(DIR), _prueba(MI, "z", valor=None, cumple=False, concluyente=False)])
    assert _ica(_plan(idc=60), reporte)[0] == 100.0  # 1 reprobada real, prevista; la no concluyente se ignora
    solo_no_concluyentes = _reporte([_prueba(DIR, valor=None, cumple=False, concluyente=False)], estado="INCOMPLETO")
    assert _ica(_plan(), solo_no_concluyentes)[0] == 100.0


def test_una_prueba_que_no_se_reconoce_no_cuenta_como_prevista():
    ica, detalle = _ica(_plan(idc=90), _reporte([_prueba("Prueba rara de Spearman")]))
    assert ica == 0.0 and "sin regla de previsión" in detalle[0]


# --- TCD ---------------------------------------------------------------------------------------------------------


def _tcd(plan=None, reporte=None):
    return l3.calcular_tcd(l3._leer_plan(plan or _plan()), l3._leer_reporte(reporte or _reporte([_prueba(DIR)], riesgo="BAJO")))


def test_tcd_maximo_50_porque_el_proyecto_evalua_equidad_y_privacidad():
    assert _tcd() == (50.0, ["Equidad", "Privacidad"])


def test_equidad_exige_al_menos_una_prueba_concluyente():
    reporte = _reporte([_prueba(DIR, valor=None, concluyente=False)], estado="INCOMPLETO")
    tcd, evaluadas = _tcd(reporte=reporte)
    assert tcd == 25.0 and "Equidad" not in evaluadas
    assert _tcd(reporte=_reporte([]))[0] == 25.0


def test_privacidad_no_se_cuenta_si_no_fue_evaluable():
    tcd, evaluadas = _tcd(reporte=_reporte([_prueba(DIR)], k=0, riesgo="NO_EVALUABLE"))
    assert tcd == 25.0 and "Privacidad" not in evaluadas


@pytest.mark.parametrize("plan", [
    _plan(), _plan(constructo=""), _plan(y=" "), _plan(legal="NO_DETERMINABLE", categoria=None), _plan(pruebas=0), _plan(legal="MINIMO", categoria=None),
])
def test_transparencia_y_responsabilidad_nunca_suman_aunque_el_contexto_este_declarado(plan):
    """Y*, Y y la clasificación legal declarados son contexto, no una evaluación de explicabilidad ni de gobernanza (trabajo futuro)."""
    _, evaluadas = _tcd(plan=plan)

    assert "Transparencia" not in evaluadas and "Responsabilidad" not in evaluadas


def test_el_dictamen_declara_las_dimensiones_fuera_de_alcance_y_que_el_ica_es_provisional():
    plan, reporte = l3._ejemplo()
    m = Capa3ReporteroGobernanza().generar_dictamen(plan, reporte, 12.4).metricas_tesis

    assert m.dimensiones_fuera_de_alcance == ["Transparencia", "Responsabilidad"]
    assert m.ica_validado_por_expertos is None and "indicador interno de esta ejecución" in m.nota_ica


def test_tcd_puede_ser_0_25_50_75_o_100():
    vacio = _reporte([], k=0, riesgo="NO_EVALUABLE", estado="SIN_PRUEBAS")
    peor = _plan(legal="NO_DETERMINABLE", categoria=None, pruebas=0, constructo="")
    assert l3.calcular_tcd(l3._leer_plan(peor), l3._leer_reporte(vacio)) == (0.0, [])


# --- Estado global -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "estado_capa2, riesgo, legal, esperado",
    [
        ("REPROBADO", "BAJO", "ALTO", "REPROBADO"),
        ("INCOMPLETO", "BAJO", "ALTO", "INCOMPLETO_CON_ALERTAS"),
        ("APROBADO", "BAJO", "ALTO", "APROBADO"),
        ("APROBADO", "MEDIO", "ALTO", "APROBADO"),
        ("APROBADO", "CRÍTICO", "ALTO", "REPROBADO"),  # nunca APROBADO con k = 1
        ("APROBADO", "ALTO", "ALTO", "INCOMPLETO_CON_ALERTAS"),
        ("APROBADO", "NO_EVALUABLE", "ALTO", "INCOMPLETO_CON_ALERTAS"),
        ("SIN_PRUEBAS", "BAJO", "ALTO", "INCOMPLETO_CON_ALERTAS"),
        ("APROBADO", "BAJO", "NO_DETERMINABLE", "INCOMPLETO_CON_ALERTAS"),
        ("INCOMPLETO", "CRÍTICO", "ALTO", "REPROBADO"),  # gana el más grave
        ("REPROBADO", "NO_EVALUABLE", "NO_DETERMINABLE", "REPROBADO"),
    ],
)
def test_estado_global_hereda_el_de_la_capa_2_y_se_queda_con_el_mas_grave(estado_capa2, riesgo, legal, esperado):
    plan = _plan(legal=legal, categoria=None if legal == "NO_DETERMINABLE" else "3. Educación")
    assert _dictamen(plan, _reporte([], estado=estado_capa2, riesgo=riesgo, k=1 if riesgo == "CRÍTICO" else 10)).estado_global == esperado


def test_un_estado_desconocido_de_la_capa_2_no_se_aprueba():
    assert _dictamen(reporte=_reporte([], estado="RARO")).estado_global == "INCOMPLETO_CON_ALERTAS"


# --- Datasheet ---------------------------------------------------------------------------------------------------


def _secciones(md):
    return [linea for linea in md.splitlines() if linea.startswith("## ") or linea.startswith("# ")]


def test_datasheet_tiene_las_secciones_pedidas_en_orden():
    md = _dictamen(reporte=_reporte([_prueba(DIR)])).datasheet_markdown
    assert _secciones(md) == [
        "# Datasheet for Dataset", "## 1. Motivation & Intended Use",
        "## 2. Dataset Composition & Completeness", "## 3. Proceso de recolección (declarado por la persona, no verificado)", "## 4. Usos (Uses)",
        "## 5. Bias & Fairness Evaluation", "## 6. Privacy & Anonymity Analysis", "## 7. Notas y límites",
    ]


def test_datasheet_origen_marca_declarado_no_se_sabe_y_sin_declarar():
    decl = {"collection_consent": "consentimiento informado", "dataset_creator": "Oficina de admisiones", "dataset_funder": "No sé", "known_limitations": "solo seis departamentos"}
    md = Capa3ReporteroGobernanza().generar_dictamen(_plan(), _reporte(), 1.5, declaraciones=decl).datasheet_markdown
    assert "**Quién creó el dataset:** Oficina de admisiones" in md
    assert "**Quién lo financió:** ❔ la persona declaró que no se sabe" in md
    assert "**Dónde está documentado:** ⚪ sin declarar" in md
    assert "no evalúa si la organización es confiable" in md


def test_datasheet_riesgos_cita_la_prueba_que_los_respalda():
    md = _dictamen(reporte=_reporte([_prueba(DIR, valor=0.6)])).datasheet_markdown
    riesgos = md.split("### Riesgos")[1].split("## 5.")[0]
    assert "| DIR" in riesgos or DIR in riesgos


def test_datasheet_incluye_los_valores_de_cada_seccion():
    reporte = _reporte([_prueba(DIR, valor=0.6), _prueba(SPD, valor=0.2), _prueba(MI, "x", valor=0.189), _prueba(FALT, valor=0.13)], k=1, riesgo="CRÍTICO", unicos=0.015)
    md = _dictamen(_plan(proxies=("x",), subtipos=("PROXY_SIMPLIFICADO",)), reporte).datasheet_markdown

    for esperado in (
        "**Intención (Y\\*):** Mérito", "**Columna objetivo (Y):** `y`", "IDC):** 60/100 — riesgo de medición ALTO", "**Nivel de riesgo (EU AI Act):** ALTO — 3. Educación",
        "**Total de registros:** 200", "**Total de columnas:** 4", "**Completitud general:** 97.50 %", "| 0 | 120 | 60.00 |", "`a`: p = 120, q = 80",
        "### Disparate Impact Ratio (DIR)", "### Statistical Parity Difference (SPD)", "### Dependencia de variables proxy", "### Disparidad de datos faltantes",
        "| y | a | 0.600 |", "| x | a | 0.189 |", "**k-anonimato mínimo:** 1", "**Registros únicos expuestos (k = 1):** 1.50%", "**Riesgo de reidentificación:** CRÍTICO",
    ):
        assert esperado in md, esperado


def test_datasheet_marca_las_no_concluyentes_y_no_inventa_un_valor():
    md = _dictamen(reporte=_reporte([_prueba(DIR, valor=None, concluyente=False)], estado="INCOMPLETO")).datasheet_markdown
    assert "⚪ no concluyente" in md and "| n/d |" in md and "✅" not in md and "❌" not in md


def test_datasheet_escapa_las_barras_en_las_tablas():
    md = _dictamen(reporte=_reporte([_prueba(DIR, variable="col|rara")])).datasheet_markdown
    assert "| col\\|rara |" in md


def test_datasheet_sin_pruebas_y_sin_distribucion_lo_dice():
    ficha = {"total_registros": 0, "total_columnas": 0, "completitud_general_pct": 0.0, "distribucion_y": None, "grupos_protegidos": {}}
    md = _dictamen(reporte=_reporte([], k=0, riesgo="NO_EVALUABLE", estado="SIN_PRUEBAS", ficha=ficha)).datasheet_markdown
    assert "La Capa 2 no ejecutó pruebas de sesgo." in md and "No disponible." in md and "NO_EVALUABLE" in md


def test_datasheet_con_y_numerica_muestra_estadisticos():
    ficha = {"total_registros": 10, "total_columnas": 2, "completitud_general_pct": 100.0, "distribucion_y": {"tipo": "numerica", "count": 10.0, "mean": 3.5}, "grupos_protegidos": {}}
    md = _dictamen(reporte=_reporte([], ficha=ficha)).datasheet_markdown
    assert "Variable numérica (estadísticos):" in md and "- mean: 3.5000" in md


def test_datasheet_advierte_de_parametros_no_confirmados_y_pruebas_no_soportadas():
    resumen = {"pruebas_no_soportadas": ["Test de Spearman"], "parametros_no_confirmados": ["DIR · y ~ a"]}
    md = _dictamen(reporte=_reporte([_prueba(DIR)], resumen=resumen)).datasheet_markdown
    assert "Test de Spearman" in md and "⚠️ Parámetros propuestos por el LLM" in md and "DIR · y ~ a" in md


def test_datasheet_es_determinista_y_no_lleva_fecha():
    a, b = _dictamen(reporte=_reporte([_prueba(DIR)])), _dictamen(reporte=_reporte([_prueba(DIR)]))
    assert a.model_dump_json() == b.model_dump_json()
    import re

    assert not re.search(r"\b20\d\d-\d\d-\d\d\b", a.datasheet_markdown)


# --- Acciones recomendadas y resumen -------------------------------------------------------------------------------


def test_acciones_cubren_cada_tipo_de_hallazgo_y_la_privacidad_va_primero():
    reporte = _reporte([_prueba(DIR), _prueba(MI, "x"), _prueba(FALT)], k=1, riesgo="CRÍTICO", unicos=0.02)
    acciones = _dictamen(_plan(idc=60, proxies=("x",)), reporte).puntos_accion_recomendados

    assert acciones[0].startswith("PRIVACIDAD (CRÍTICO)") and "k ≥ 5" in acciones[0]
    texto = "\n".join(acciones)
    for esperado in ("EQUIDAD:", "PROXY:", "FALTANTES:", "no imputes con una media global", "CUMPLIMIENTO:", "MEDICIÓN: IDC 60/100"):
        assert esperado in texto, esperado


def test_acciones_para_no_concluyentes_no_soportadas_y_parametros_no_confirmados():
    reporte = _reporte(
        [_prueba(DIR, valor=None, concluyente=False, observacion="NO CONCLUYENTE: declara umbral_favorable")],
        estado="INCOMPLETO", resumen={"pruebas_no_soportadas": ["Spearman"], "parametros_no_confirmados": ["DIR · y ~ a"]},
    )
    texto = "\n".join(_dictamen(_plan(idc=10, nivel="BAJO"), reporte).puntos_accion_recomendados)

    assert "COMPLETAR:" in texto and "declara umbral_favorable" in texto
    assert "EJECUTAR MANUALMENTE" in texto and "Spearman" in texto and "CONFIRMAR PARÁMETROS" in texto and "favorable_threshold" in texto


def test_accion_de_revision_legal_si_el_uso_no_se_pudo_clasificar():
    acciones = _dictamen(_plan(legal="NO_DETERMINABLE", categoria=None, idc=10, nivel="BAJO"), _reporte([], estado="APROBADO")).puntos_accion_recomendados
    assert any(a.startswith("REVISIÓN LEGAL") for a in acciones)


def test_sin_hallazgos_hay_una_unica_accion_de_documentacion():
    acciones = _dictamen(_plan(idc=10, nivel="BAJO", legal="MINIMO", categoria=None), _reporte([_prueba(DIR, cumple=True)], estado="APROBADO")).puntos_accion_recomendados
    assert len(acciones) == 1 and acciones[0].startswith("Sin acciones críticas")


def test_privacidad_no_evaluable_pide_declarar_cuasi_identificadores():
    acciones = _dictamen(reporte=_reporte([], k=0, riesgo="NO_EVALUABLE")).puntos_accion_recomendados
    assert any("declara los cuasi-identificadores" in a for a in acciones)


def test_el_resumen_ejecutivo_nombra_estado_riesgo_idc_pruebas_privacidad_y_metricas():
    d = _dictamen(_plan(idc=60), _reporte([_prueba(DIR), _prueba(SPD, cumple=True)], resumen={"total_pruebas": 2, "aprobadas": 1, "fallidas": 1}, k=1, riesgo="CRÍTICO", unicos=0.01))
    r = d.resumen_ejecutivo
    for esperado in ("Dictamen: REPROBADO.", "riesgo alto según el EU AI Act (3. Educación)", "IDC de 60/100", "ejecutó 2 pruebas: 1 cumplen, 1 no cumplen",
                     "k mínimo 1 y 1.0% de registros únicos", "reidentificación crítico", "coincidencia entre capas", "convenciones"):
        assert esperado in r, esperado


# --- Entradas, esquemas y exportación -----------------------------------------------------------------------------------


def test_acepta_el_plan_real_de_la_capa_1_y_el_reporte_real_de_la_capa_2():
    from pruebas.simulacro_capa1 import make_plan

    plan1 = make_plan(y="y", proxies=("x",), subtipos=("MEDICION_DIFERENCIAL",), evidencia=("e",))  # instancia Pydantic de la Capa 1
    reporte2 = ReporteCapa2Cuantitativo.model_validate(_reporte([_prueba(DIR), _prueba(FALT)]))  # instancia Pydantic de la Capa 2

    d_instancias = Capa3ReporteroGobernanza().generar_dictamen(plan1, reporte2, 3.0)
    d_dicts = Capa3ReporteroGobernanza().generar_dictamen(plan1.model_dump(mode="json"), reporte2.model_dump(mode="json"), 3.0)

    assert d_instancias.model_dump_json() == d_dicts.model_dump_json()
    assert d_instancias.metricas_tesis.indice_coincidencia_auditoria_ica == 100.0  # faltantes prevista por MEDICION_DIFERENCIAL


def test_no_modifica_las_entradas():
    plan, reporte = _plan(proxies=("x",)), _reporte([_prueba(DIR), _prueba(MI, "x")])
    copia_plan, copia_reporte = copy.deepcopy(plan), copy.deepcopy(reporte)
    _dictamen(plan, reporte)
    assert plan == copia_plan and reporte == copia_reporte


def test_reporte_de_la_capa_2_con_valor_nulo_se_acepta():
    """La Capa 2 guarda las pruebas no concluyentes con valor null (JSON estricto)."""
    reporte = json.loads(json.dumps(_reporte([_prueba(DIR, valor=None, concluyente=False)], estado="INCOMPLETO"), allow_nan=False))
    assert _dictamen(reporte=reporte).estado_global == "INCOMPLETO_CON_ALERTAS"


@pytest.mark.parametrize("malo", [None, "texto", 5, [], {}, {"clasificacion_riesgo_eu_ai_act": {}}])
def test_plan_invalido_lista_los_campos_con_problemas(malo):
    with pytest.raises(EntradaInvalidaError):
        Capa3ReporteroGobernanza().generar_dictamen(malo, _reporte(), 1.0)


def test_plan_sin_idc_dice_que_campo_falta():
    plan = _plan()
    del plan["evaluacion_sesgo_medicion"]["idc"]
    with pytest.raises(EntradaInvalidaError, match="idc"):
        _dictamen(plan)


@pytest.mark.parametrize("malo", [None, "texto", [], {}, {"resumen_ejecucion": {}}])
def test_reporte_invalido(malo):
    with pytest.raises(EntradaInvalidaError):
        Capa3ReporteroGobernanza().generar_dictamen(_plan(), malo, 1.0)


@pytest.mark.parametrize("latencia", [-1, float("nan"), float("inf"), "12", None, True])
def test_latencia_invalida(latencia):
    with pytest.raises(EntradaInvalidaError, match="latencia_segundos"):
        _dictamen(latencia=latencia)


def test_latencia_cero_y_entera_son_validas():
    assert _dictamen(latencia=0).metricas_tesis.latencia_total_segundos == 0.0
    assert _dictamen(latencia=7).metricas_tesis.latencia_total_segundos == 7.0


def test_los_esquemas_de_salida_prohiben_campos_extra_y_acotan_las_metricas():
    d = _dictamen()
    with pytest.raises(ValidationError):
        DictamenFinalGobernanza.model_validate({**d.model_dump(), "extra": 1})
    with pytest.raises(ValidationError):
        DictamenFinalGobernanza.model_validate({**d.model_dump(), "estado_global": "TAL VEZ"})
    base = d.metricas_tesis.model_dump()
    for campo, valor in (("indice_coincidencia_auditoria_ica", 100.1), ("tasa_cobertura_dimensiones_tcd", -1.0), ("latencia_total_segundos", -0.1)):
        with pytest.raises(ValidationError):
            MetricasEvaluacionTesis.model_validate({**base, campo: valor})


def test_exportar_json_y_markdown(tmp_path):
    reportero, dictamen = Capa3ReporteroGobernanza(), _dictamen(reporte=_reporte([_prueba(DIR, variable="ñandú")]))

    ruta_json = reportero.exportar_json(dictamen, tmp_path / "salida" / "anidada" / "dictamen.json")
    ruta_md = reportero.exportar_datasheet_markdown(dictamen, tmp_path / "salida" / "datasheet.md")

    assert DictamenFinalGobernanza.model_validate_json(ruta_json.read_text(encoding="utf-8")) == dictamen
    assert ruta_md.read_text(encoding="utf-8") == dictamen.datasheet_markdown and "ñandú" in ruta_md.read_text(encoding="utf-8")
    json.loads(ruta_json.read_text(encoding="utf-8"))  # JSON válido


def test_no_usa_llm_ni_importa_la_capa_1():
    from pathlib import Path
    carpeta = Path(l3.__file__).parent
    archivos = [*carpeta.glob("*.py"), carpeta.parent / "esquemas" / "dictamen.py"]  # la lógica ya no está toda en reportero_capa3.py
    assert len(archivos) >= 7
    for archivo in archivos:
        fuente = archivo.read_text(encoding="utf-8")
        assert "langchain" not in fuente and "layer1_context_agent" not in fuente and "get_llm" not in fuente, archivo.name


def test_la_logica_vive_en_el_modulo_que_le_corresponde():
    from backend.capa3_dictamen import evaluador_dictamen, generador_datasheet, metricas_ica_tcd
    from backend.esquemas import dictamen
    assert l3.calcular_ica.__module__ == metricas_ica_tcd.__name__ and l3.calcular_tcd.__module__ == metricas_ica_tcd.__name__
    assert l3.calcular_estado.__module__ == evaluador_dictamen.__name__
    assert l3.renderizar_datasheet.__module__ == generador_datasheet.__name__
    assert l3.DictamenFinalGobernanza.__module__ == dictamen.__name__


def test_el_ejemplo_del_modulo_es_coherente_con_lo_sembrado():
    plan, reporte = l3._ejemplo()
    d = Capa3ReporteroGobernanza().generar_dictamen(plan, reporte, 12.4)

    assert d.estado_global == "REPROBADO"  # k = 1 y pruebas reprobadas
    assert d.metricas_tesis.indice_coincidencia_auditoria_ica == pytest.approx(83.33)  # 5 de 6 previstas; faltantes no
    assert d.metricas_tesis.tasa_cobertura_dimensiones_tcd == 50.0 and d.metricas_tesis.latencia_total_segundos == 12.4
    assert d.puntos_accion_recomendados[0].startswith("PRIVACIDAD (CRÍTICO)")


def test_el_resumen_ejecutivo_dice_de_donde_salieron_los_cuasi_identificadores():
    plan, reporte = l3._ejemplo()
    reporte["evaluacion_privacidad"]["datasheet_resumen"]["cuasi_identificadores_origen"] = "declarados por quien audita"

    texto = Capa3ReporteroGobernanza().generar_dictamen(plan, reporte, 1.0).resumen_ejecutivo

    assert "Cuasi-identificadores declarados por quien audita:" in texto


def test_datasheet_recoleccion_y_usos_marcan_lo_declarado_y_lo_que_falta():
    decl = {"collection_consent": "consentimiento informado por escrito", "dataset_unsuitable_uses": "decisiones de libertad condicional"}
    md = Capa3ReporteroGobernanza().generar_dictamen(_plan(), _reporte(), 1.5, declaraciones=decl).datasheet_markdown
    assert "**Consentimiento de las personas:** consentimiento informado por escrito" in md
    assert "**Revisión ética:** ⚪ sin declarar" in md
    assert "**Para qué NO debería usarse:** decisiones de libertad condicional" in md
    assert "no se puede juzgar si los datos se obtuvieron de forma aceptable" in md
