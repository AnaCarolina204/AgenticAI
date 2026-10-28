"""Los tres módulos opcionales de privacidad: verificadores, declaraciones, grafo y exclusión del núcleo. Herméticos (sin Gemini ni red)."""
from __future__ import annotations

from unittest.mock import patch

import pandas as pd
import pytest

from backend.capa2_verificadores.privacidad.diversidad_l.verificador import check_l_diversity
from backend.capa2_verificadores.privacidad.sensibilidad_qi.verificador import check_qi_sensitivity
from backend.capa2_verificadores.privacidad.simulacion_anonimizacion.verificador import check_anonymization
from backend.esquemas.declaraciones import valid_numeric_declaration
from backend.esquemas.hallazgos import FindingStatus
from backend.grafo.construir_grafo import build_audit_graph
from backend.grafo.estado import AuditState
from backend.interfaz.chat.sesion import ChatSession
from backend.interfaz.exportar_informe import render_report_markdown
from backend.nucleo.modulos import MODULES
from backend.nucleo.procedencia import provenance_for
from pruebas.capa2_verificadores.cuantitativa.test_layer2_wiring import _csv, _metadata
from pruebas.capa3_dictamen.test_layer3_wiring import _plan_del_grafo
from pruebas.simulacro_capa1 import FakeAgent
from utilidades.sesgo_plantado import disparity_dataset

SUPPORTED, NOT_SUPPORTED, INCONCLUSIVE = FindingStatus.SUPPORTED, FindingStatus.NOT_SUPPORTED, FindingStatus.INCONCLUSIVE
AGENTES_NUEVOS = {"QI_SENSITIVITY_AGENT", "L_DIVERSITY_AGENT", "ANONYMIZATION_SIMULATION_AGENT"}


# --- sensibilidad a los cuasi-identificadores ----------------------------------------------------

def _ab():
    return pd.DataFrame({"a": [1, 1, 1, 2, 2, 2], "b": ["x", "y", "z", "x", "y", "z"]})  # k = 1; sin b, k = 3; sin a, k = 2


def test_sensibilidad_senala_las_columnas_que_concentran_el_riesgo():
    f = check_qi_sensitivity(_ab(), ["a", "b"], 2)
    assert f.status == SUPPORTED and f.measurements["baseline_k"] == 1 and f.measurements["single_column_drivers"] == ["a", "b"]
    assert f.measurements["most_influential_column"] == "b" and f.measurements["k_without_most_influential"] == 3
    assert "se concentra en «a», «b»" in f.summary and "no puede detectar" in " ".join(f.limits)


def test_sensibilidad_con_k_que_ya_cumple_no_hay_nada_que_mostrar():
    f = check_qi_sensitivity(pd.DataFrame({"a": [1, 1, 2, 2], "b": ["x", "x", "y", "y"]}), ["a", "b"], 2)
    assert f.status == NOT_SUPPORTED and "ya cumple" in f.summary


def test_sensibilidad_si_ninguna_columna_sola_alcanza_el_umbral_no_es_de_una_sola():
    tres_bits = pd.DataFrame([(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)], columns=["a", "b", "c"])  # k = 1; quitando una, k = 2
    f = check_qi_sensitivity(tres_bits, ["a", "b", "c"], 3)
    assert f.status == NOT_SUPPORTED and f.measurements["single_column_drivers"] == [] and "no depende de una sola columna" in f.summary


@pytest.mark.parametrize("df, qis, texto", [
    (_ab(), ["a"], "al menos dos"), (_ab(), [], "al menos dos"), (_ab(), ["a", "z"], "no existen"), (pd.DataFrame({"a": [], "b": []}), ["a", "b"], "no tiene filas"),
])
def test_sensibilidad_inconcluyente_dice_por_que(df, qis, texto):
    f = check_qi_sensitivity(df, qis, 2)
    assert f.status == INCONCLUSIVE and texto in f.reason


# --- diversidad-l --------------------------------------------------------------------------------

def _div():
    return pd.DataFrame({"a": [1, 1, 1, 2, 2, 3], "s": ["d", "d", "d", "d", "e", "d"]})  # a=1 homogénea (3 reg.), a=2 con 2 valores, a=3 sola


def test_diversidad_detecta_el_ataque_de_homogeneidad():
    f = check_l_diversity(_div(), ["a"], "s", 2)
    assert f.status == SUPPORTED and f.measurements["records_in_homogeneous_classes"] == 3
    assert "50,0 %" in f.summary and "ataque de homogeneidad" in f.summary and "k-anonimato" in f.summary
    assert f.summary.count("50,0 %") == 1  # con ℓ = 2 no se dice dos veces lo mismo
    assert "baja hasta 2,00" in f.summary  # la entropía que se informa es la de los grupos que sí cumplen el conteo


def test_diversidad_sin_grupos_homogeneos_cumple_y_aun_asi_avisa_de_la_entropia():
    f = check_l_diversity(pd.DataFrame({"a": [1, 1, 1, 1], "s": ["d", "d", "d", "e"]}), ["a"], "s", 2)
    assert f.status == NOT_SUPPORTED and "al menos 2 valores distintos" in f.summary and "desiguales" in f.summary


def test_diversidad_con_un_l_mayor_declarado_lo_usa():
    assert check_l_diversity(_div(), ["a"], "s", 3).measurements["classes_below_l"] == 2
    assert "declarado por quien audita" in check_l_diversity(_div(), ["a"], "s", 3).thresholds["nota"]


@pytest.mark.parametrize("df, qis, sensible, texto", [
    (_div(), [], "s", "cuasi-identificadores"),
    (_div(), ["a"], "", "privacy_sensitive_attribute"),
    (_div(), ["a"], "zz", "no existen"),
    (_div(), ["a", "s"], "s", "columnas distintas"),
    (pd.DataFrame({"a": range(30), "s": range(30)}), ["a"], "s", "continua"),
    (pd.DataFrame({"a": [1, 2, 3], "s": ["x", "y", "z"]}), ["a"], "s", "un solo registro"),
])
def test_diversidad_inconcluyente_no_elige_columnas_por_su_cuenta(df, qis, sensible, texto):
    f = check_l_diversity(df, qis, sensible, 2)
    assert f.status == INCONCLUSIVE and texto in f.reason


# --- simulación de anonimización -----------------------------------------------------------------

def _edades():
    return pd.DataFrame({"age": list(range(20, 30)), "sex": ["M", "F"] * 5})


def test_simulacion_propone_la_via_de_menor_perdida_sin_tocar_los_datos():
    df = _edades(); copia = df.copy()
    f = check_anonymization(df, ["age", "sex"], 2, 2)
    assert f.status == SUPPORTED and f.measurements["least_loss"] == {"scenario": "generalization_only", "share_suppressed": 0.0}
    assert "generalizar «age» en 2 rangos da k = 2 sin suprimir nada" in f.summary and "no se aplicó a los datos" in f.summary
    pd.testing.assert_frame_equal(df, copia)


def test_simulacion_si_ya_cumple_no_hace_falta_anonimizar():
    f = check_anonymization(pd.DataFrame({"a": ["x", "x", "y", "y"]}), ["a"], 2, 5)
    assert f.status == NOT_SUPPORTED and "no hace falta anonimizar" in f.summary


def test_simulacion_sin_columnas_numericas_solo_hay_supresion():
    f = check_anonymization(pd.DataFrame({"a": ["x", "x", "y", "z"], "b": ["m", "m", "n", "n"]}), ["a", "b"], 2, 5)
    assert f.status == SUPPORTED and "no hay columnas numéricas que generalizar" in f.summary and f.measurements["least_loss"]["scenario"] == "suppression_only"


@pytest.mark.parametrize("qis, texto", [([], "cuasi-identificadores"), (["zz"], "no existen")])
def test_simulacion_inconcluyente(qis, texto):
    f = check_anonymization(_edades(), qis, 2, 5)
    assert f.status == INCONCLUSIVE and texto in f.reason


# --- declaraciones -------------------------------------------------------------------------------

@pytest.mark.parametrize("campo, valor, esperado", [("l_threshold", "", 2), ("l_threshold", None, 2), ("l_threshold", "3", 3), ("generalization_bins", None, 5), ("generalization_bins", 7.0, 7), ("k_threshold", None, 5)])
def test_declaraciones_numericas_validas(campo, valor, esperado):
    assert valid_numeric_declaration(campo, valor) == esperado


@pytest.mark.parametrize("campo, valor", [("l_threshold", 1), ("l_threshold", "abc"), ("generalization_bins", 1), ("generalization_bins", 2.5), ("k_threshold", 0)])
def test_declaraciones_numericas_invalidas_son_un_error_explicito(campo, valor):
    with pytest.raises(ValueError, match="debe ser un entero"):
        valid_numeric_declaration(campo, valor)


def _sesion(tmp_path):
    path = tmp_path / "d.csv"
    disparity_dataset({"A": 100, "B": 100}, {"A": 0.6, "B": 0.3}, seed=1).to_csv(path, index=False)
    s = ChatSession(str(path), confirm=lambda f, v: True)
    return s, list(s.df.columns)


def test_la_sesion_valida_las_declaraciones_nuevas(tmp_path):
    s, cols = _sesion(tmp_path)
    assert s.declare_direct("l_threshold", "3")["ok"] and s.declarations["l_threshold"] == 3
    assert not s.declare_direct("l_threshold", "1")["ok"] and not s.declare_direct("generalization_bins", "x")["ok"]
    assert not s.declare_direct("privacy_sensitive_attribute", "no_existe")["ok"]
    assert s.declare_direct("privacy_sensitive_attribute", cols[0])["ok"] and s.declarations["privacy_sensitive_attribute"] == cols[0]


def test_el_atributo_sensible_de_privacidad_y_los_cuasi_identificadores_no_se_pisan(tmp_path):
    s, cols = _sesion(tmp_path)
    s.declare_direct("quasi_identifiers", [cols[0], cols[1]])
    assert not s.declare_direct("privacy_sensitive_attribute", cols[0])["ok"]
    s2, cols2 = _sesion(tmp_path)
    s2.declare_direct("privacy_sensitive_attribute", cols2[0])
    assert not s2.declare_direct("quasi_identifiers", [cols2[0], cols2[1]])["ok"]


# --- grafo: corren, no cuentan como núcleo, se desconectan ---------------------------------------

def _correr(tmp_path, monkeypatch, modulos, **declaraciones):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    state = AuditState(dataset_reference=_csv(tmp_path), dataset_metadata=_metadata(favorable_outcome=1, **declaraciones), optional_modules=modulos)
    with patch("backend.capa1_contexto.analizador.ContextAgentLayer1", return_value=FakeAgent(_plan_del_grafo())):
        return build_audit_graph().invoke(state.model_dump())


DECLARADO = {"quasi_identifiers": ["grupo", "zona"], "privacy_sensitive_attribute": "resultado"}


def test_los_modulos_corren_en_el_grafo_y_no_cuentan_como_brecha_riesgo_ni_verificador_del_nucleo(tmp_path, monkeypatch):
    result = _correr(tmp_path, monkeypatch, {m: True for m in MODULES}, **DECLARADO)

    agentes = {f["agent"] for f in result["findings"]}
    assert AGENTES_NUEVOS <= agentes and result["error_log"] == []
    contraste = result["governance_report"]["consistencia_con_hallazgos"]
    assert not AGENTES_NUEVOS & set(contraste["con_brecha"] + contraste["sin_brecha"] + contraste["no_concluyentes"])
    gobernanza = next(f for f in result["findings"] if f["agent"] == "GOVERNANCE_RISK_AGENT")
    assert not AGENTES_NUEVOS & {r["agent"] for r in gobernanza["measurements"]["risk_register"]}
    privacidad = next(d for d in result["coordination_report"]["dimensions"] if d["dimension"] == next(f["dimension"] for f in result["findings"] if f["agent"] == "L_DIVERSITY_AGENT"))
    assert not AGENTES_NUEVOS & {a["agent"] for a in privacidad["agents"]}


def test_los_modulos_no_cambian_los_hallazgos_ni_el_dictamen_del_nucleo(tmp_path, monkeypatch):
    con = _correr(tmp_path, monkeypatch, {m: True for m in MODULES}, **DECLARADO)
    sin = _correr(tmp_path, monkeypatch, {**{m: True for m in MODULES}, "qi_sensitivity": False, "l_diversity": False, "anonymization_simulation": False}, **DECLARADO)

    nucleo = lambda r: sorted((f["agent"], f["status"]) for f in r["findings"] if f["agent"] not in AGENTES_NUEVOS)
    assert nucleo(con) == nucleo(sin)
    assert con["governance_report"]["estado_global"] == sin["governance_report"]["estado_global"]
    assert con["governance_report"]["metricas_tesis"]["tasa_cobertura_dimensiones_tcd"] == sin["governance_report"]["metricas_tesis"]["tasa_cobertura_dimensiones_tcd"]
    assert con["coordination_report"]["coverage"]["evaluated"] == sin["coordination_report"]["coverage"]["evaluated"]


def test_desconectados_no_dejan_hallazgo(tmp_path, monkeypatch):
    result = _correr(tmp_path, monkeypatch, {m: False for m in MODULES}, **DECLARADO)
    assert not AGENTES_NUEVOS & {f["agent"] for f in result["findings"]} and result["error_log"] == []


def test_sin_declaraciones_los_modulos_responden_no_concluyente_y_no_rompen_el_grafo(tmp_path, monkeypatch):
    result = _correr(tmp_path, monkeypatch, {m: True for m in MODULES})
    nuevos = {f["agent"]: f["status"] for f in result["findings"] if f["agent"] in AGENTES_NUEVOS}
    assert nuevos == {a: "INCONCLUSIVE" for a in AGENTES_NUEVOS} and result["error_log"] == []


def test_un_valor_declarado_invalido_se_reporta_y_no_se_ignora_en_silencio(tmp_path, monkeypatch):
    result = _correr(tmp_path, monkeypatch, {m: True for m in MODULES}, **DECLARADO, l_threshold=1, generalization_bins="x")
    por_agente = {f["agent"]: f for f in result["findings"]}
    assert por_agente["L_DIVERSITY_AGENT"]["status"] == "INCONCLUSIVE" and "l_threshold" in por_agente["L_DIVERSITY_AGENT"]["reason"]
    assert por_agente["ANONYMIZATION_SIMULATION_AGENT"]["status"] == "INCONCLUSIVE" and "generalization_bins" in por_agente["ANONYMIZATION_SIMULATION_AGENT"]["reason"]


def test_cada_modulo_nuevo_tiene_su_procedencia_con_las_fuentes_leidas():
    for agente in AGENTES_NUEVOS:
        items = provenance_for(agente)
        assert items and all(i["source"] and i["status"] in {"leida", "convencion", "criterio_autor", "no_leida"} for i in items)
    assert any("Machanavajjhala" in i["source"] for i in provenance_for("L_DIVERSITY_AGENT"))
    assert any("Sweeney" in i["source"] for i in provenance_for("ANONYMIZATION_SIMULATION_AGENT"))
    assert any("WP216" in i["source"] for i in provenance_for("QI_SENSITIVITY_AGENT"))


# --- informe en Markdown -------------------------------------------------------------------------

def test_el_informe_en_markdown_separa_los_modulos_de_privacidad_y_trae_sus_tablas():
    hallazgos = [
        check_qi_sensitivity(_ab(), ["a", "b"], 2), check_l_diversity(_div(), ["a"], "s", 2), check_anonymization(_edades(), ["age", "sex"], 2, 2),
    ]
    findings = [{**h.model_dump(mode="json"), "provenance": provenance_for(h.agent)} for h in hallazgos]
    md = render_report_markdown({"declarations": {}, "findings": findings})

    assert "## Módulos opcionales de privacidad" in md and "## Privacidad\n" not in md  # los tres van aparte, no mezclados con la privacidad del núcleo
    assert "| Cuasi-identificador quitado | k que queda |" in md and "| Escenario | k | Registros suprimidos |" in md
    assert "| Generalizar en rangos | 2 |" in md and "age: 10 valores → 2 rangos" in md and "registros en grupos homogéneos: 50,0 %" in md
    assert "Machanavajjhala" in md and "Sweeney" in md and "WP216" in md  # la procedencia viaja con cada hallazgo
