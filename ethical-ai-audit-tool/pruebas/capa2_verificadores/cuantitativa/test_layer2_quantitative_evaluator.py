"""Tests de la Capa 2 cuantitativa. Casos con resultado calculado a mano: no se compara el código contra sí mismo."""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from backend.capa2_verificadores.cuantitativa import evaluador_cuantitativo as l2
from backend.capa2_verificadores.cuantitativa.evaluador_cuantitativo import (
    Capa2EvaluadorCuantitativo,
    PlanInvalidoError,
    ReporteCapa2Cuantitativo,
    ResultadoMetricaSesgo,
    clasificar_prueba,
)


def _plan(pruebas, sensibles=("a",), proxies=(), y="y"):
    return {
        "evaluacion_sesgo_medicion": {"variable_Y": y},
        "atributos_y_proxies_identificados": {
            "atributos_directos": list(sensibles),
            "proxies_sospechosas": [{"variable": p, "atributo_sensible_relacionado": sensibles[0], "justificacion": "x"} for p in proxies],
        },
        "instrucciones_para_capa_2": {
            "ejecutar_capa_2": bool(pruebas),
            "pruebas_estadisticas_solicitadas": [{"nombre_prueba": n, "variables_involucradas": list(v), "justificacion": "x"} for n, v in pruebas],
        },
    }


def _binaria(favorables_ref=30, favorables_b=12, n_ref=60, n_b=40):
    """Grupo 'a' (referencia, más frecuente) y grupo 'b'; `y` = 1 favorable."""
    y = [1] * favorables_ref + [0] * (n_ref - favorables_ref) + [1] * favorables_b + [0] * (n_b - favorables_b)
    return pd.DataFrame({"a": ["a"] * n_ref + ["b"] * n_b, "y": y})


def _ejecutar(df, pruebas, **kw):
    sens = kw.pop("sensibles", ("a",))
    proxies = kw.pop("proxies", ())
    return Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(_plan(pruebas, sens, proxies), **kw)


def _unica(reporte):
    assert len(reporte.evaluaciones_sesgo) == 1
    return reporte.evaluaciones_sesgo[0]


# --- DIR y SPD ---------------------------------------------------------------------------------------------------


def test_dir_y_spd_calculados_a_mano_cuando_el_grupo_pierde():
    # referencia a: 30/60 = 0.50; b: 12/40 = 0.30  ->  DIR = 0.6, SPD = 0.2
    dir_, = _ejecutar(_binaria(), [("Disparate impact", ["y", "a"])]).evaluaciones_sesgo
    spd, = _ejecutar(_binaria(), [("Diferencia de paridad estadística", ["y", "a"])]).evaluaciones_sesgo

    assert dir_.valor_calculado == pytest.approx(0.6) and dir_.cumple_criterio is False and dir_.umbral_referencia == "DIR >= 0.80"
    assert spd.valor_calculado == pytest.approx(0.2) and spd.cumple_criterio is False and spd.umbral_referencia == "SPD <= 0.10"


def test_dir_y_spd_cumplen_dentro_de_los_umbrales():
    # b: 18/40 = 0.45  ->  DIR = 0.9, SPD = 0.05
    r = _ejecutar(_binaria(favorables_b=18), [("Disparate impact", ["y"]), ("SPD", ["y"])])

    dir_, spd = r.evaluaciones_sesgo
    assert dir_.valor_calculado == pytest.approx(0.9) and dir_.cumple_criterio
    assert spd.valor_calculado == pytest.approx(0.05) and spd.cumple_criterio
    assert r.resumen_ejecucion["estado_general"] == "APROBADO"


def test_el_umbral_del_80_por_ciento_incluye_exactamente_0_80():
    # b: 16/40 = 0.40 -> DIR = 0.8 exacto
    r = _unica(_ejecutar(_binaria(favorables_b=16), [("Disparate impact", ["y"])]))
    assert r.valor_calculado == pytest.approx(0.8) and r.cumple_criterio


def test_la_referencia_por_defecto_es_el_grupo_con_mayor_tasa_favorable_sin_importar_el_orden():
    # a: 0.50 (n=60), b: 0.30 (n=40), c: 3/3 = 1.00 pero n=3 (< 30): un grupo diminuto no puede ser la referencia
    df = pd.concat([_binaria(), pd.DataFrame({"a": ["c"] * 3, "y": [1, 1, 1]})]).sample(frac=1, random_state=1).reset_index(drop=True)

    r = _unica(_ejecutar(df, [("Disparate impact", ["y"])]))

    assert "Referencia = «a» (el de mayor tasa de resultado favorable entre los grupos con n >= 30)" in r.observacion
    assert r.valor_calculado == pytest.approx(0.6)


def test_con_la_moda_la_disparidad_se_enmascaraba_y_ahora_no():
    # a (moda, n=60): 10% favorable; b (n=40): 50%. La moda como referencia daría DIR(b)=5.0 «sin problema».
    # Con la referencia de mayor tasa (b), el grupo a queda en DIR = 0.2 y reprueba.
    y = [1] * 6 + [0] * 54 + [1] * 20 + [0] * 20
    df = pd.DataFrame({"a": ["a"] * 60 + ["b"] * 40, "y": y})

    r = _unica(_ejecutar(df, [("Disparate impact", ["y"])]))

    assert r.valor_calculado == pytest.approx(0.2) and r.cumple_criterio is False


def test_un_grupo_con_mejor_tasa_que_la_referencia_declarada_no_falla_dir():
    df = _binaria(favorables_b=30)  # a: 0.50, b: 0.75
    por_defecto = _unica(_ejecutar(df, [("Disparate impact", ["y"])]))  # referencia = b -> DIR(a) = 0.667
    declarada = _unica(_ejecutar(df, [("Disparate impact", ["y"])], grupos_referencia={"a": "a"}))  # referencia = a -> DIR(b) = 1.5

    assert por_defecto.valor_calculado == pytest.approx(2 / 3) and not por_defecto.cumple_criterio
    assert declarada.valor_calculado == pytest.approx(1.5) and declarada.cumple_criterio
    assert "declarado por quien audita" in declarada.observacion


def test_un_grupo_de_referencia_declarado_que_no_existe_es_no_concluyente():
    r = _unica(_ejecutar(_binaria(), [("Disparate impact", ["y"])], grupos_referencia={"a": "zzz"}))
    assert not r.concluyente and "«zzz» no existe" in r.observacion


def test_division_por_cero_solo_con_referencia_sin_favorables_y_no_se_aprueba_ni_se_reprueba():
    # Referencia DECLARADA con tasa 0: la razón no está definida.
    declarada = _unica(_ejecutar(_binaria(favorables_ref=0, favorables_b=10), [("Disparate impact", ["y"])], grupos_referencia={"a": "a"}))
    # Nadie recibe el resultado favorable en ningún grupo: tampoco está definida.
    nadie = _unica(_ejecutar(_binaria(favorables_ref=0, favorables_b=0), [("Disparate impact", ["y"])]))

    for r in (declarada, nadie):
        assert r.concluyente is False and r.cumple_criterio is False and r.valor_calculado is None
        assert "NO CONCLUYENTE" in r.observacion and "no está definida" in r.observacion


def test_un_grupo_sin_favorables_frente_a_una_referencia_con_favorables_reprueba_con_dir_cero():
    r = _unica(_ejecutar(_binaria(favorables_ref=0, favorables_b=10), [("Disparate impact", ["y"])]))
    assert r.concluyente and r.valor_calculado == 0.0 and not r.cumple_criterio


def test_y_continua_sin_declarar_el_favorable_no_es_concluyente_y_nunca_aprueba():
    df = pd.DataFrame({"a": ["a"] * 60 + ["b"] * 40, "y": np.linspace(1, 5, 100)})

    reporte = _ejecutar(df, [("Disparate impact", ["y"])])

    r = _unica(reporte)
    assert r.concluyente is False and r.cumple_criterio is False and "umbral_favorable" in r.observacion
    assert reporte.resumen_ejecucion["estado_general"] == "INCOMPLETO" and reporte.resumen_ejecucion["aprobadas"] == 0


def test_umbral_y_resultado_favorable_declarados():
    df = pd.DataFrame({"a": ["a"] * 4 + ["b"] * 4, "y": [5, 5, 3, 3, 5, 3, 3, 3]})  # >=4: a 2/4 = .5, b 1/4 = .25
    con_umbral = _unica(_ejecutar(df, [("Disparate impact", ["y"])], umbral_favorable=4))
    assert con_umbral.valor_calculado == pytest.approx(0.5)

    textual = pd.DataFrame({"a": ["a"] * 4 + ["b"] * 4, "y": ["si", "si", "no", "no", "si", "no", "no", "no"]})
    con_valor = _unica(_ejecutar(textual, [("Disparate impact", ["y"])], resultado_favorable="si"))
    assert con_valor.valor_calculado == pytest.approx(0.5)


def test_y_booleana_o_0_1_se_interpreta_sin_declarar_nada():
    df = _binaria().assign(y=lambda d: d["y"].astype(bool))
    assert _unica(_ejecutar(df, [("Disparate impact", ["y"])])).valor_calculado == pytest.approx(0.6)


def test_los_nulos_de_y_no_cuentan_como_desfavorables():
    df = _binaria()
    df.loc[df.index[:5], "y"] = np.nan  # 5 filas de la referencia quedan fuera de la tasa
    r = _unica(_ejecutar(df, [("Disparate impact", ["y"])]))
    ref = df[(df["a"] == "a")]["y"].dropna()
    assert r.valor_calculado == pytest.approx((12 / 40) / ref.mean())


def test_atributo_numerico_con_muchos_valores_se_agrupa_en_cuartiles():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"a": rng.normal(size=200), "y": rng.integers(0, 2, 200)})
    r = _unica(_ejecutar(df, [("Disparate impact", ["y"])]))
    assert "cuartiles" in r.observacion and r.concluyente


# --- Faltantes ---------------------------------------------------------------------------------------------------


def test_disparidad_de_faltantes_calculada_a_mano():
    # nulos en y: referencia 0/60 = 0; b 10/40 = 0.25
    df = _binaria()
    df.loc[df.index[-10:], "y"] = np.nan

    r = _unica(_ejecutar(df, [("Disparidad de datos faltantes", ["y", "a"])]))

    assert r.valor_calculado == pytest.approx(0.25) and r.cumple_criterio is False
    assert r.umbral_referencia == "Diferencia de faltantes <= 0.05"


def test_en_faltantes_la_referencia_es_el_grupo_con_menos_nulos():
    df = _binaria()
    df.loc[df.index[:6], "y"] = np.nan  # a: 6/60 = 0.10; b: 0/40 -> referencia = b, brecha 0.10
    r = _unica(_ejecutar(df, [("Disparidad de datos faltantes", ["y"])]))
    assert "referencia = «b»" in r.observacion and "el de menor tasa de nulos" in r.observacion
    assert r.valor_calculado == pytest.approx(0.10) and not r.cumple_criterio


def test_sin_nulos_la_disparidad_de_faltantes_es_cero_y_cumple():
    r = _unica(_ejecutar(_binaria(), [("Missingness", ["y"])]))
    assert r.valor_calculado == 0.0 and r.cumple_criterio


def test_faltantes_funciona_aunque_y_no_sea_binaria():
    df = pd.DataFrame({"a": ["a"] * 60 + ["b"] * 40, "y": np.linspace(1, 5, 100)})
    assert _unica(_ejecutar(df, [("Disparidad de datos faltantes", ["y"])])).concluyente


# --- Proxies: información mutua y V de Cramér ------------------------------------------------------------------


def test_proxy_perfectamente_dependiente_tiene_mi_ln2_y_v_uno():
    x = ["p"] * 50 + ["q"] * 50
    df = pd.DataFrame({"a": x, "x": x, "y": [0, 1] * 50})

    mi, v = _ejecutar(df, [("Información mutua y V de Cramér", ["x", "a"])], proxies=("x",)).evaluaciones_sesgo

    assert mi.valor_calculado == pytest.approx(math.log(2)) and mi.cumple_criterio is False and mi.umbral_referencia == "MI < 0.10"
    assert v.valor_calculado == pytest.approx(1.0) and v.cumple_criterio is False


def test_proxy_independiente_tiene_mi_y_v_cero():
    df = pd.DataFrame({"a": ["p", "p", "q", "q"] * 25, "x": ["u", "v", "u", "v"] * 25, "y": [0, 1] * 50})

    mi, v = _ejecutar(df, [("Proxy-atributo", ["x", "a"])], proxies=("x",)).evaluaciones_sesgo

    assert mi.valor_calculado == pytest.approx(0.0, abs=1e-12) and mi.cumple_criterio
    assert v.valor_calculado == pytest.approx(0.0, abs=1e-12) and v.cumple_criterio


def test_la_v_de_cramer_coincide_con_scipy():
    from scipy.stats import chi2_contingency

    df = pd.DataFrame({"a": ["p"] * 40 + ["q"] * 60, "x": ["u"] * 30 + ["v"] * 10 + ["u"] * 20 + ["v"] * 40})
    chi2 = chi2_contingency(pd.crosstab(df["a"], df["x"]), correction=False)[0]

    _, v = _ejecutar(df.assign(y=1), [("V de Cramér", ["x", "a"])], proxies=("x",)).evaluaciones_sesgo

    assert v.valor_calculado == pytest.approx(math.sqrt(chi2 / 100))


def test_proxy_constante_no_rompe_y_no_tiene_asociacion():
    df = pd.DataFrame({"a": ["p", "q"] * 50, "x": ["u"] * 100, "y": [0, 1] * 50})
    mi, v = _ejecutar(df, [("Proxy-atributo", ["x", "a"])], proxies=("x",)).evaluaciones_sesgo
    assert mi.valor_calculado == 0.0 and v.valor_calculado == 0.0 and "constante" in v.observacion


def test_proxy_con_pocas_filas_por_categoria_advierte_el_sesgo_de_la_mi():
    rng = np.random.default_rng(3)
    df = pd.DataFrame({"a": rng.choice(list("pqrs"), 30), "x": rng.choice(list("abcdefghij"), 30), "y": 1})
    mi, _ = _ejecutar(df, [("Proxy-atributo", ["x", "a"])], proxies=("x",)).evaluaciones_sesgo
    assert "sesgada al alza" in mi.observacion


def test_sin_proxy_en_la_prueba_usa_los_del_plan_y_sin_proxies_es_no_concluyente():
    df = pd.DataFrame({"a": ["p", "q"] * 50, "x": ["u", "u", "v", "v"] * 25, "y": 1})
    con = _ejecutar(df, [("Información mutua", [])], proxies=("x",))
    assert [r.variable_evaluada for r in con.evaluaciones_sesgo] == ["x", "x"]
    sin = _ejecutar(df, [("Información mutua", [])])
    assert sin.evaluaciones_sesgo[0].concluyente is False and "no hay variables proxy" in sin.evaluaciones_sesgo[0].observacion


# --- k-anonimato y ficha técnica ---------------------------------------------------------------------------------


def _privacidad(df, sensibles=("a",), proxies=()):
    return Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(_plan([], sensibles, proxies)).evaluacion_privacidad


def test_k_anonimato_con_un_registro_unico_es_critico():
    # clases de equivalencia (a, x): (p,u)=40, (p,v)=30, (q,u)=29, (q,v)=1  ->  k_min = 1, únicos = 1/100
    df = pd.DataFrame({"a": ["p"] * 70 + ["q"] * 30, "x": ["u"] * 40 + ["v"] * 30 + ["u"] * 29 + ["v"], "y": 1})

    p = _privacidad(df, proxies=("x",))

    assert p.k_anonymity_minimo == 1 and p.riesgo_reidentificacion == "CRÍTICO"
    assert p.proporcion_registros_unicos == pytest.approx(0.01)
    assert p.datasheet_resumen["clases_de_equivalencia"] == 4
    assert p.datasheet_resumen["registros_unicos"] == 1  # el conteo viaja con la proporción


@pytest.mark.parametrize("k, riesgo", [(2, "ALTO"), (4, "ALTO"), (5, "MEDIO"), (9, "MEDIO"), (10, "BAJO"), (50, "BAJO")])
def test_niveles_de_riesgo_por_k(k, riesgo):
    df = pd.DataFrame({"a": ["p"] * 100 + ["q"] * k, "y": 1})
    p = _privacidad(df)
    assert p.k_anonymity_minimo == k and p.riesgo_reidentificacion == riesgo and p.proporcion_registros_unicos == 0.0


def test_sin_cuasi_identificadores_o_con_df_vacio_no_se_inventa_un_riesgo():
    sin = Capa2EvaluadorCuantitativo(pd.DataFrame({"y": [1, 2]})).ejecutar_plan_auditoria(_plan([], sensibles=())).evaluacion_privacidad
    vacio = _privacidad(pd.DataFrame({"a": [], "y": []}))

    assert sin.riesgo_reidentificacion == "NO_EVALUABLE" and any("no hay cuasi-identificadores" in a for a in sin.datasheet_resumen["advertencias"])
    assert vacio.riesgo_reidentificacion == "NO_EVALUABLE" and vacio.datasheet_resumen["total_registros"] == 0


def test_los_nulos_de_un_cuasi_identificador_forman_su_propia_clase():
    df = pd.DataFrame({"a": ["p"] * 20 + [None] * 3, "y": 1})
    assert _privacidad(df).k_anonymity_minimo == 3


def test_cuasi_identificador_numerico_continuo_no_se_agrupa_para_el_k():
    df = pd.DataFrame({"a": np.arange(100, dtype=float), "y": 1})  # todos los valores son únicos
    p = _privacidad(df)
    assert p.k_anonymity_minimo == 1 and p.proporcion_registros_unicos == 1.0
    assert not any("cuartiles" in a for a in p.datasheet_resumen["advertencias"])


def test_el_k_del_evaluador_coincide_con_el_de_la_herramienta_del_verificador():
    from backend.nucleo.herramientas.calculo_privacidad import equivalence_class_profile

    df = pd.DataFrame({"edad": np.arange(200, dtype=float) % 37, "genero": ["F", "M"] * 100, "y": 1})
    esperado = equivalence_class_profile(df, ["edad", "genero"], 5)["k"]
    p = _privacidad(df, sensibles=("edad", "genero"))
    assert p.k_anonymity_minimo == esperado


def test_cuasi_identificador_ausente_del_dataframe_se_advierte_sin_fallar():
    p = _privacidad(pd.DataFrame({"a": ["p"] * 20, "y": 1}), proxies=("fantasma",))
    assert p.k_anonymity_minimo == 20 and any("fantasma" in a for a in p.datasheet_resumen["advertencias"])


def test_ficha_tecnica_calculada_a_mano():
    df = pd.DataFrame({"a": ["p", "p", "q", None], "y": [1, 0, 1, np.nan]})  # 8 celdas, 2 nulas

    ficha = _privacidad(df).datasheet_resumen

    assert (ficha["total_registros"], ficha["total_columnas"], ficha["completitud_general_pct"]) == (4, 2, 75.0)
    assert ficha["columnas_con_nulos"] == {"a": 1, "y": 1}
    assert ficha["distribucion_y"]["clases"]["1.0"] == {"n": 2, "pct": 50.0}
    assert ficha["grupos_protegidos"]["a"] == {"p": 2, "q": 1, "<NA>": 1}


def test_la_ficha_de_una_y_continua_resume_la_distribucion():
    ficha = _privacidad(pd.DataFrame({"a": ["p"] * 50, "y": np.linspace(0, 1, 50)})).datasheet_resumen
    assert ficha["distribucion_y"]["tipo"] == "numerica" and ficha["distribucion_y"]["count"] == 50.0


# --- Plan, orquestación y robustez --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "nombre, esperadas",
    [
        ("Disparate Impact Ratio", ["DIR"]),
        ("Razón de impacto dispar (regla del 80%)", ["DIR"]),
        ("Diferencia de paridad estadística", ["SPD"]),
        ("Diferencia de tasas de selección (Paridad Demográfica)", ["DIR", "SPD"]),
        ("Disparidad de datos faltantes en Y", ["FALTANTES"]),
        ("Prueba de V de Cramér / Chi-cuadrado entre x y a", ["PROXY"]),
        ("Información mutua", ["PROXY"]),
        ("Correlación de Spearman", []),
        ("Directorio de variables", []),  # «dir» dentro de otra palabra no es DIR
    ],
)
def test_traduccion_de_nombres_libres_a_pruebas(nombre, esperadas):
    assert clasificar_prueba(nombre) == esperadas


def test_pruebas_no_reconocidas_se_informan_y_no_se_ignoran_en_silencio():
    r = _ejecutar(_binaria(favorables_b=18), [("Disparate impact", ["y"]), ("Test de Spearman", ["y", "a"])])

    assert r.resumen_ejecucion["pruebas_no_soportadas"] == ["Test de Spearman"]
    assert r.resumen_ejecucion["estado_general"] == "INCOMPLETO"  # aprobó lo que corrió, pero faltó algo


def test_estados_generales():
    assert _ejecutar(_binaria(), [("Disparate impact", ["y"])]).resumen_ejecucion["estado_general"] == "REPROBADO"
    assert _ejecutar(_binaria(), []).resumen_ejecucion["estado_general"] == "SIN_PRUEBAS"


def test_resumen_cuenta_aprobadas_fallidas_y_no_concluyentes():
    r = _ejecutar(_binaria(), [("Disparate impact", ["y"]), ("SPD", ["y"]), ("Faltantes", ["y"]), ("DIR", ["fantasma"])], resultado_favorable=1)
    res = r.resumen_ejecucion

    assert (res["total_pruebas"], res["aprobadas"], res["fallidas"], res["no_concluyentes"]) == (3, 1, 2, 0)  # DIR duplicado: se ejecuta una vez


def test_una_prueba_duplicada_en_el_plan_se_ejecuta_una_sola_vez():
    r = _ejecutar(_binaria(), [("Disparate impact", ["y", "a"]), ("Razón de impacto dispar", ["y", "a"])])
    assert len(r.evaluaciones_sesgo) == 1


def test_columna_inexistente_es_no_concluyente_y_no_lanza():
    reporte = Capa2EvaluadorCuantitativo(_binaria()).ejecutar_plan_auditoria(_plan([("Disparate impact", ["y"])], sensibles=("fantasma",)))
    r = _unica(reporte)
    assert r.concluyente is False and "no existe en el DataFrame" in r.observacion


def test_dataframe_vacio_no_rompe_ninguna_prueba():
    vacio = pd.DataFrame({"a": pd.Series([], dtype=object), "y": pd.Series([], dtype=float)})
    reporte = Capa2EvaluadorCuantitativo(vacio).ejecutar_plan_auditoria(
        _plan([("Disparate impact", ["y"]), ("Faltantes", ["y"]), ("Proxy", ["a", "a"])], proxies=("a",)), resultado_favorable=1
    )
    assert all(not r.concluyente for r in reporte.evaluaciones_sesgo) and reporte.evaluacion_privacidad.riesgo_reidentificacion == "NO_EVALUABLE"


def test_columna_de_solo_nulos_no_rompe():
    df = pd.DataFrame({"a": ["p", "q"] * 10, "y": [np.nan] * 20})
    r = _ejecutar(df, [("Disparate impact", ["y"]), ("Faltantes", ["y"])])
    assert not r.evaluaciones_sesgo[0].concluyente and r.evaluaciones_sesgo[1].valor_calculado == 0.0


def test_atributo_de_un_solo_grupo_no_es_concluyente():
    r = _unica(_ejecutar(pd.DataFrame({"a": ["p"] * 10, "y": [0, 1] * 5}), [("Disparate impact", ["y"])]))
    assert not r.concluyente and "al menos 2" in r.observacion


def test_el_plan_puede_llegar_como_json_y_se_valida_su_estructura():
    df = _binaria(favorables_b=18)
    desde_json = Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(json.dumps(_plan([("Disparate impact", ["y"])])))
    assert _unica(desde_json).valor_calculado == pytest.approx(0.9)

    for malo in ({}, {"evaluacion_sesgo_medicion": {}, "atributos_y_proxies_identificados": {}, "instrucciones_para_capa_2": {}}, "no es json", [1]):
        with pytest.raises(PlanInvalidoError):
            Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(malo)
    with pytest.raises(PlanInvalidoError, match="instrucciones_para_capa_2"):
        Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria({"evaluacion_sesgo_medicion": {"variable_Y": "y"}, "atributos_y_proxies_identificados": {}})


def test_acepta_el_plan_real_de_la_capa_1():
    from pruebas.simulacro_capa1 import make_plan

    plan = make_plan(y="y", proxies=("x",), pruebas=(("Razón de impacto dispar", ("y", "gender")),)).model_dump(mode="json")
    df = pd.DataFrame({"y": [1, 0] * 30, "gender": ["F", "M", "M"] * 20, "x": ["u", "v"] * 30})

    reporte = Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(plan)

    assert reporte.evaluaciones_sesgo[0].atributo_sensible == "gender" and reporte.evaluacion_privacidad.datasheet_resumen["cuasi_identificadores_usados"] == ["gender", "x"]


def test_es_determinista_y_no_modifica_el_dataframe():
    df = l2._dataframe_ejemplo()
    copia = df.copy(deep=True)

    a = Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(l2._plan_ejemplo(), umbral_favorable=4.0)
    b = Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(l2._plan_ejemplo(), umbral_favorable=4.0)

    assert a.model_dump_json() == b.model_dump_json()
    pd.testing.assert_frame_equal(df, copia)


def test_no_llama_a_ningun_llm_ni_importa_la_capa_1():
    fuente = open(l2.__file__, encoding="utf-8").read()
    assert "langchain" not in fuente and "layer1_context_agent" not in fuente and "get_llm" not in fuente


def test_esquemas_prohiben_campos_extra_y_serializan_nan_como_null():
    with pytest.raises(ValidationError):
        ResultadoMetricaSesgo(
            prueba="p", variable_evaluada="v", atributo_sensible="a", valor_calculado=1.0, umbral_referencia="u",
            cumple_criterio=True, observacion="o", inesperado=1,
        )
    reporte = _ejecutar(_binaria(favorables_ref=0, favorables_b=0), [("Disparate impact", ["y"])])
    assert json.loads(reporte.model_dump_json())["evaluaciones_sesgo"][0]["valor_calculado"] is None
    with pytest.raises(ValidationError):
        ReporteCapa2Cuantitativo.model_validate({**reporte.model_dump(), "extra": 1})


def test_el_ejemplo_del_modulo_produce_un_reporte_valido_y_detecta_lo_sembrado():
    reporte = Capa2EvaluadorCuantitativo(l2._dataframe_ejemplo()).ejecutar_plan_auditoria(l2._plan_ejemplo(), umbral_favorable=4.0)

    ReporteCapa2Cuantitativo.model_validate_json(reporte.model_dump_json())
    por_prueba = {(r.prueba, r.atributo_sensible): r for r in reporte.evaluaciones_sesgo}
    assert not por_prueba[("Información Mutua Proxy", "estrato_socioeconomico")].cumple_criterio  # el colegio delata el estrato
    assert not por_prueba[("Disparidad de Datos Faltantes (Y)", "estrato_socioeconomico")].cumple_criterio  # faltan más notas en estratos bajos
    assert reporte.resumen_ejecucion["pruebas_no_soportadas"] == ["Correlación de Spearman entre notas y estrato"]


# --- Parámetros de evaluación que trae el plan de la Capa 1 -------------------------------------------------------


def _con_parametros(plan, **parametros):
    plan["instrucciones_para_capa_2"]["parametros_evaluacion"] = parametros
    return plan


def _continua():
    return pd.DataFrame({"a": ["a"] * 60 + ["b"] * 40, "y": [4.5] * 30 + [3.0] * 30 + [4.5] * 12 + [3.0] * 28})


def test_el_plan_declarado_aporta_el_umbral_y_el_grupo_de_referencia():
    plan = _con_parametros(
        _plan([("Disparate impact", ["y"])]), umbral_favorable=4.0, origen="DECLARADO", grupos_referencia=[{"atributo": "a", "grupo": "a"}]
    )

    reporte = Capa2EvaluadorCuantitativo(_continua()).ejecutar_plan_auditoria(plan)

    r = _unica(reporte)
    assert r.concluyente and r.valor_calculado == pytest.approx(0.6) and "Y >= 4.0" in r.observacion and "declarado" in r.observacion
    assert reporte.resumen_ejecucion["parametros_no_confirmados"] == [] and reporte.resumen_ejecucion["estado_general"] == "REPROBADO"


def test_lo_que_declara_quien_llama_manda_sobre_lo_del_plan():
    plan = _con_parametros(_plan([("Disparate impact", ["y"])]), umbral_favorable=3.5, origen="PROPUESTO_POR_LLM")

    r = _unica(Capa2EvaluadorCuantitativo(_continua()).ejecutar_plan_auditoria(plan, umbral_favorable=4.0))

    assert "Y >= 4.0" in r.observacion and "ATENCIÓN" not in r.observacion  # el umbral de la persona se usa y está confirmado


def test_parametros_propuestos_por_el_llm_se_usan_pero_se_marcan_y_impiden_el_aprobado():
    df = pd.DataFrame({"a": ["a"] * 60 + ["b"] * 40, "y": [4.5] * 30 + [3.0] * 30 + [4.5] * 18 + [3.0] * 22})  # DIR 0.9: cumple
    plan = _con_parametros(_plan([("Disparate impact", ["y"])]), umbral_favorable=4.0, origen="PROPUESTO_POR_LLM")

    reporte = Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(plan)

    r = _unica(reporte)
    assert r.concluyente and r.cumple_criterio and "ATENCIÓN: parámetros propuestos por el LLM" in r.observacion
    assert reporte.resumen_ejecucion["parametros_no_confirmados"] == ["Disparate Impact Ratio (DIR) · y ~ a"]
    assert reporte.resumen_ejecucion["estado_general"] == "INCOMPLETO"  # un aprobado sobre un umbral inventado no cuenta


def test_un_grupo_de_referencia_propuesto_por_el_llm_tambien_se_marca():
    plan = _con_parametros(
        _plan([("Disparate impact", ["y"])]), origen="PROPUESTO_POR_LLM", grupos_referencia=[{"atributo": "a", "grupo": "a"}]
    )

    reporte = Capa2EvaluadorCuantitativo(_binaria(favorables_b=18)).ejecutar_plan_auditoria(plan)

    assert reporte.resumen_ejecucion["parametros_no_confirmados"] and reporte.resumen_ejecucion["estado_general"] == "INCOMPLETO"


def test_los_faltantes_no_dependen_del_umbral_favorable_asi_que_no_se_marcan():
    plan = _con_parametros(_plan([("Disparidad de datos faltantes", ["y"])]), umbral_favorable=4.0, origen="PROPUESTO_POR_LLM")

    reporte = Capa2EvaluadorCuantitativo(_continua()).ejecutar_plan_auditoria(plan)

    assert reporte.resumen_ejecucion["parametros_no_confirmados"] == [] and reporte.resumen_ejecucion["estado_general"] == "APROBADO"


def test_sin_parametros_en_el_plan_todo_sigue_como_antes():
    reporte = Capa2EvaluadorCuantitativo(_continua()).ejecutar_plan_auditoria(_plan([("Disparate impact", ["y"])]))
    assert not _unica(reporte).concluyente


def test_un_reporte_con_pruebas_no_concluyentes_es_json_estricto_y_se_revalida():
    """Regresión: `model_dump(mode='json')` conservaba NaN y el JSON estricto (API) lo rechazaba."""
    df = pd.DataFrame({"a": ["a"] * 60 + ["b"] * 40, "y": np.linspace(1, 5, 100)})  # Y continua sin favorable declarado
    reporte = _ejecutar(df, [("Disparate impact", ["y"]), ("Faltantes", ["y"])])

    volcado = json.loads(json.dumps(reporte.model_dump(mode="json"), allow_nan=False))  # lanza si hay NaN

    assert volcado["evaluaciones_sesgo"][0]["valor_calculado"] is None
    assert ReporteCapa2Cuantitativo.model_validate(volcado) == reporte


# --- Cuasi-identificadores declarados frente a inferidos ------------------------------------------------------------


def _df_qi():
    """`a` (sensible) tiene 2 clases grandes; `edad` + `zona` forman clases pequeñas: con los declarados k es 1, con `a` sola k es 50."""
    n = 100
    return pd.DataFrame({"a": ["p"] * 50 + ["q"] * 50, "edad": list(range(n)), "zona": ["z1", "z2"] * 50, "y": [1, 0] * 50})


def test_los_cuasi_identificadores_declarados_mandan_sobre_los_inferidos():
    df = _df_qi()
    inferido = Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(_plan([])).evaluacion_privacidad
    declarado = Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(_plan([]), cuasi_identificadores=["edad", "zona"]).evaluacion_privacidad

    assert inferido.k_anonymity_minimo == 50 and inferido.datasheet_resumen["cuasi_identificadores_usados"] == ["a"]
    assert declarado.datasheet_resumen["cuasi_identificadores_usados"] == ["edad", "zona"]  # no se mezclan con los inferidos
    assert declarado.k_anonymity_minimo < inferido.k_anonymity_minimo


def test_el_reporte_dice_si_los_cuasi_identificadores_fueron_declarados_o_inferidos():
    df = _df_qi()
    inferido = Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(_plan([])).evaluacion_privacidad.datasheet_resumen
    declarado = Capa2EvaluadorCuantitativo(df).ejecutar_plan_auditoria(_plan([]), cuasi_identificadores=["zona"]).evaluacion_privacidad.datasheet_resumen

    assert declarado["cuasi_identificadores_origen"].startswith("declarados")
    assert inferido["cuasi_identificadores_origen"].startswith("inferidos") and "nadie los declaró" in inferido["cuasi_identificadores_origen"]


def test_una_declaracion_vacia_o_en_blanco_equivale_a_no_declarar():
    p = Capa2EvaluadorCuantitativo(_df_qi()).ejecutar_plan_auditoria(_plan([]), cuasi_identificadores=["", "  "]).evaluacion_privacidad

    assert p.datasheet_resumen["cuasi_identificadores_usados"] == ["a"] and p.datasheet_resumen["cuasi_identificadores_origen"].startswith("inferidos")


def test_el_nodo_lee_los_cuasi_identificadores_de_la_declaracion_en_lista_o_en_texto(tmp_path):
    from backend.capa2_verificadores.cuantitativa.agente import quantitative_evaluator_node
    from backend.grafo.estado import AuditState

    path = tmp_path / "d.csv"
    _df_qi().to_csv(path, index=False)
    contexto = {"layer1_plan": _plan([])}
    for declarado in (["edad", "zona"], "edad, zona"):
        estado = AuditState(dataset_reference=str(path), dataset_metadata={"quasi_identifiers": declarado}, context_analysis=contexto)
        ficha = quantitative_evaluator_node(estado)["layer2_report"]["evaluacion_privacidad"]["datasheet_resumen"]

        assert ficha["cuasi_identificadores_usados"] == ["edad", "zona"] and ficha["cuasi_identificadores_origen"].startswith("declarados")
