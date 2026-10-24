"""Cableado de la Capa 3: nodo y grafo completo. Herméticos (sin Gemini ni red)."""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pandas as pd
import pytest

from ethical_audit.agents import governance_reporter_agent as agente
from ethical_audit.agents.governance_reporter_agent import governance_reporter_node
from ethical_audit.graph.build_graph import build_audit_graph
from ethical_audit.layer3_visualization_reporter import _ejemplo
from ethical_audit.ontology.state import AuditState
from tests.fakes_layer1 import FakeAgent, make_plan
from tests.test_layer2_wiring import _csv, _metadata


def _estado(**kw):
    plan, reporte = _ejemplo()
    return AuditState(dataset_reference="x.csv", context_analysis={"layer1_plan": plan}, layer2_report=reporte, **kw)


# --- nodo ---------------------------------------------------------------------------------------------------------


def test_el_nodo_genera_el_dictamen_y_es_json_estricto():
    update = governance_reporter_node(_estado())

    dictamen = update["governance_report"]
    assert dictamen["estado_global"] == "REPROBADO" and dictamen["metricas_tesis"]["indice_coincidencia_auditoria_ica"] == pytest.approx(83.33)
    assert dictamen["datasheet_markdown"].startswith("# Datasheet for Dataset")
    json.dumps(dictamen, allow_nan=False)


def test_la_latencia_es_el_tiempo_desde_que_se_creo_el_estado():
    hace_5_s = datetime.now(timezone.utc) - timedelta(seconds=5)

    latencia = governance_reporter_node(_estado(created_at=hace_5_s))["governance_report"]["metricas_tesis"]["latencia_total_segundos"]

    assert 5.0 <= latencia < 8.0


def test_un_created_at_sin_zona_horaria_se_asume_utc():
    ingenuo = (datetime.now(timezone.utc) - timedelta(seconds=3)).replace(tzinfo=None)
    assert 3.0 <= agente._latencia_segundos(ingenuo) < 6.0


def test_un_reloj_adelantado_nunca_da_latencia_negativa():
    assert agente._latencia_segundos(datetime.now(timezone.utc) + timedelta(hours=1)) == 0.0


@pytest.mark.parametrize("contexto, reporte", [(None, "r"), ({}, "r"), ({"scope_status": "OUT_OF_SCOPE"}, "r"), ("p", None)])
def test_el_nodo_se_omite_si_falta_el_plan_o_el_reporte(contexto, reporte):
    plan, rep = _ejemplo()
    ctx = {"layer1_plan": plan} if contexto == "p" else contexto
    state = AuditState(dataset_reference="x.csv", context_analysis=ctx, layer2_report=rep if reporte == "r" else None)

    assert governance_reporter_node(state) == {}


def test_un_reporte_corrupto_se_registra_en_el_error_log_sin_tumbar_el_grafo():
    plan, _ = _ejemplo()
    state = AuditState(dataset_reference="x.csv", context_analysis={"layer1_plan": plan}, layer2_report={"resumen_ejecucion": {}})

    update = governance_reporter_node(state)

    assert "governance_report" not in update and "GOVERNANCE_REPORTER" in update["error_log"][0]


# --- grafo completo ----------------------------------------------------------------------------------------------------


def _plan_del_grafo():
    plan = make_plan(
        y="resultado", subtipos=("PROXY_SIMPLIFICADO",), evidencia=("aprobación del préstamo",), proxies=("zona",),
        pruebas=(("Razón de impacto dispar", ("resultado", "grupo")),),
        parametros={"origen": "DECLARADO", "resultado_favorable": None, "umbral_favorable": 0.5, "grupos_referencia": [], "justificacion": "Declarado."},
    )
    plan = plan.model_copy(update={"atributos_y_proxies_identificados": plan.atributos_y_proxies_identificados.model_copy(update={"atributos_directos": ["grupo"]})})
    plan.atributos_y_proxies_identificados.proxies_sospechosas[0].atributo_sensible_relacionado = "grupo"
    return plan


def test_el_grafo_produce_el_dictamen_con_el_plan_la_capa_2_y_la_latencia(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    state = AuditState(dataset_reference=_csv(tmp_path), dataset_metadata=_metadata(favorable_outcome=1))

    with patch("ethical_audit.context.analyzer.ContextAgentLayer1", return_value=FakeAgent(_plan_del_grafo())):
        result = build_audit_graph().invoke(state.model_dump())

    dictamen = result["governance_report"]
    assert dictamen["estado_global"] in {"APROBADO", "REPROBADO", "INCOMPLETO_CON_ALERTAS"} and result["error_log"] == []
    assert dictamen["metricas_tesis"]["latencia_total_segundos"] > 0
    assert dictamen["metricas_tesis"]["tasa_cobertura_dimensiones_tcd"] == 50.0  # el alcance del proyecto: equidad y privacidad
    assert "resultado" in dictamen["datasheet_markdown"] and result["layer2_report"] is not None
    json.dumps(dictamen, allow_nan=False)


def test_el_reporte_espera_a_las_tres_ramas_y_corre_una_sola_vez(tmp_path, monkeypatch):
    """Sin la confluencia, el reporte arrancaría antes de que terminen los verificadores y mediría una latencia incompleta."""
    from ethical_audit.graph import build_graph as grafo

    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    eventos: list[tuple[str, float]] = []

    def lenta(real, nombre):
        def envoltura(state):
            time.sleep(0.4)
            resultado = real(state)
            eventos.append((nombre, time.monotonic()))
            return resultado

        return envoltura

    def registra_inicio(real):
        def envoltura(state):
            eventos.append(("reporte_inicio", time.monotonic()))
            return real(state)

        return envoltura

    state = AuditState(dataset_reference=_csv(tmp_path), dataset_metadata=_metadata(favorable_outcome=1))
    with patch("ethical_audit.context.analyzer.ContextAgentLayer1", return_value=FakeAgent(_plan_del_grafo())), \
         patch.object(grafo, "reidentification_agent_node", lenta(grafo.reidentification_agent_node, "privacidad")), \
         patch.object(grafo, "quantitative_evaluator_node", lenta(grafo.quantitative_evaluator_node, "cuantitativo")), \
         patch.object(grafo, "bias_consolidator_node", lenta(grafo.bias_consolidator_node, "consolidador")), \
         patch.object(grafo, "governance_reporter_node", registra_inicio(grafo.governance_reporter_node)):
        result = build_audit_graph().invoke(state.model_dump())

    inicio = [t for n, t in eventos if n == "reporte_inicio"]
    ramas = {n: t for n, t in eventos if n != "reporte_inicio"}
    assert len(inicio) == 1  # una sola vez, no una por rama
    assert set(ramas) == {"privacidad", "cuantitativo", "consolidador"}
    assert inicio[0] >= max(ramas.values())  # empieza cuando TODAS terminaron
    assert result["governance_report"]["metricas_tesis"]["latencia_total_segundos"] >= 0.4


def test_el_grafo_sin_plan_de_la_capa_1_no_se_cuelga_y_no_hay_dictamen(tmp_path):
    result = build_audit_graph().invoke(AuditState(dataset_reference=_csv(tmp_path), dataset_metadata=_metadata(favorable_outcome=1)).model_dump())

    assert result.get("governance_report") is None and result.get("layer2_report") is None
    assert any(f["agent"] == "DISPARITY_AGENT" for f in result["findings"])  # el resto del grafo sí corrió


def test_si_una_rama_falla_el_dictamen_sigue_generandose(tmp_path, monkeypatch):
    from ethical_audit.graph import build_graph as grafo

    monkeypatch.setenv("GOOGLE_API_KEY", "fake")

    def rota(state):
        raise RuntimeError("boom")

    # El nodo real lleva audit_node_guard; simulamos una rama que falla con el mismo aislamiento.
    from ethical_audit.agents.common import audit_node_guard
    from ethical_audit.ontology.enums import AgentRole

    state = AuditState(dataset_reference=_csv(tmp_path), dataset_metadata=_metadata(favorable_outcome=1))
    with patch("ethical_audit.context.analyzer.ContextAgentLayer1", return_value=FakeAgent(_plan_del_grafo())), \
         patch.object(grafo, "reidentification_agent_node", audit_node_guard(AgentRole.REIDENTIFICATION_AGENT)(rota)):
        result = build_audit_graph().invoke(state.model_dump())

    assert any("REIDENTIFICATION_AGENT" in e for e in result["error_log"]) and result["governance_report"] is not None


def test_la_latencia_se_mide_aunque_quien_invoca_no_pase_created_at(tmp_path, monkeypatch):
    """Caso real (CLI, API, chat): el estado se pasa como dict simple. Antes `created_at` se recreaba en cada nodo y la latencia salía ≈ 0."""
    from ethical_audit.graph import build_graph as grafo

    monkeypatch.setenv("GOOGLE_API_KEY", "fake")

    def lenta(real):
        def envoltura(state):
            time.sleep(0.5)
            return real(state)

        return envoltura

    entrada = {"dataset_reference": _csv(tmp_path), "dataset_metadata": _metadata(favorable_outcome=1)}  # sin created_at
    with patch("ethical_audit.context.analyzer.ContextAgentLayer1", return_value=FakeAgent(_plan_del_grafo())), \
         patch.object(grafo, "quantitative_evaluator_node", lenta(grafo.quantitative_evaluator_node)):
        result = build_audit_graph().invoke(entrada)

    assert result["governance_report"]["metricas_tesis"]["latencia_total_segundos"] >= 0.5
