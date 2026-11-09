"""Cálculo de los módulos opcionales de privacidad, con conteos que se verifican a mano."""
import math

import numpy as np
import pandas as pd
import pytest

from backend.nucleo.herramientas.calculo_privacidad import (
    anonymization_scenarios, diversity_profile, generalize_numeric_columns, qi_sensitivity_profile,
)


# --- sensibilidad a los cuasi-identificadores ----------------------------------------------------

def _tabla_ab():
    # (a, b) son todos distintos (k = 1); por a solo hay dos clases de 3 (k = 3); por b hay tres clases de 2 (k = 2)
    return pd.DataFrame({"a": [1, 1, 1, 2, 2, 2], "b": ["x", "y", "z", "x", "y", "z"]})


def test_sensibilidad_k_con_cada_columna_quitada():
    perfil = qi_sensitivity_profile(_tabla_ab(), ["a", "b"], 2)
    assert perfil["baseline"]["k"] == 1 and perfil["baseline"]["share_unique"] == 1.0
    sin = {r["removed"]: r for r in perfil["leave_one_out"]}
    assert sin["b"]["k"] == 3 and sin["a"]["k"] == 2
    assert sin["b"]["remaining"] == ["a"] and sin["b"]["reaches_threshold"] and sin["a"]["reaches_threshold"]


def test_sensibilidad_respeta_el_umbral_declarado():
    sin = {r["removed"]: r for r in qi_sensitivity_profile(_tabla_ab(), ["a", "b"], 3)["leave_one_out"]}
    assert sin["b"]["reaches_threshold"] and not sin["a"]["reaches_threshold"]


def test_sensibilidad_no_serializa_la_serie_de_tamanos():
    assert "sizes" not in qi_sensitivity_profile(_tabla_ab(), ["a", "b"], 2)["baseline"]


# --- diversidad-l --------------------------------------------------------------------------------

def _tabla_diversidad():
    # clase a=1: 3 registros con el mismo valor (homogénea); a=2: 2 registros con 2 valores; a=3: 1 registro
    return pd.DataFrame({"a": [1, 1, 1, 2, 2, 3], "s": ["d", "d", "d", "d", "e", "d"]})


def test_diversidad_cuenta_clases_homogeneas_y_unitarias():
    p = diversity_profile(_tabla_diversidad(), ["a"], "s", 2)
    assert p["n"] == 6 and p["equivalence_classes"] == 3 and p["classes_with_two_or_more_records"] == 2
    assert p["homogeneous_classes"] == 1 and p["records_in_homogeneous_classes"] == 3 and p["share_in_homogeneous_classes"] == 0.5
    assert p["records_in_single_record_classes"] == 1
    assert p["classes_below_l"] == 1 and p["records_in_classes_below_l"] == 3
    assert p["min_distinct_values"] == 1 and p["min_distinct_values_in_classes_with_two_or_more"] == 1


def test_diversidad_entropia_de_una_clase_equilibrada_es_l_igual_a_dos():
    p = diversity_profile(pd.DataFrame({"a": [1, 1], "s": ["d", "e"]}), ["a"], "s", 2)
    assert p["min_entropy_l"] == pytest.approx(2.0, abs=1e-3) and p["classes_below_l"] == 0 and p["homogeneous_classes"] == 0


def test_diversidad_entropia_de_una_clase_desigual_es_menor_que_dos():
    # 3 de «d» y 1 de «e»: H = -(0,75·ln 0,75 + 0,25·ln 0,25); ℓ efectivo = exp(H) ≈ 1,755; hay 2 valores distintos, así que pasa «al menos 2 valores distintos»
    p = diversity_profile(pd.DataFrame({"a": [1, 1, 1, 1], "s": ["d", "d", "d", "e"]}), ["a"], "s", 2)
    h = -(0.75 * math.log(0.75) + 0.25 * math.log(0.25))
    assert p["min_entropy_l"] == pytest.approx(math.exp(h), abs=1e-3) and p["min_entropy_l"] < 2
    assert p["classes_below_l"] == 0 and p["min_distinct_values"] == 2


def test_diversidad_con_l_tres_marca_tambien_las_clases_de_dos_valores():
    p = diversity_profile(_tabla_diversidad(), ["a"], "s", 3)
    assert p["classes_below_l"] == 2 and p["records_in_classes_below_l"] == 5


def test_diversidad_trata_los_ausentes_como_una_clase_y_un_valor_mas():
    df = pd.DataFrame({"a": [1, 1, np.nan, np.nan], "s": ["d", None, "d", "d"]})
    p = diversity_profile(df, ["a"], "s", 2)
    assert p["equivalence_classes"] == 2 and p["homogeneous_classes"] == 1 and p["records_in_homogeneous_classes"] == 2
    assert p["min_distinct_values"] == 1


# --- simulación de anonimización -----------------------------------------------------------------

def _tabla_edades():
    # 10 edades distintas y sexo alternado: con valores exactos todos son únicos (k = 1)
    return pd.DataFrame({"age": list(range(20, 30)), "sex": ["M", "F", "M", "F", "M", "F", "M", "F", "M", "F"]})


def test_generalizacion_agrupa_en_rangos_de_igual_ancho_solo_lo_numerico_con_muchos_valores():
    out, info = generalize_numeric_columns(_tabla_edades(), ["age", "sex"], 2)
    assert info["age"]["generalized"] and info["age"]["distinct_before"] == 10 and info["age"]["distinct_after"] == 2
    assert not info["sex"]["generalized"] and list(out["sex"]) == list(_tabla_edades()["sex"])


def test_generalizacion_no_toca_columnas_con_pocos_valores_ni_booleanas():
    df = pd.DataFrame({"x": [1, 2, 1, 2], "flag": [True, False, True, False]})
    _, info = generalize_numeric_columns(df, ["x", "flag"], 5)
    assert not info["x"]["generalized"] and not info["flag"]["generalized"]


def test_escenarios_con_valores_exactos_todo_es_unico():
    e = anonymization_scenarios(_tabla_edades(), ["age", "sex"], 2, 2)
    assert e["scenarios"]["baseline"]["k"] == 1 and not e["scenarios"]["baseline"]["reaches_threshold"]
    # suprimir las clases menores que 2 elimina todo
    s = e["scenarios"]["suppression_only"]
    assert s["suppressed_records"] == 10 and s["share_suppressed"] == 1.0 and s["records_kept"] == 0 and s["k_after"] is None


def test_escenarios_la_generalizacion_sola_alcanza_k_sin_suprimir():
    # 2 rangos de edad × sexo: (20-24: M×3, F×2) y (25-29: F×3, M×2) → k = 2
    e = anonymization_scenarios(_tabla_edades(), ["age", "sex"], 2, 2)
    g = e["scenarios"]["generalization_only"]
    assert g["applicable"] and g["k"] == 2 and g["reaches_threshold"] and g["share_in_small_classes"] == 0.0
    assert e["scenarios"]["generalization_and_suppression"]["suppressed_records"] == 0
    assert e["least_loss"] == {"scenario": "generalization_only", "share_suppressed": 0.0}


def test_escenarios_sin_columnas_numericas_la_generalizacion_no_aplica():
    df = pd.DataFrame({"a": ["x", "x", "y", "z"], "b": ["m", "m", "n", "n"]})
    e = anonymization_scenarios(df, ["a", "b"], 2, 5)
    assert not e["scenarios"]["generalization_only"]["applicable"] and e["least_loss"]["scenario"] == "suppression_only"
    assert e["scenarios"]["suppression_only"]["suppressed_records"] == 2  # (y, n) y (z, n) tienen un registro cada una


def test_escenarios_no_modifican_el_dataframe_original():
    df = _tabla_edades(); copia = df.copy()
    anonymization_scenarios(df, ["age", "sex"], 2, 2)
    pd.testing.assert_frame_equal(df, copia)


def test_diversidad_entropia_entre_las_clases_que_cumplen_el_conteo_de_valores_distintos():
    # a=1: homogénea (no cumple ℓ = 2); a=2: 3 «d» y 1 «e» (cumple el conteo; ℓ efectiva = exp(H) ≈ 1,755); a=3: 2 «d» y 2 «e» (ℓ efectiva = 2)
    df = pd.DataFrame({"a": [1, 1, 2, 2, 2, 2, 3, 3, 3, 3], "s": ["d", "d", "d", "d", "d", "e", "d", "d", "e", "e"]})
    p = diversity_profile(df, ["a"], "s", 2)
    h = -(0.75 * math.log(0.75) + 0.25 * math.log(0.25))
    assert p["classes_meeting_distinct_l"] == 2 and p["min_entropy_l_in_classes_meeting_distinct_l"] == pytest.approx(math.exp(h), abs=1e-3)
    assert p["min_entropy_l_in_classes_with_two_or_more"] == pytest.approx(1.0, abs=1e-3)  # la homogénea arrastra el mínimo general a 1
    assert diversity_profile(_tabla_diversidad(), ["a"], "s", 3)["min_entropy_l_in_classes_meeting_distinct_l"] is None
