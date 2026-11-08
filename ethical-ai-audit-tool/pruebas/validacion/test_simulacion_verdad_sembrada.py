"""Propiedades de los verificadores con la verdad sembrada (versión corta del estudio de `evaluacion/simulacion/`).

Cada prueba repite un escenario con varias semillas y comprueba la propiedad estadística, no un valor puntual:
sin sesgo sembrado casi nunca se detecta; con un sesgo grande casi siempre; el k-anonimato es exacto.
"""
import numpy as np
import pytest

from backend.capa2_verificadores.privacidad.reidentificacion.verificador import check_reidentification
from backend.capa2_verificadores.sesgos.condicionada.verificador import check_conditional_disparity
from backend.capa2_verificadores.sesgos.disparidad_errores.verificador import check_error_disparity
from backend.capa2_verificadores.sesgos.disparidad_tasas.verificador import check_disparity
from backend.capa2_verificadores.sesgos.faltantes.verificador import check_missingness
from utilidades.sesgo_plantado import conditional_dataset, disparity_dataset, error_dataset, kanon_dataset, missingness_dataset

SEMILLAS = range(20)


def tasa_deteccion(estados):
    return sum(s == "SUPPORTED" for s in estados) / len(estados)


@pytest.mark.parametrize("n", [200, 1000])
def test_disparidad_sin_sesgo_sembrado_casi_nunca_se_detecta(n):
    estados = [check_disparity(disparity_dataset({"A": n, "B": n}, {"A": 0.5, "B": 0.5}, seed=s), "resultado", "grupo", 1, "A").status.value
               for s in SEMILLAS]
    assert tasa_deteccion(estados) <= 0.05


@pytest.mark.parametrize("n", [200, 1000])
def test_disparidad_con_razon_05_casi_siempre_se_detecta(n):
    estados = [check_disparity(disparity_dataset({"A": n, "B": n}, {"A": 0.5, "B": 0.25}, seed=s), "resultado", "grupo", 1, "A").status.value
               for s in SEMILLAS]
    assert tasa_deteccion(estados) >= 0.95


def test_disparidad_por_encima_del_umbral_no_se_reporta_como_sesgo():
    # razón sembrada 0,95 con muestras grandes: la diferencia puede ser significativa, pero no cruza el 0,8
    estados = [check_disparity(disparity_dataset({"A": 5000, "B": 5000}, {"A": 0.5, "B": 0.475}, seed=s), "resultado", "grupo", 1, "A").status.value
               for s in range(10)]
    assert tasa_deteccion(estados) == 0


def test_disparidad_con_grupos_muy_pequenos_no_concluye_en_lugar_de_inventar():
    f = check_disparity(disparity_dataset({"A": 20, "B": 20}, {"A": 0.5, "B": 0.1}, seed=0), "resultado", "grupo", 1, "A")
    assert f.status.value == "INCONCLUSIVE"


@pytest.mark.parametrize("mecanismo, esperado", [("mediated", False), ("direct", True)])
def test_condicionada_distingue_brecha_explicada_de_brecha_directa(mecanismo, esperado):
    estados = [check_conditional_disparity(conditional_dataset(1000, mecanismo, seed=s)[0], "resultado", "grupo", 1, ["formacion", "horas"]).status.value
               for s in range(10)]
    if esperado:
        assert tasa_deteccion(estados) >= 0.8
    else:
        assert tasa_deteccion(estados) <= 0.1


@pytest.mark.parametrize("tpr_b, esperado", [(0.8, False), (0.5, True)])
def test_errores_sembrados_se_recuperan(tpr_b, esperado):
    estados = [check_error_disparity(error_dataset({"A": 1000, "B": 1000}, {"A": 0.8, "B": tpr_b}, {"A": 0.2, "B": 0.2}, seed=s),
                                     "decision", 1, "real", 1, "grupo", "A").status.value for s in SEMILLAS]
    assert (tasa_deteccion(estados) >= 0.8) if esperado else (tasa_deteccion(estados) <= 0.05)


@pytest.mark.parametrize("tipo, esperado", [("mcar", False), ("group", True), ("mar", True)])
def test_faltantes_sembrados_se_recuperan(tipo, esperado):
    estados = [check_missingness(missingness_dataset(3000, tipo, seed=s), "resultado", "grupo").status.value for s in range(10)]
    assert (tasa_deteccion(estados) >= 0.8) if esperado else (tasa_deteccion(estados) <= 0.1)


def test_faltantes_que_dependen_del_propio_resultado_son_un_limite_declarado():
    # MNAR: la falta depende de Y, que no se observa; el verificador no puede verlo y no debe fingir que lo descarta
    f = check_missingness(missingness_dataset(3000, "mnar", seed=0), "resultado", "grupo")
    assert f.limits, "el hallazgo debe declarar sus límites"
    assert any("no observ" in l.lower() or "propio" in l.lower() or "valor de y" in l.lower() or "mnar" in l.lower() for l in f.limits), f.limits


def test_k_anonimato_y_registros_unicos_exactos_en_configuraciones_aleatorias():
    rng = np.random.default_rng(7)
    for s in range(60):
        tam = [int(x) for x in rng.choice([1, 1, 2, 3, 5, 8, 13], size=int(rng.integers(5, 80)))]
        m = check_reidentification(kanon_dataset(tam, seed=s), ["zona", "franja_edad", "sexo"], "diagnostico", 5).measurements
        assert m["k_min"] == min(tam)
        assert m["unique_records"] == tam.count(1)


def test_k_anonimato_no_cambia_al_reordenar_las_filas():
    df = kanon_dataset([1, 2, 3, 8, 13], seed=0)
    a = check_reidentification(df, ["zona", "franja_edad", "sexo"], "diagnostico", 5).measurements
    b = check_reidentification(df.sample(frac=1.0, random_state=99), ["zona", "franja_edad", "sexo"], "diagnostico", 5).measurements
    assert (a["k_min"], a["unique_records"], a["equivalence_classes"]) == (b["k_min"], b["unique_records"], b["equivalence_classes"])


def test_disparidad_no_depende_del_orden_de_las_filas_ni_del_nombre_de_los_grupos():
    df = disparity_dataset({"A": 500, "B": 500}, {"A": 0.6, "B": 0.3}, seed=3)
    f1 = check_disparity(df, "resultado", "grupo", 1, "A")
    renombrado = df.assign(grupo=df.grupo.map({"A": "grupo_x", "B": "grupo_y"})).sample(frac=1.0, random_state=1)
    f2 = check_disparity(renombrado, "resultado", "grupo", 1, "grupo_x")
    assert f1.status == f2.status
    assert f1.measurements["ratio_lowest_over_highest"] == pytest.approx(f2.measurements["ratio_lowest_over_highest"])
    assert f1.measurements["test"]["p_value"] == pytest.approx(f2.measurements["test"]["p_value"])
