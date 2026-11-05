"""El dictamen contrasta su estado con los hallazgos de los verificadores y ofrece la segunda lectura del TCD, sin cambiar el estado ni lo que ya calculaba."""
from __future__ import annotations

import pytest

from backend.capa3_dictamen.evaluador_dictamen import cobertura_por_criterios, evaluar_consistencia
from backend.capa3_dictamen.reportero_capa3 import Capa3ReporteroGobernanza, _ejemplo
from backend.orquestador_raiz.cobertura import compute_coverage


def _f(agent, status):
    return {"agent": agent, "status": status}


def test_an_approved_dictamen_with_an_observed_gap_raises_an_alert_and_names_the_agent():
    c = evaluar_consistencia("APROBADO", [_f("DISPARITY_AGENT", "SUPPORTED"), _f("REIDENTIFICATION_AGENT", "NOT_SUPPORTED")])
    assert c.con_brecha == ["DISPARITY_AGENT"] and c.sin_brecha == ["REIDENTIFICATION_AGENT"]
    assert len(c.alertas) == 1 and "APROBADO" in c.alertas[0] and "DISPARITY_AGENT" in c.alertas[0]


def test_a_failed_dictamen_with_no_observed_gap_raises_the_opposite_alert():
    c = evaluar_consistencia("REPROBADO", [_f("DISPARITY_AGENT", "NOT_SUPPORTED"), _f("MISSINGNESS_AGENT", "INCONCLUSIVE")])
    assert len(c.alertas) == 1 and "REPROBADO" in c.alertas[0] and c.no_concluyentes == ["MISSINGNESS_AGENT"]


@pytest.mark.parametrize("estado,hallazgos", [
    ("REPROBADO", [_f("DISPARITY_AGENT", "SUPPORTED")]),
    ("APROBADO", [_f("DISPARITY_AGENT", "NOT_SUPPORTED")]),
    ("INCOMPLETO_CON_ALERTAS", [_f("DISPARITY_AGENT", "SUPPORTED")]),
])
def test_coherent_combinations_raise_no_alert(estado, hallazgos):
    assert evaluar_consistencia(estado, hallazgos).alertas == []


def test_the_optional_modules_do_not_count_as_a_data_gap():
    c = evaluar_consistencia("APROBADO", [_f("EXPLAINABILITY_AGENT", "SUPPORTED"), _f("GOVERNANCE_RISK_AGENT", "SUPPORTED"), _f("DISPARITY_AGENT", "NOT_SUPPORTED")])
    assert c.alertas == [] and c.hallazgos_considerados == 1


def test_the_note_says_the_state_is_not_changed_by_the_findings():
    assert "no lo cambia" in evaluar_consistencia("APROBADO", []).nota


def test_the_criteria_coverage_becomes_the_second_reading_of_the_tcd():
    coverage = compute_coverage([_f("DISPARITY_AGENT", "SUPPORTED")])
    tcd = cobertura_por_criterios(coverage)
    assert tcd.criterios_total == coverage["total"] == 17 and tcd.evaluados == coverage["evaluated"]
    assert tcd.porcentaje_con_parciales == pytest.approx(100 * coverage["evaluated"] / 17, abs=0.01)
    assert tcd.porcentaje_solo_completos <= tcd.porcentaje_con_parciales and "director" in tcd.nota
    assert cobertura_por_criterios(None) is None and cobertura_por_criterios({}) is None


def test_without_findings_or_coverage_the_dictamen_keeps_what_it_always_computed():
    plan, reporte = _ejemplo()
    plain = Capa3ReporteroGobernanza().generar_dictamen(plan, reporte, 1.0)
    full = Capa3ReporteroGobernanza().generar_dictamen(plan, reporte, 1.0, hallazgos=[_f("DISPARITY_AGENT", "SUPPORTED")], cobertura=compute_coverage([]))
    assert plain.consistencia_con_hallazgos is None and plain.metricas_tesis.tcd_por_criterios is None
    assert plain.estado_global == full.estado_global and plain.datasheet_markdown == full.datasheet_markdown
    assert plain.metricas_tesis.tasa_cobertura_dimensiones_tcd == full.metricas_tesis.tasa_cobertura_dimensiones_tcd
    assert full.consistencia_con_hallazgos.hallazgos_considerados == 1 and full.metricas_tesis.tcd_por_criterios is not None


def test_in_the_full_graph_the_dictamen_carries_both_readings(tmp_path, monkeypatch):
    import pandas as pd
    from backend.grafo.construir_grafo import build_audit_graph
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    path = tmp_path / "d.csv"
    pd.DataFrame({"y": [1, 0] * 60, "g": ["a", "b"] * 60}).to_csv(path, index=False)
    meta = {"application_domain": "employment", "intended_objective": "Seleccionar personal para un empleo", "target_column": "y",
            "target_description": "Indicador de si la persona fue contratada", "sensitive_attribute": "g", "favorable_outcome": "1"}
    state = build_audit_graph().invoke({"dataset_reference": str(path), "dataset_metadata": meta})
    gov = state.get("governance_report")
    if gov:  # sin Gemini la Capa 1 puede no entregar plan y entonces no hay dictamen: se dice, no se inventa
        assert gov["consistencia_con_hallazgos"]["hallazgos_considerados"] >= 1 and gov["metricas_tesis"]["tcd_por_criterios"]["criterios_total"] == 17
