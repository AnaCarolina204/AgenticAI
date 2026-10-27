"""Conectar y desconectar los módulos opcionales: interruptor, grafo, cobertura por criterio, sesión y API. Herméticos (sin Gemini ni red)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch

from backend.grafo.construir_grafo import build_audit_graph
from backend.grafo.estado import AuditState
from backend.interfaz.api import app as api
from backend.interfaz.api.app import create_app
from backend.interfaz.chat.sesion import ChatSession
from backend.nucleo.modulos import MODULES, default_modules, normalize
from backend.orquestador_raiz.cobertura import compute_coverage
from pruebas.capa2_verificadores.cuantitativa.test_layer2_wiring import _csv, _metadata
from pruebas.capa3_dictamen.test_layer3_wiring import _plan_del_grafo
from pruebas.simulacro_capa1 import FakeAgent
from utilidades.sesgo_plantado import disparity_dataset


# --- el interruptor -----------------------------------------------------------------------------------------------


def test_por_defecto_estan_conectados(monkeypatch):
    monkeypatch.delenv("AUDIT_OPTIONAL_MODULES", raising=False)

    assert default_modules() == {"explainability": True, "governance": True, "mitigation": True}


@pytest.mark.parametrize("valor, esperado", [
    ("none", {"explainability": False, "governance": False, "mitigation": False}), ("all", {"explainability": True, "governance": True, "mitigation": True}),
    ("governance", {"explainability": False, "governance": True, "mitigation": False}), ("explainability, governance", {"explainability": True, "governance": True, "mitigation": False}),
    ("mitigation", {"explainability": False, "governance": False, "mitigation": True}),
])
def test_la_variable_de_entorno_decide_el_valor_por_defecto(monkeypatch, valor, esperado):
    monkeypatch.setenv("AUDIT_OPTIONAL_MODULES", valor)

    assert default_modules() == esperado


def test_un_modulo_desconocido_en_el_entorno_o_en_la_corrida_se_rechaza(monkeypatch):
    monkeypatch.setenv("AUDIT_OPTIONAL_MODULES", "magia")
    with pytest.raises(ValueError, match="desconocidos"):
        default_modules()
    monkeypatch.delenv("AUDIT_OPTIONAL_MODULES")
    with pytest.raises(ValueError, match="desconocido"):
        normalize({"magia": True})


def test_la_corrida_pisa_el_valor_por_defecto(monkeypatch):
    monkeypatch.setenv("AUDIT_OPTIONAL_MODULES", "none")

    assert normalize({"governance": True}) == {"explainability": False, "governance": True, "mitigation": False}


# --- el grafo ------------------------------------------------------------------------------------------------------


def _correr(tmp_path, monkeypatch, modulos):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    state = AuditState(dataset_reference=_csv(tmp_path), dataset_metadata=_metadata(favorable_outcome=1), optional_modules=modulos)
    with patch("backend.capa1_contexto.analizador.ContextAgentLayer1", return_value=FakeAgent(_plan_del_grafo())):
        return build_audit_graph().invoke(state.model_dump())


def test_conectados_aportan_sus_hallazgos_y_el_registro_de_riesgos_ve_los_de_las_otras_ramas(tmp_path, monkeypatch):
    result = _correr(tmp_path, monkeypatch, {"explainability": True, "governance": True, "mitigation": True})

    agentes = [f["agent"] for f in result["findings"]]
    assert "EXPLAINABILITY_AGENT" in agentes and "GOVERNANCE_RISK_AGENT" in agentes and result["error_log"] == []
    gobernanza = next(f for f in result["findings"] if f["agent"] == "GOVERNANCE_RISK_AGENT")
    assert any(r["agent"] == "DISPARITY_AGENT" for r in gobernanza["measurements"]["risk_register"])
    assert all(m["enabled"] for m in result["coordination_report"]["modules"])


def test_desconectados_no_dejan_hallazgos_y_el_orquestador_lo_registra(tmp_path, monkeypatch):
    result = _correr(tmp_path, monkeypatch, {"explainability": False, "governance": False, "mitigation": False})

    assert not {"EXPLAINABILITY_AGENT", "GOVERNANCE_RISK_AGENT", "MITIGATION_AGENT"} & {f["agent"] for f in result["findings"]}
    modulos = result["coordination_report"]["modules"]
    assert not any(m["enabled"] for m in modulos) and all("desconectado" in m["note"] for m in modulos)
    assert result["governance_report"] is not None and result["error_log"] == []  # el resto del sistema no se entera


def test_desconectar_uno_solo_deja_el_otro(tmp_path, monkeypatch):
    result = _correr(tmp_path, monkeypatch, {"explainability": True, "governance": False, "mitigation": True})

    agentes = {f["agent"] for f in result["findings"]}
    assert "EXPLAINABILITY_AGENT" in agentes and "GOVERNANCE_RISK_AGENT" not in agentes
    assert result["coordination_report"]["decisions"][0]["art10_5_missing"] is None  # sin gobernanza no se sabe qué condiciones se declararon


def test_conectar_los_modulos_sube_la_cobertura_por_criterio(tmp_path, monkeypatch):
    con = _correr(tmp_path, monkeypatch, {"explainability": True, "governance": True, "mitigation": True})["coordination_report"]["coverage"]
    sin = _correr(tmp_path, monkeypatch, {"explainability": False, "governance": False, "mitigation": False})["coordination_report"]["coverage"]

    assert con["evaluated"] > sin["evaluated"] and con["total"] == sin["total"] == 17


# --- la cobertura por criterio -------------------------------------------------------------------------------------


def _hallazgo(agente, estado="SUPPORTED", criterios=None):
    return {"agent": agente, "status": estado, "measurements": {"criteria": criterios or []}}


def test_la_cobertura_cuenta_un_criterio_si_su_verificador_no_salio_inconcluyente():
    cov = compute_coverage([_hallazgo("DISPARITY_AGENT"), _hallazgo("MINIMIZATION_AGENT", "INCONCLUSIVE"), _hallazgo("REIDENTIFICATION_AGENT", "NOT_SUPPORTED")])
    por_criterio = {r["criterion"]: r for r in cov["criteria"]}

    assert por_criterio["Equidad"]["evaluated"] is True
    assert por_criterio["Minimización de datos"]["evaluated"] is False
    assert por_criterio["No reidentificación"]["evaluated"] is True


def test_los_criterios_disenados_o_no_cubiertos_nunca_cuentan_como_evaluados():
    cov = compute_coverage([_hallazgo("EXPLAINABILITY_AGENT", criterios=[
        {"key": "user_trust", "status": "no_evaluable"}, {"key": "own_explainability", "status": "no_evaluable"}])])
    por_criterio = {r["criterion"]: r for r in cov["criteria"]}

    assert por_criterio["Justicia algorítmica"]["evaluated"] is False
    assert por_criterio["Confianza para el usuario"]["evaluated"] is False and por_criterio["Explicabilidad (propia)"]["evaluated"] is False


def test_el_recuento_de_niveles_coincide_con_el_documento_de_diseno():
    niveles = [r["level"] for r in compute_coverage([])["criteria"]]

    assert niveles.count("completo") == 4 and niveles.count("parcial") == 10 and niveles.count("diseñado") == 2 and niveles.count("no_cubierto") == 1


# --- la sesión y la API --------------------------------------------------------------------------------------------


def _sesion(tmp_path):
    path = tmp_path / "d.csv"
    disparity_dataset({"A": 100, "B": 100}, {"A": 0.6, "B": 0.3}, seed=1).to_csv(path, index=False)
    return ChatSession(str(path), confirm=lambda f, v: True)


def test_la_sesion_cambia_los_modulos_y_rechaza_los_desconocidos(tmp_path):
    s = _sesion(tmp_path)

    assert s.set_module("governance", False)["modules"]["governance"] is False
    assert s.set_module("magia", True)["ok"] is False


def test_las_declaraciones_de_los_modulos_se_validan(tmp_path):
    s = _sesion(tmp_path)

    assert s.declare_direct("audit_scope", "Externa")["ok"] and s.declarations["audit_scope"] == "externa"
    assert not s.declare_direct("audit_scope", "mixta")["ok"]
    assert s.declare_direct("art10_5_conditions", ["a", "B)"])["ok"] and s.declarations["art10_5_conditions"] == ["a", "b"]
    assert not s.declare_direct("art10_5_conditions", ["z"])["ok"]
    assert s.declare_direct("policies", "uso de datos, incidentes")["ok"] and s.declarations["policies"] == ["uso de datos", "incidentes"]


def test_por_chat_las_declaraciones_de_los_modulos_exigen_cita_literal(tmp_path):
    s = _sesion(tmp_path)

    assert not s.propose("accountable_party", "Dirección de datos", "")["ok"]
    s.user_messages.append("Responde la Dirección de datos del banco")
    assert s.propose("accountable_party", "Dirección de datos", "Responde la Dirección de datos")["ok"]


def test_la_api_lista_y_cambia_los_modulos(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    datasets = tmp_path / "datasets"
    datasets.mkdir()
    disparity_dataset({"A": 100, "B": 100}, {"A": 0.6, "B": 0.3}, seed=1).to_csv(datasets / "caso.csv", index=False)
    monkeypatch.setattr(api, "DATASETS_DIR", datasets)
    monkeypatch.setattr(api, "UPLOADS_DIR", tmp_path / "subidas")
    monkeypatch.setattr(api, "ROOT", tmp_path)
    client = TestClient(create_app(llm_factory=lambda: None))
    sesion = client.post("/api/sessions", json={"name": "caso.csv"}).json()

    assert {m["module"] for m in client.get("/api/modules").json()["modules"]} == set(MODULES)
    assert sesion["modules"] == {"explainability": True, "governance": True, "mitigation": True}
    r = client.put(f"/api/sessions/{sesion['id']}/modules", json={"module": "governance", "enabled": False})
    assert r.status_code == 200 and r.json()["modules"]["governance"] is False
    assert client.get(f"/api/sessions/{sesion['id']}").json()["modules"]["governance"] is False
    assert client.put(f"/api/sessions/{sesion['id']}/modules", json={"module": "magia", "enabled": True}).status_code == 404


# --- el módulo de mitigación -----------------------------------------------------------------------------------------


def test_la_mitigacion_corre_en_el_grafo_y_no_cuenta_como_brecha_ni_como_riesgo(tmp_path, monkeypatch):
    result = _correr(tmp_path, monkeypatch, {"explainability": True, "governance": True, "mitigation": True})

    mitigacion = next(f for f in result["findings"] if f["agent"] == "MITIGATION_AGENT")
    assert mitigacion["status"] in ("SUPPORTED", "NOT_SUPPORTED", "INCONCLUSIVE") and result["error_log"] == []
    contraste = result["governance_report"]["consistencia_con_hallazgos"]
    assert "MITIGATION_AGENT" not in contraste["con_brecha"] + contraste["sin_brecha"] + contraste["no_concluyentes"]
    gobernanza = next(f for f in result["findings"] if f["agent"] == "GOVERNANCE_RISK_AGENT")
    assert "MITIGATION_AGENT" not in {r["agent"] for r in gobernanza["measurements"]["risk_register"]}
    nucleo = next(d for d in result["coordination_report"]["dimensions"] if d["dimension"] == mitigacion["dimension"])
    assert "MITIGATION_AGENT" not in {a["agent"] for a in nucleo["agents"]}


def test_desconectar_la_mitigacion_no_deja_hallazgo_y_el_resto_sigue(tmp_path, monkeypatch):
    result = _correr(tmp_path, monkeypatch, {"explainability": True, "governance": True, "mitigation": False})

    assert "MITIGATION_AGENT" not in {f["agent"] for f in result["findings"]}
    assert "DISPARITY_AGENT" in {f["agent"] for f in result["findings"]} and result["governance_report"] is not None and result["error_log"] == []
