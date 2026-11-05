"""Informe completo en Markdown: sale de lo que ya tiene el informe de la interfaz, sin añadir ni inventar."""
from __future__ import annotations

import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.interfaz.api.app import create_app
from pruebas.interfaz.test_api import client  # noqa: F401 (fixture con un dataset de prueba)
from backend.interfaz.chat.sesion import ChatSession
from backend.interfaz.exportar_informe import render_report_markdown


def _audited_session(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    path = tmp_path / "d.csv"
    pd.DataFrame({"y": [1, 0, 1, 1] * 40, "g": ["a", "b"] * 80}).to_csv(path, index=False)
    s = ChatSession(str(path), confirm=lambda f, v: True, require_ficha=False)
    s.declarations.update({"application_domain": "employment", "intended_objective": "Seleccionar personal", "target_column": "y",
                           "target_description": "contratado", "sensitive_attribute": "g", "favorable_outcome": "1"})
    assert s.run_audit()["ok"]
    return s


def test_the_markdown_carries_the_findings_with_their_limits_and_provenance(tmp_path, monkeypatch):
    md = render_report_markdown(_audited_session(tmp_path, monkeypatch).report(), "d.csv")
    for expected in ("# Informe de auditoría ética de datos · d.csv", "## Lo declarado por quien audita", "## Plan previo de la auditoría",
                     "### DISPARITY_AGENT", "Qué este cálculo no puede decir", "Procedencia de cada elemento", "## Tiempos de ejecución", "indicios"):
        assert expected in md, expected


def test_it_does_not_hide_what_could_not_be_evaluated(tmp_path, monkeypatch):
    s = _audited_session(tmp_path, monkeypatch)
    md = render_report_markdown(s.report(), "d.csv")
    assert "INCONCLUSIVE" in md or "no concluyente" in md
    assert "No hay dictamen" in md  # sin modelo no hay plan de la Capa 1 y por tanto no hay dictamen: se dice


def test_it_is_deterministic(tmp_path, monkeypatch):
    s = _audited_session(tmp_path, monkeypatch)
    report = s.report()
    assert render_report_markdown(report, "d.csv") == render_report_markdown(json.loads(json.dumps(report, default=str)), "d.csv")


def test_a_governance_report_with_both_tcd_readings_and_alerts_is_rendered():
    report = {"declarations": {}, "context": {"available": False}, "bias_report": {"rows": []}, "findings": [], "errors": [],
              "governance": {"available": True, "state": "APROBADO", "summary": "Resumen.", "metrics": {
                  "indice_coincidencia_auditoria_ica": 100.0, "nota_ica": "Provisional.", "tasa_cobertura_dimensiones_tcd": 50.0,
                  "dimensiones_evaluadas": ["Equidad", "Privacidad"], "latencia_total_segundos": 3.0,
                  "tcd_por_criterios": {"evaluados": 14, "criterios_total": 17, "porcentaje_con_parciales": 82.35, "porcentaje_solo_completos": 23.53, "nota": "Segunda lectura."}},
                  "consistency": {"alertas": ["El dictamen es APROBADO pero ..."], "con_brecha": ["DISPARITY_AGENT"], "sin_brecha": [], "no_concluyentes": []}}}
    md = render_report_markdown(report)
    assert "TCD por criterios de Hoyos: 14 de 17" in md and "El dictamen es APROBADO pero" in md and "Aprobado" in md


def test_the_api_serves_it_only_after_an_audit(client):
    sid = client.post("/api/sessions", json={"name": "caso.csv"}).json()["id"]
    assert client.get(f"/api/sessions/{sid}/report.md").status_code == 409  # todavía no se ejecutó la auditoría
    plan = client.get(f"/api/sessions/{sid}/audit-plan").json()
    assert plan["can_run"] is False and "context_agent" in {s["agent"] for s in plan["steps"]}


def test_el_markdown_trae_la_propuesta_de_mitigacion_con_sus_pesos_y_su_procedencia(tmp_path, monkeypatch):
    from utilidades.sesgo_plantado import disparity_dataset

    monkeypatch.setenv("GOOGLE_API_KEY", "")
    path = tmp_path / "d.csv"
    disparity_dataset({"A": 400, "B": 400}, {"A": 0.6, "B": 0.3}, seed=7).to_csv(path, index=False)
    s = ChatSession(str(path), confirm=lambda f, v: True, require_ficha=False)
    s.declarations.update({"application_domain": "employment", "intended_objective": "Seleccionar personal", "target_column": "resultado",
                           "target_description": "contratado", "sensitive_attribute": "grupo", "favorable_outcome": "1"})
    assert s.run_audit()["ok"]
    report = s.report()

    assert any(f["agent"] == "MITIGATION_AGENT" and f["provenance"] for f in report["findings"])
    md = render_report_markdown(report, "d.csv")
    for expected in ("### MITIGATION_AGENT", "Peso si fue favorable", "Es una propuesta: no se aplicó a los datos", "Bellamy et al."):
        assert expected in md, expected
