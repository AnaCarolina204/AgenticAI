"""Orquestador raíz: la regla del atributo protegido (art. 10(5) del Reglamento de IA) y el registro de dimensiones. Herméticos (sin Gemini ni red)."""
from __future__ import annotations

import json
from unittest.mock import patch

from backend.esquemas.contexto import DIM_BIAS, DIM_PRIVACY
from backend.grafo.construir_grafo import build_audit_graph
from backend.grafo.estado import AuditState
from backend.orquestador_raiz.orquestador import coordinate, root_orchestrator_node
from pruebas.capa2_verificadores.cuantitativa.test_layer2_wiring import _csv, _metadata
from pruebas.capa3_dictamen.test_layer3_wiring import _plan_del_grafo
from pruebas.simulacro_capa1 import FakeAgent


def _finding(agent, dimension, status="SUPPORTED", **measurements):
    return {"agent": agent, "dimension": dimension, "status": status, "summary": "s", "measurements": measurements}


def _estado(findings, **metadata):
    return AuditState(dataset_reference="x.csv", dataset_metadata=metadata, findings=findings)


def test_conserva_el_atributo_protegido_si_los_sesgos_lo_usaron():
    state = _estado([_finding("DISPARITY_AGENT", DIM_BIAS), _finding("MINIMIZATION_AGENT", DIM_PRIVACY, needed_by_audit={"sexo": "el atributo protegido"})], sensitive_attribute="sexo")

    decision = coordinate(state)["decisions"][0]

    assert decision["outcome"] == "conservar" and decision["attribute"] == "sexo" and decision["minimization_counted_it_as_needed"] is True
    assert len(decision["conditions_for_the_auditor"]) == 6 and "art. 10" in decision["source"]


def test_si_ninguna_comprobacion_de_sesgos_pudo_comparar_no_se_demuestra_la_necesidad():
    state = _estado([_finding("DISPARITY_AGENT", DIM_BIAS, "INCONCLUSIVE"), _finding("MINIMIZATION_AGENT", DIM_PRIVACY)], sensitive_attribute="sexo")

    assert coordinate(state)["decisions"][0]["outcome"] == "necesidad_no_demostrada"


def test_sin_atributo_protegido_declarado_no_hay_decision_ni_tension():
    report = coordinate(_estado([_finding("DISPARITY_AGENT", DIM_BIAS)]))

    assert report["decisions"] == [] and report["tensions"] == []


def test_registra_la_tension_cuando_el_atributo_protegido_es_cuasi_identificador():
    state = _estado([_finding("DISPARITY_AGENT", DIM_BIAS)], sensitive_attribute="race", quasi_identifiers=["age", "race"])

    tension = coordinate(state)["tensions"][0]

    assert tension["attribute"] == "race" and "No se resuelve de forma automática" in tension["summary"]


def test_sin_cuasi_identificador_declarado_no_hay_tension():
    state = _estado([_finding("DISPARITY_AGENT", DIM_BIAS)], sensitive_attribute="race", quasi_identifiers=["age"])

    assert coordinate(state)["tensions"] == []


def test_cuasi_identificadores_como_texto_separado_por_comas_tambien_cuentan():
    state = _estado([_finding("DISPARITY_AGENT", DIM_BIAS)], sensitive_attribute="race", quasi_identifiers="age, race")

    assert len(coordinate(state)["tensions"]) == 1


def test_registra_que_dimension_no_corrio():
    report = coordinate(_estado([_finding("DISPARITY_AGENT", DIM_BIAS)]))
    por_dimension = {d["dimension"]: d for d in report["dimensions"]}

    assert por_dimension[DIM_BIAS]["executed"] is True and por_dimension[DIM_PRIVACY]["executed"] is False and por_dimension[DIM_PRIVACY]["note"]


def test_el_nodo_devuelve_un_reporte_json_estricto_y_declara_sus_limites():
    update = root_orchestrator_node(_estado([_finding("DISPARITY_AGENT", DIM_BIAS)], sensitive_attribute="sexo"))

    report = update["coordination_report"]
    json.dumps(report, allow_nan=False)
    assert any("por analogía" in limit for limit in report["limits"])


def test_en_el_grafo_completo_corre_antes_de_la_capa_3_y_no_rompe_el_dictamen(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    state = AuditState(dataset_reference=_csv(tmp_path), dataset_metadata=_metadata(favorable_outcome=1))

    with patch("backend.capa1_contexto.analizador.ContextAgentLayer1", return_value=FakeAgent(_plan_del_grafo())):
        result = build_audit_graph().invoke(state.model_dump())

    coord = result["coordination_report"]
    assert coord is not None and result["error_log"] == [] and result["governance_report"] is not None
    assert {d["dimension"] for d in coord["dimensions"]} == {DIM_BIAS, DIM_PRIVACY}
    assert all(d["executed"] for d in coord["dimensions"])
