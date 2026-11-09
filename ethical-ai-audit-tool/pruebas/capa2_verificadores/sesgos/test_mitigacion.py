"""Agente de mitigación (módulo opcional): reponderación por grupo y resultado. Datos sintéticos de verdad conocida, sin LLM ni red."""
from __future__ import annotations

import pandas as pd
import pytest

from backend.capa2_verificadores.sesgos.disparidad_tasas.verificador import RATIO_THRESHOLD, check_disparity
from backend.capa2_verificadores.sesgos.mitigacion.agente import mitigation_agent_node
from backend.capa2_verificadores.sesgos.mitigacion.verificador import check_mitigation
from backend.capa2_verificadores.gobernanza.verificador import risk_register
from backend.esquemas.hallazgos import FindingStatus
from backend.grafo.estado import AuditState
from backend.nucleo.herramientas.calculo_mitigacion import reweighing_from_counts
from utilidades.sesgo_plantado import disparity_dataset


def _check(df, favorable=1):
    return check_mitigation(df, "resultado", "grupo", favorable)


# --- el cálculo --------------------------------------------------------------------------------------------------------


def test_los_pesos_siguen_la_formula_con_conteos_conocidos():
    # N = 200, favorables = 90, desfavorables = 110. Grupo A: n = 100, 60 favorables; grupo B: n = 100, 30 favorables.
    plan = reweighing_from_counts([{"group": "A", "n": 100, "favorable": 60}, {"group": "B", "n": 100, "favorable": 30}])
    a, b = plan["groups"]

    assert a["weight_favorable"] == pytest.approx(100 * 90 / (200 * 60))  # 0,75
    assert a["weight_unfavorable"] == pytest.approx(100 * 110 / (200 * 40))  # 1,375
    assert b["weight_favorable"] == pytest.approx(100 * 90 / (200 * 30))  # 1,5
    assert b["weight_unfavorable"] == pytest.approx(100 * 110 / (200 * 70))


def test_con_los_pesos_todos_los_grupos_quedan_con_la_tasa_global_y_los_pesos_suman_n():
    plan = reweighing_from_counts([{"group": "A", "n": 700, "favorable": 420}, {"group": "B", "n": 200, "favorable": 60}, {"group": "C", "n": 100, "favorable": 10}])

    assert plan["equalizable"] and plan["overall_rate"] == pytest.approx(490 / 1000)
    assert all(r["weighted_rate"] == pytest.approx(plan["overall_rate"]) for r in plan["groups"])
    total_weight = sum(r["weight_favorable"] * r["favorable"] + r["weight_unfavorable"] * (r["n"] - r["favorable"]) for r in plan["groups"])
    assert total_weight == pytest.approx(1000)


def test_pesos_desiguales_reducen_el_tamano_efectivo_y_pesos_unos_no():
    desigual = reweighing_from_counts([{"group": "A", "n": 900, "favorable": 810}, {"group": "B", "n": 100, "favorable": 10}])
    parejo = reweighing_from_counts([{"group": "A", "n": 500, "favorable": 250}, {"group": "B", "n": 500, "favorable": 250}])

    assert desigual["effective_n_share"] < 0.95
    assert parejo["effective_n_share"] == pytest.approx(1.0) and parejo["max_weight"] == pytest.approx(1.0)


def test_un_grupo_sin_un_resultado_no_se_puede_igualar_y_no_se_inventa_el_peso():
    plan = reweighing_from_counts([{"group": "A", "n": 100, "favorable": 50}, {"group": "B", "n": 100, "favorable": 0}])

    assert plan["equalizable"] is False
    b = plan["groups"][1]
    assert b["weight_favorable"] is None and b["weighted_rate"] is None


# --- el verificador ----------------------------------------------------------------------------------------------------


def test_con_brecha_propone_reponderar_y_las_cifras_coinciden_con_las_del_agente_de_disparidad():
    df = disparity_dataset({"A": 1000, "B": 1000}, {"A": 0.6, "B": 0.3}, seed=1)

    finding = _check(df)
    disparity = check_disparity(df, "resultado", "grupo", 1)

    assert finding.status == FindingStatus.SUPPORTED and finding.measurements["method"] == "reweighing"
    assert finding.measurements["disparity"]["ratio_lowest_over_highest"] == disparity.measurements["ratio_lowest_over_highest"]
    plan = finding.measurements["reweighing"]
    assert all(r["weighted_rate"] == pytest.approx(plan["overall_rate"]) for r in plan["groups"])
    assert "Es una propuesta" in finding.summary and finding.limits and finding.thresholds["ratio"] == RATIO_THRESHOLD


def test_sin_brecha_no_propone_mitigacion():
    df = disparity_dataset({"A": 1000, "B": 1000}, {"A": 0.5, "B": 0.5}, seed=2)

    finding = _check(df)

    assert finding.status == FindingStatus.NOT_SUPPORTED and "No se propone mitigación" in finding.summary and "reweighing" not in finding.measurements


def test_si_la_disparidad_no_se_puede_medir_la_mitigacion_es_inconclusa_con_el_motivo():
    df = disparity_dataset({"A": 100, "B": 100}, {"A": 0.6, "B": 0.3}, seed=3)

    finding = _check(df, favorable="valor_que_no_existe")

    assert finding.status == FindingStatus.INCONCLUSIVE and "no se pudo medir" in finding.reason


def test_con_un_grupo_demasiado_pequeno_para_comparar_no_concluye():
    df = disparity_dataset({"A": 500, "B": 10}, {"A": 0.6, "B": 0.1}, seed=4)

    assert _check(df).status == FindingStatus.INCONCLUSIVE


# --- el nodo -----------------------------------------------------------------------------------------------------------


def _state(tmp_path, modules, **metadata):
    path = tmp_path / "datos.csv"
    disparity_dataset({"A": 400, "B": 400}, {"A": 0.6, "B": 0.3}, seed=5).to_csv(path, index=False)
    base = {"target_column": "resultado", "sensitive_attribute": "grupo", "favorable_outcome": 1}
    return AuditState(dataset_reference=str(path), dataset_metadata={**base, **metadata}, optional_modules=modules)


def test_desconectado_no_hace_nada(tmp_path):
    assert mitigation_agent_node(_state(tmp_path, {"mitigation": False})) == {}


def test_conectado_entrega_un_hallazgo(tmp_path):
    finding = mitigation_agent_node(_state(tmp_path, {"mitigation": True}))["findings"][0]

    assert finding["agent"] == "MITIGATION_AGENT" and finding["status"] == "SUPPORTED"


def test_sin_las_declaraciones_necesarias_dice_cuales_faltan(tmp_path):
    finding = mitigation_agent_node(_state(tmp_path, {"mitigation": True}, favorable_outcome=""))["findings"][0]

    assert finding["status"] == "INCONCLUSIVE" and "favorable_outcome" in finding["reason"]


def test_una_propuesta_de_mitigacion_no_es_un_riesgo_del_registro_de_riesgos(tmp_path):
    hallazgos = [mitigation_agent_node(_state(tmp_path, {"mitigation": True}))["findings"][0]]

    assert risk_register(hallazgos) == []


def test_avisa_de_los_grupos_pequenos_que_quedan_con_pesos_inestables():
    df = disparity_dataset({"A": 800, "B": 800, "C": 20}, {"A": 0.6, "B": 0.3, "C": 0.5}, seed=6)

    finding = _check(df)

    assert finding.status == FindingStatus.SUPPORTED
    assert any("C" in limite and "inestables" in limite for limite in finding.limits)


def test_si_la_brecha_se_explica_por_los_factores_legitimos_la_propuesta_lo_dice_primero():
    df = disparity_dataset({"A": 1000, "B": 1000}, {"A": 0.6, "B": 0.3}, seed=8)

    con = check_mitigation(df, "resultado", "grupo", 1, None, "NOT_SUPPORTED")
    sin = check_mitigation(df, "resultado", "grupo", 1, None, "SUPPORTED")

    assert con.status == FindingStatus.SUPPORTED and con.summary.startswith("Atención: la brecha desaparece")
    assert con.measurements["explained_by_legitimate_factors"] is True and "Simpson" in con.limits[0]
    assert not sin.summary.startswith("Atención") and sin.measurements["explained_by_legitimate_factors"] is False


def test_el_nodo_lee_el_hallazgo_de_disparidad_condicionada_del_estado(tmp_path):
    estado = _state(tmp_path, {"mitigation": True})
    estado.findings = [{"agent": "CONDITIONAL_DISPARITY_AGENT", "status": "NOT_SUPPORTED"}]

    finding = mitigation_agent_node(estado)["findings"][0]

    assert finding["measurements"]["explained_by_legitimate_factors"] is True
