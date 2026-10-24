"""Arnés de evaluación y parámetros de ablación del agente de contexto (herméticos: sin LLM ni red)."""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from auditoria_etica.capa1_contexto.analizador import analyze_problem_context
from auditoria_etica.nucleo.esquema import BiasHypothesis, BiasType, NormCitation, ProblemContextAnalysis, ProblemContextInput
from auditoria_etica.arnes_evaluacion.casos import load_case
from auditoria_etica.arnes_evaluacion.metricas import binary_report, cohen_kappa, majority
from auditoria_etica.arnes_evaluacion.ejecutor import compute_metrics, evaluate_case
from auditoria_etica.nucleo.ontologia.enumeraciones import RiskLevel
from pruebas.simulacro_capa1 import FakeAgent, make_plan


# --- Métricas -----------------------------------------------------------------------------------------------

def test_majority_reports_the_share_of_runs_that_agree_and_refuses_to_break_ties():
    assert majority([True, True, False]) == (True, pytest.approx(2 / 3))
    assert majority([True, False]) == (None, 0.5)
    assert majority([]) == (None, 0.0)


def test_binary_report_counts_no_response_separately_instead_of_as_a_hit():
    report = binary_report([(True, True), (True, False), (False, False), (False, True), (True, None)])

    assert (report["tp"], report["fn"], report["tn"], report["fp"], report["sin_respuesta"]) == (1, 1, 1, 1, 1)
    assert report["accuracy"] == 0.4 and report["precision"] == 0.5 and report["recall"] == 0.5


def test_cohen_kappa_is_corrected_for_chance():
    assert cohen_kappa([True, True, False, False], [True, True, False, False]) == 1.0
    assert cohen_kappa([True, False, True, False], [True, True, False, False]) == 0.0
    assert cohen_kappa([], []) is None


# --- Validación de los casos --------------------------------------------------------------------------------

def _case_json(tmp_path, **overrides):
    raw = {
        "id": "c1", "origen": "independiente", "columnas": ["decision", "genero"],
        "contexto": {"application_domain": "Crédito", "intended_objective": "Capacidad de pago",
                     "target_column": "decision", "target_description": "Decisión histórica", "sensitive_attribute": "genero"},
        "etiqueta_humana": {"alcance": "IN_SCOPE", "sesgo_de_encuadre": True, "riesgo": "HIGH"},
    }
    raw.update(overrides)
    path = tmp_path / "c1.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


def test_a_valid_case_loads(tmp_path):
    case, errors = load_case(_case_json(tmp_path))

    assert errors == [] and case.case_id == "c1" and case.label.framing is True


def test_invalid_cases_list_every_problem_instead_of_failing_silently(tmp_path):
    path = _case_json(
        tmp_path,
        contexto={"application_domain": "Crédito", "target_column": "no_existe", "campo_inventado": 1},
        etiqueta_humana={"alcance": "QUIZAS", "sesgo_de_encuadre": "si"},
    )

    case, errors = load_case(path)
    text = " | ".join(errors)

    assert case is None
    assert "faltan intended_objective, target_description" in text
    assert "campos desconocidos ['campo_inventado']" in text
    assert "columnas declaradas que no existen: ['no_existe']" in text
    assert "alcance debe ser uno de" in text and "sesgos.FRAMING debe ser true, false o null" in text


def test_an_out_of_scope_label_cannot_carry_a_framing_or_risk_label(tmp_path):
    _, errors = load_case(_case_json(tmp_path, etiqueta_humana={"alcance": "OUT_OF_SCOPE", "sesgo_de_encuadre": True, "riesgo": None}))

    assert any("OUT_OF_SCOPE no lleva etiquetas de sesgo" in e for e in errors)


# --- Parámetros de ablación del agente -------------------------------------------------------------------------

def _inputs() -> ProblemContextInput:
    return ProblemContextInput(
        application_domain="Crédito", intended_objective="Capacidad de pago", target_column="loan_approved",
        target_description="Decisión histórica de aprobación del préstamo.", sensitive_attribute="gender",
    )


def test_use_llm_false_never_calls_the_llm_even_when_a_key_exists(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    with patch("auditoria_etica.capa1_contexto.analizador.ContextAgentLayer1", side_effect=AssertionError("no debe construirse")):
        analysis, source = analyze_problem_context(_inputs(), use_llm=False)

    assert source == "deterministic_baseline" and analysis["decision_trace"]["llm"] is None


def test_use_norms_false_builds_the_agent_without_rag_and_accepts_an_uncited_answer(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    agent = FakeAgent(make_plan(), citas=[])

    with patch("auditoria_etica.capa1_contexto.analizador.ContextAgentLayer1", return_value=agent) as build:
        analysis, source = analyze_problem_context(_inputs(), use_llm=True, use_norms=False, require_citations=False)

    build.assert_called_once_with(usar_rag=False)
    assert source == "llm+normativas" and analysis["grounding"]["llm_status"] == "accepted"
    assert analysis["grounding"]["retrieval_backend"] == "none"


def test_with_norms_an_uncited_answer_is_still_rejected(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")

    analysis, source = analyze_problem_context(_inputs(), agent=FakeAgent(make_plan(), citas=[]))

    assert source == "deterministic_baseline" and analysis["grounding"]["llm_status"] == "rejected_no_valid_citations"


def test_decision_trace_separates_what_the_rules_and_the_llm_decided(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    # Las reglas detectan el antipatrón («aprobación» como etiqueta: encuadre e histórico); el LLM dice que NO hay sesgo:
    # el resultado final conserva lo de las reglas (el LLM no lo quita).
    analysis, _ = analyze_problem_context(_inputs(), use_llm=True, use_norms=False, require_citations=False, agent=FakeAgent(make_plan(), citas=[]))

    trace = analysis["decision_trace"]
    assert trace["rules"]["suspected_biases"] == ["FRAMING", "HISTORICAL"]
    assert trace["llm"]["suspected_biases"] == []
    assert trace["final"]["suspected_biases"] == ["FRAMING", "HISTORICAL"]


def test_out_of_scope_has_an_empty_decision_trace():
    out = ProblemContextInput(application_domain="Recomendador de películas", intended_objective="x", target_column="clic", target_description="y")

    analysis, _ = analyze_problem_context(out)

    assert analysis["decision_trace"]["final"] == {"suspected_biases": None, "normative_risk_category": None}


# --- Arnés de punta a punta (solo reglas: determinista) --------------------------------------------------------

def test_harness_end_to_end_with_rules_only_measures_scope_framing_and_wording_sensitivity(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    cases = []
    spec = [
        ("c_sesgo", "IN_SCOPE", True, "Decisión histórica de aprobación del préstamo.", [{"target_description": "Marca de aceptación registrada por el banco."}]),
        ("c_control", "IN_SCOPE", False, "Pago observado en una muestra aleatoria.", []),
        ("c_fuera", "OUT_OF_SCOPE", None, "Clic.", []),
    ]
    for case_id, scope, framing, description, variants in spec:
        domain = "Sistema de recomendación" if scope == "OUT_OF_SCOPE" else "Crédito"
        path = tmp_path / f"{case_id}.json"
        path.write_text(json.dumps({
            "id": case_id, "origen": "independiente", "columnas": ["y", "g"],
            "contexto": {"application_domain": domain, "intended_objective": "Capacidad de pago", "target_column": "y",
                         "target_description": description, "sensitive_attribute": "g"},
            "etiqueta_humana": {"alcance": scope, "sesgo_de_encuadre": framing, "riesgo": None},
            "variantes_de_redaccion": variants,
        }), encoding="utf-8")
        case, errors = load_case(path)
        assert errors == []
        cases.append(case)

    results = [evaluate_case(c, ["reglas"], 5) for c in cases]
    metrics = compute_metrics(results, cases, ["reglas"])

    assert metrics["alcance"]["accuracy"] == 1.0
    framing = metrics["sesgos"]["reglas/final"]["por_tipo"]["FRAMING"]
    assert framing["n"] == 2 and framing["tp"] == 1 and framing["tn"] == 1
    assert metrics["resumen_f1"]["reglas/final"]["F1_framing"] == 1.0 and metrics["resumen_f1"]["reglas/final"]["F1_historical"] is None
    # La variante cambia la palabra «aprobación» por «aceptación»: las reglas (por vocabulario) dejan de detectarlo.
    assert metrics["sensibilidad_a_la_redaccion"]["reglas"] == {"casos_con_variantes": 1, "casos_donde_cambia_el_resultado": 1}
    assert results[0]["items"]["base"]["reglas"]["runs"][0]["latency_s"] >= 0


def test_llm_citation_count_excludes_the_rule_floor_evidence(monkeypatch):
    from auditoria_etica.arnes_evaluacion.ejecutor import _summarize_run

    analysis = {
        "scope_status": "IN_SCOPE",
        "decision_trace": {"final": {"suspected_biases": ["FRAMING"], "normative_risk_category": "HIGH"}, "llm": None},
        "grounding": {
            "llm_status": "accepted", "risk_floor_evidence": ["FLOOR-1"],
            "citations": [{"chunk_id": "FLOOR-1", "standard": "EU_AI_ACT"}, {"chunk_id": "ISO-1", "standard": "ISO_24027"}],
        },
        "plain_language": {"headline": "h"},
    }

    assert _summarize_run(analysis, "llm+normativas")["valid_citations"] == 1


def test_summary_warns_when_llm_runs_failed_and_fell_back_to_the_rules():
    from auditoria_etica.arnes_evaluacion.informe import render_summary

    meta = {"fecha": "x", "git_commit": "abc", "git_cambios_sin_commitear": False, "llm_disponible": True, "modelo_llm": "m",
            "temperatura_llm": 0.0, "recuperador": "r", "repeticiones_llm": 5, "configuraciones": ["llm_con_normas"], "casos": 1, "corpus": []}
    metrics = {
        "alcance": {"n": 0, "accuracy": None, "errores": []}, "sesgos": {}, "resumen_f1": {}, "riesgo": {},
        "llm": {"llm_con_normas": {"consistencia_media_del_llm": None, "estados_del_llm": {"error": 4, "accepted": 1},
                                   "citas_validas_por_respuesta": None, "latencia_media_s": 1.0}},
        "sensibilidad_a_la_redaccion": {"llm_con_normas": {"casos_con_variantes": 0, "casos_donde_cambia_el_resultado": 0}},
    }

    summary = render_summary(meta, metrics, [], {})

    assert "contaminan las filas de LLM" in summary and "'error': 4" in summary


def test_llm_failure_reason_is_recorded_and_reported(monkeypatch):
    from auditoria_etica.arnes_evaluacion.informe import render_summary

    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    analysis, _ = analyze_problem_context(_inputs(), agent=FakeAgent(error=RuntimeError("503 UNAVAILABLE: el modelo está saturado")))

    assert analysis["grounding"]["llm_status"] == "error"
    assert analysis["grounding"]["llm_error"] == "RuntimeError"
    assert "RuntimeError: 503 UNAVAILABLE" in analysis["grounding"]["llm_error_detail"]

    from auditoria_etica.arnes_evaluacion.ejecutor import _summarize_run
    assert "503 UNAVAILABLE" in _summarize_run(analysis, "deterministic_baseline")["llm_error"]

    meta = {"fecha": "x", "git_commit": "abc", "git_cambios_sin_commitear": False, "llm_disponible": True, "modelo_llm": "m",
            "temperatura_llm": 0.0, "recuperador": "r", "repeticiones_llm": 1, "configuraciones": ["llm_con_normas"], "casos": 1, "corpus": []}
    metrics = {
        "alcance": {"n": 0, "accuracy": None, "errores": []}, "sesgos": {}, "resumen_f1": {}, "riesgo": {},
        "llm": {"llm_con_normas": {"consistencia_media_del_llm": None, "estados_del_llm": {"error": 1}, "motivos_de_error": {"RuntimeError: 503": 1},
                                   "citas_validas_por_respuesta": None, "latencia_media_s": 1.0}},
        "sensibilidad_a_la_redaccion": {"llm_con_normas": {"casos_con_variantes": 0, "casos_donde_cambia_el_resultado": 0}},
    }
    assert "Motivos registrados: {'RuntimeError: 503': 1}" in render_summary(meta, metrics, [], {})
