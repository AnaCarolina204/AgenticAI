"""Módulo opcional de gobernanza: comprueba que existan las declaraciones y arma el registro de riesgos. Herméticos (sin Gemini ni red)."""
from __future__ import annotations

import json

from backend.capa2_verificadores.gobernanza.agente import governance_risk_agent_node
from backend.capa2_verificadores.gobernanza.verificador import check_governance, risk_register
from backend.esquemas.contexto import DIM_GOV
from backend.grafo.estado import AuditState

COMPLETO = {"accountable_party": "Dirección de datos", "policies": ["uso de datos", "respuesta a incidentes"], "human_oversight": "revisión mensual",
            "audit_scope": "interna", "sensitive_attribute": "sexo", "art10_5_conditions": ["a", "b", "c", "d", "e", "f"]}
CONTEXTO = {"normative_risk_category": "HIGH"}


def _f(agent, status="SUPPORTED", **extra):
    return {"agent": agent, "dimension": "Detección y mitigación de sesgos", "status": status, "summary": f"resumen de {agent}", "limits": [], **extra}


def _criterios(finding):
    return {c["key"]: c for c in finding.measurements["criteria"]}


def test_con_todo_declarado_no_se_observa_brecha():
    f = check_governance(COMPLETO, [_f("DISPARITY_AGENT")], CONTEXTO)

    assert f.status.value == "NOT_SUPPORTED" and f.dimension == DIM_GOV and f.measurements["gaps"] == []


def test_lo_que_no_se_declara_es_una_brecha_con_nombre_y_nunca_inconcluyente():
    f = check_governance({}, [], None)

    assert f.status.value == "SUPPORTED"
    assert set(f.measurements["gaps"]) == {"Rendición de cuentas", "Gestión de políticas", "Auditoría de IA"}


def test_con_atributo_protegido_exige_declarar_las_condiciones_del_art_10_5_y_nombra_las_que_faltan():
    f = check_governance({**COMPLETO, "art10_5_conditions": ["a", "c"]}, [_f("DISPARITY_AGENT")], CONTEXTO)

    c = _criterios(f)["compliance"]
    assert c["status"] == "falta" and c["art10_5_missing"] == ["b", "d", "e", "f"] and c["art10_5_applies"] is True


def test_sin_atributo_protegido_las_condiciones_del_art_10_5_no_aplican():
    sin = {k: v for k, v in COMPLETO.items() if k not in ("sensitive_attribute", "art10_5_conditions")}

    c = _criterios(check_governance(sin, [_f("DISPARITY_AGENT")], CONTEXTO))["compliance"]

    assert c["status"] == "declarado" and c["art10_5_applies"] is False


def test_sin_ficha_de_contexto_el_cumplimiento_normativo_falta():
    c = _criterios(check_governance(COMPLETO, [], None))["compliance"]

    assert c["status"] == "falta" and "no clasificó el uso" in c["detail"]


def test_el_registro_de_riesgos_toma_los_hallazgos_con_brecha_y_no_se_alimenta_de_si_mismo():
    hallazgos = [_f("DISPARITY_AGENT"), _f("MISSINGNESS_AGENT", "INCONCLUSIVE"), _f("REIDENTIFICATION_AGENT", "NOT_SUPPORTED"),
                 _f("GOVERNANCE_RISK_AGENT"), _f("EXPLAINABILITY_AGENT")]

    registro = risk_register(hallazgos)

    assert [r["agent"] for r in registro] == ["DISPARITY_AGENT"] and registro[0]["requires_human_decision"] is True


def test_sin_hallazgos_la_gestion_de_riesgos_no_es_evaluable():
    assert _criterios(check_governance(COMPLETO, [], CONTEXTO))["risk_management"]["status"] == "no_evaluable"


def test_el_alcance_de_la_auditoria_solo_acepta_interna_o_externa():
    ok = _criterios(check_governance({**COMPLETO, "audit_scope": "externa"}, [], CONTEXTO))["ai_audit"]
    mal = _criterios(check_governance({**COMPLETO, "audit_scope": "mixta"}, [], CONTEXTO))["ai_audit"]

    assert ok["status"] == "declarado" and mal["status"] == "falta"


def test_el_nodo_omite_si_el_modulo_esta_desconectado():
    state = AuditState(dataset_reference="x.csv", dataset_metadata=COMPLETO, optional_modules={"explainability": True, "governance": False})

    assert governance_risk_agent_node(state) == {}


def test_el_nodo_lee_los_hallazgos_del_estado_y_entrega_json_estricto():
    state = AuditState(dataset_reference="x.csv", dataset_metadata=COMPLETO, findings=[_f("DISPARITY_AGENT")], context_analysis=CONTEXTO,
                       optional_modules={"explainability": False, "governance": True})

    finding = governance_risk_agent_node(state)["findings"][0]

    json.dumps(finding, allow_nan=False)
    assert finding["agent"] == "GOVERNANCE_RISK_AGENT" and len(finding["measurements"]["risk_register"]) == 1
