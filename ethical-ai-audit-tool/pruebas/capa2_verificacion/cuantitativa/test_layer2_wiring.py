"""Cableado de la Capa 2 cuantitativa: nodo, grafo completo y parámetros declarados. Herméticos (sin Gemini ni red)."""
from __future__ import annotations

import json
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from auditoria_etica.capa1_contexto.agente import context_agent_node
from auditoria_etica.capa2_verificacion.cuantitativa.agente import quantitative_evaluator_node
from auditoria_etica.grafo.construir_grafo import build_audit_graph
from auditoria_etica.nucleo.ontologia.estado import AuditState
from pruebas.simulacro_capa1 import FakeAgent, make_plan


def _csv(tmp_path, n=100):
    rng = np.random.default_rng(1)
    g = np.where(np.arange(n) < 60, "M", "F")
    df = pd.DataFrame({"resultado": np.where(g == "M", rng.random(n) < 0.6, rng.random(n) < 0.2).astype(int), "grupo": g, "zona": np.where(rng.random(n) < 0.5, "a", "b")})
    path = tmp_path / "d.csv"
    df.to_csv(path, index=False)
    return str(path)


def _plan_dict(**kw):
    return make_plan(y="resultado", subtipos=("PROXY_SIMPLIFICADO",), evidencia=("aprobación",), proxies=("zona",), **kw).model_dump(mode="json")


def _plan_con_pruebas():
    plan = _plan_dict()
    plan["atributos_y_proxies_identificados"]["atributos_directos"] = ["grupo"]
    plan["atributos_y_proxies_identificados"]["proxies_sospechosas"][0]["atributo_sensible_relacionado"] = "grupo"
    plan["instrucciones_para_capa_2"].update(
        ejecutar_capa_2=True,
        pruebas_estadisticas_solicitadas=[
            {"nombre_prueba": "Disparate impact", "variables_involucradas": ["resultado", "grupo"], "justificacion": "x"},
            {"nombre_prueba": "Información mutua", "variables_involucradas": ["zona", "grupo"], "justificacion": "x"},
        ],
    )
    return plan


# --- nodo ---------------------------------------------------------------------------------------------------------


def test_el_nodo_ejecuta_el_plan_de_la_capa_1_y_deja_un_reporte_serializable_a_json(tmp_path):
    state = AuditState(dataset_reference=_csv(tmp_path), context_analysis={"layer1_plan": _plan_con_pruebas()})

    update = quantitative_evaluator_node(state)

    reporte = update["layer2_report"]
    assert reporte["resumen_ejecucion"]["total_pruebas"] == 3  # DIR + MI + V de Cramér
    json.dumps(reporte, allow_nan=False)  # sin NaN: el estado viaja por la API como JSON estricto


def test_el_nodo_se_omite_sin_plan_de_la_capa_1(tmp_path):
    for contexto in (None, {}, {"scope_status": "OUT_OF_SCOPE"}):
        assert quantitative_evaluator_node(AuditState(dataset_reference=_csv(tmp_path), context_analysis=contexto)) == {}


def test_un_csv_ilegible_se_registra_en_el_error_log_sin_tumbar_el_grafo(tmp_path):
    state = AuditState(dataset_reference=str(tmp_path / "no_existe.csv"), context_analysis={"layer1_plan": _plan_con_pruebas()})

    update = quantitative_evaluator_node(state)

    assert "layer2_report" not in update and "QUANTITATIVE_EVALUATOR" in update["error_log"][0]


# --- parámetros declarados -> ficha -> plan -> Capa 2 ------------------------------------------------------------------


def _metadata(**extra):
    return {
        "application_domain": "credit", "intended_objective": "Estimar la capacidad real de pago.", "target_column": "resultado",
        "target_description": "Decisión histórica de aprobación del préstamo.", "sensitive_attribute": "grupo", **extra,
    }


def test_los_parametros_declarados_llegan_a_la_capa_1_como_declaracion(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    agent = FakeAgent(make_plan(y="resultado"))
    metadata = _metadata(favorable_threshold="0.5", reference_groups={"grupo": "M"})

    with patch("auditoria_etica.capa1_contexto.analizador.ContextAgentLayer1", return_value=agent):
        context_agent_node(AuditState(dataset_reference=_csv(tmp_path), dataset_metadata=metadata))

    request = agent.requests[0]
    assert request.umbral_favorable == 0.5 and request.grupos_referencia == {"grupo": "M"} and request.resultado_favorable is None


def test_un_umbral_favorable_no_numerico_es_un_error_de_declaracion(tmp_path):
    update = context_agent_node(AuditState(dataset_reference=_csv(tmp_path), dataset_metadata=_metadata(favorable_threshold="alto")))

    assert "context_analysis" not in update and "favorable_threshold" in update["error_log"][0]


# --- grafo completo ----------------------------------------------------------------------------------------------------


def test_en_el_grafo_la_capa_2_cuantitativa_ejecuta_el_plan_de_la_capa_1_junto_a_los_verificadores_existentes(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    plan = make_plan(
        y="resultado", subtipos=("PROXY_SIMPLIFICADO",), evidencia=("aprobación del préstamo",), proxies=("zona",),
        pruebas=(("Razón de impacto dispar", ("resultado", "grupo")),),
        parametros={"origen": "DECLARADO", "resultado_favorable": None, "umbral_favorable": 0.5, "grupos_referencia": [], "justificacion": "Declarado por quien audita."},
    )
    plan = plan.model_copy(update={"atributos_y_proxies_identificados": plan.atributos_y_proxies_identificados.model_copy(update={"atributos_directos": ["grupo"]})})
    plan.atributos_y_proxies_identificados.proxies_sospechosas[0].atributo_sensible_relacionado = "grupo"
    state = AuditState(dataset_reference=_csv(tmp_path), dataset_metadata=_metadata(favorable_outcome=1))

    with patch("auditoria_etica.capa1_contexto.analizador.ContextAgentLayer1", return_value=FakeAgent(plan)):
        result = build_audit_graph().invoke(state.model_dump())

    reporte = result["layer2_report"]
    assert reporte["evaluaciones_sesgo"][0]["prueba"] == "Disparate Impact Ratio (DIR)" and reporte["evaluaciones_sesgo"][0]["concluyente"]
    assert reporte["resumen_ejecucion"]["parametros_no_confirmados"] == []  # el umbral venía DECLARADO
    assert any(f["agent"] == "DISPARITY_AGENT" for f in result["findings"])  # los verificadores existentes siguen corriendo
    assert result["context_analysis"]["layer1_plan"] is not None and result["error_log"] == []


def test_en_el_grafo_sin_plan_de_la_capa_1_no_hay_reporte_cuantitativo_pero_el_resto_corre(tmp_path):
    result = build_audit_graph().invoke(AuditState(dataset_reference=_csv(tmp_path), dataset_metadata=_metadata(favorable_outcome=1)).model_dump())

    assert result.get("layer2_report") is None and result["context_analysis"]["analysis_source"] == "deterministic_baseline"
    assert any(f["agent"] == "DISPARITY_AGENT" for f in result["findings"])


def test_un_reporte_con_pruebas_no_concluyentes_viaja_como_json_estricto(tmp_path):
    plan = _plan_con_pruebas()
    plan["instrucciones_para_capa_2"]["pruebas_estadisticas_solicitadas"] = [
        {"nombre_prueba": "Disparate impact", "variables_involucradas": ["fantasma", "grupo"], "justificacion": "x"}
    ]
    plan["evaluacion_sesgo_medicion"]["variable_Y"] = "no_existe"  # columna ausente -> no concluyente

    update = quantitative_evaluator_node(AuditState(dataset_reference=_csv(tmp_path), context_analysis={"layer1_plan": plan}))

    reporte = update["layer2_report"]
    assert reporte["evaluaciones_sesgo"][0]["concluyente"] is False
    json.dumps(reporte, allow_nan=False)
