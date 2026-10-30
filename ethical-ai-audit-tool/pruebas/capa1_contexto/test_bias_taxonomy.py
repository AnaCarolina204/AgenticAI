"""Taxonomía de tres sesgos decidibles sin mirar los datos: FRAMING, HISTORICAL y SELECTION."""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from backend.capa1_contexto.analizador import _declared_text, _in_declared, _rule_matches, analyze_problem_context
from backend.capa1_contexto.base_de_dominios import DOMAIN_KNOWLEDGE_BASE
from backend.capa1_contexto.agente_capa1 import SYSTEM_PROMPT
from pruebas.simulacro_capa1 import CITA_ISO, CITA_LEY, FakeAgent, make_plan
from backend.esquemas.contexto import BiasHypothesis, BiasType, NormCitation, ProblemContextAnalysis, ProblemContextInput
from backend.arnes_evaluacion.casos import load_case
from backend.arnes_evaluacion.metricas import binary_report
from backend.arnes_evaluacion.ejecutor import compute_metrics, evaluate_case
from backend.nucleo.enumeraciones import RiskLevel


def _inputs(domain="Crédito", y="loan_approved", description="Decisión histórica de aprobación del préstamo.", **kw):
    return ProblemContextInput(
        application_domain=domain, intended_objective="Capacidad real de pago", target_column=y,
        target_description=description, sensitive_attribute="gender", **kw,
    )


class _NoRetriever:
    backend = "stub"

    def retrieve(self, *a, **k):
        return []


# --- Tarea A: el esquema -------------------------------------------------------------------------------------------

def test_bias_type_is_a_closed_enum_of_the_three_types():
    assert {b.value for b in BiasType} == {"FRAMING", "HISTORICAL", "SELECTION"}
    assert BiasType("FRAMING") is BiasType.FRAMING


def _analysis(hypotheses):
    return ProblemContextAnalysis(
        bias_hypotheses=hypotheses, normative_risk_category=RiskLevel.HIGH, hypothesis_summary="x",
        affected_dimensions=[], domain_compliance_notes=[], instructions_for_data_profiler=[], chain_of_thought_summary="x",
    )


def test_suspected_biases_is_always_derived_from_the_hypotheses_and_missing_types_are_completed():
    analysis = _analysis([BiasHypothesis(bias_type=BiasType.SELECTION, suspected=True, hypothesis="h")])

    assert analysis.suspected_biases == [BiasType.SELECTION]
    assert [h.bias_type for h in analysis.bias_hypotheses] == [BiasType.FRAMING, BiasType.HISTORICAL, BiasType.SELECTION]
    assert [h.hypothesis for h in analysis.bias_hypotheses[:2]] == ["No evaluado por el modelo."] * 2
    assert analysis.framing_bias_suspected is False


def test_a_caller_cannot_contradict_the_hypotheses_through_suspected_biases():
    hypotheses = [BiasHypothesis(bias_type=b, suspected=False, hypothesis="h") for b in BiasType]

    analysis = ProblemContextAnalysis(
        bias_hypotheses=hypotheses, suspected_biases=[BiasType.FRAMING], normative_risk_category=RiskLevel.HIGH,
        hypothesis_summary="x", affected_dimensions=[], domain_compliance_notes=[], instructions_for_data_profiler=[],
        chain_of_thought_summary="x",
    )

    assert analysis.suspected_biases == []


# --- Tarea B: reclasificación de los antipatrones ------------------------------------------------------------------

def test_every_antipattern_is_tied_to_one_or_more_bias_types():
    patterns = [p for entry in DOMAIN_KNOWLEDGE_BASE.values() for p in entry["antipatterns"]]

    assert len(patterns) == 11
    for pattern in patterns:
        assert pattern["bias_types"] and set(pattern["bias_types"]) <= {b.value for b in BiasType}, pattern["issue"]


@pytest.mark.parametrize(
    "domain, y, description, expected",
    [
        ("Crédito", "loan_approved", "Decisión histórica de aprobación.", ["FRAMING", "HISTORICAL"]),
        ("Crédito", "mora", "Impago observado en los créditos otorgados.", ["SELECTION"]),
        ("Crédito", "buro", "Historial de crédito bancario formal.", ["FRAMING", "SELECTION"]),
        ("Empleo", "horas_conectado", "Horas conectadas como desempeño.", ["FRAMING"]),
        ("Educación", "colegio", "Colegio de procedencia del aspirante.", ["HISTORICAL"]),
        ("Crédito", "pago", "Pago observado en una muestra aleatoria.", []),
    ],
)
def test_rules_activate_the_bias_types_tied_to_each_antipattern(monkeypatch, domain, y, description, expected):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    analysis, _ = analyze_problem_context(_inputs(domain, y, description), use_llm=False)

    assert analysis["suspected_biases"] == expected


def test_each_type_is_assessed_independently_and_rule_evidence_is_literal_text_from_the_declaration():
    inputs = _inputs(y="mora", description="Impago observado en los créditos otorgados.")

    matches = _rule_matches(inputs)

    declared = _declared_text(inputs)
    assert matches and all(_in_declared(quote, declared) for m in matches for quote in m["evidence"])
    analysis, _ = analyze_problem_context(inputs, use_llm=False)
    by_type = {h["bias_type"]: h for h in analysis["bias_hypotheses"]}
    assert by_type["SELECTION"]["suspected"] and by_type["SELECTION"]["textual_evidence"]
    assert not by_type["FRAMING"]["suspected"] and not by_type["HISTORICAL"]["suspected"]  # uno no implica los otros
    assert analysis["framing_bias_suspected"] is False


# --- Evidencia textual estricta sobre las respuestas del LLM -----------------------------------------------------------

def _floor(monkeypatch):
    from backend.capa1_contexto.conocimiento.troceo import NormChunk

    chunk = NormChunk("AIACT-ANNEX-III-5b", "EU_AI_ACT", "primary", "r.md", "ANEXO III, pto. 5(b)", "evaluar la solvencia de personas físicas")
    monkeypatch.setattr("backend.capa1_contexto.fundamentacion.get_chunk", {chunk.chunk_id: chunk}.get)
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")


def test_an_llm_suspicion_with_fabricated_evidence_is_dropped_and_the_reason_is_traced(monkeypatch):
    _floor(monkeypatch)
    # El modelo detecta SELECCIÓN citando algo que NO está en lo declarado.
    plan = make_plan(subtipos=("SESGO_DE_SELECCION",), evidencia=("solo se observa en quienes recibieron crédito",))

    analysis, source = analyze_problem_context(_inputs(y="pago", description="Pago observado."), agent=FakeAgent(plan))

    assert "SELECTION" not in analysis["suspected_biases"]
    assert analysis["decision_trace"]["llm_suspicions_dropped"] == {"SELECTION": "sin evidencia textual verificable en lo declarado"}
    assert analysis["decision_trace"]["llm"]["suspected_biases"] == ["SELECTION"]  # lo que dijo el modelo queda registrado
    assert "sospecha del modelo descartada" in next(h["hypothesis"] for h in analysis["bias_hypotheses"] if h["bias_type"] == "SELECTION")


def test_an_llm_suspicion_with_verbatim_evidence_is_kept_with_the_layer_1_reasoning(monkeypatch):
    _floor(monkeypatch)
    plan = make_plan(subtipos=("SESGO_DE_SELECCION",), evidencia=("Pago observado en los créditos otorgados",))
    inputs = _inputs(y="pago", description="Pago observado en los créditos otorgados.")

    analysis, source = analyze_problem_context(inputs, agent=FakeAgent(plan, citas=[CITA_LEY, CITA_ISO]))

    assert source == "llm+normativas" and analysis["suspected_biases"] == ["SELECTION"]
    kept = next(h for h in analysis["bias_hypotheses"] if h["bias_type"] == "SELECTION")
    assert kept["textual_evidence"] == ["Pago observado en los créditos otorgados"]
    assert "Capa 1: IDC 60/100" in kept["hypothesis"]
    assert [c["chunk_id"] for c in kept["citations"]] == ["ISO_24027_Sintesis.md · 3.1 Sesgo de Encuadre"]  # la hipótesis lleva su respaldo


def test_an_llm_only_suspicion_without_a_normative_citation_in_its_reasoning_is_dropped_even_if_the_plan_cites_the_law(monkeypatch):
    """El plan ya cita la ley (CITA_LEY), pero la fundamentación del sesgo no cita nada: la sospecha solo del modelo no tiene respaldo."""
    _floor(monkeypatch)
    plan = make_plan(subtipos=("SESGO_DE_SELECCION",), evidencia=("Pago observado en los créditos otorgados",))

    analysis, _ = analyze_problem_context(_inputs(y="pago", description="Pago observado en los créditos otorgados."), agent=FakeAgent(plan, citas=[CITA_LEY]))

    assert "SELECTION" not in analysis["suspected_biases"]
    assert analysis["decision_trace"]["llm_suspicions_dropped"] == {"SELECTION": "sin cita normativa válida en la fundamentación del sesgo"}
    assert next(h for h in analysis["bias_hypotheses"] if h["bias_type"] == "SELECTION")["citations"] == []


def test_a_suspicion_the_rules_already_have_is_kept_even_if_the_llm_reasoning_has_no_citation(monkeypatch):
    _floor(monkeypatch)
    plan = make_plan(subtipos=("SESGO_HISTORICO",), evidencia=("aprobación del préstamo",))

    analysis, _ = analyze_problem_context(_inputs(), agent=FakeAgent(plan, citas=[CITA_LEY]))

    assert "HISTORICAL" in analysis["suspected_biases"] and analysis["decision_trace"]["llm_suspicions_dropped"] == {}


def test_without_norms_the_citation_requirement_does_not_apply(monkeypatch):
    """Ablación (B del arnés): sin normativas no hay nada que citar, así que no se exige."""
    _floor(monkeypatch)
    plan = make_plan(subtipos=("SESGO_DE_SELECCION",), evidencia=("Pago observado en los créditos otorgados",))

    analysis, _ = analyze_problem_context(_inputs(y="pago", description="Pago observado en los créditos otorgados."), use_norms=False,
                                          agent=FakeAgent(plan, citas=[]))

    assert "SELECTION" in analysis["suspected_biases"]


def test_the_measurement_subtypes_all_map_to_framing_and_history_to_historical():
    from backend.capa1_contexto.puente_capa1 import detected_biases

    framing = make_plan(subtipos=("PROXY_SIMPLIFICADO", "MEDICION_DIFERENCIAL", "PRECISION_DIFERENCIAL"))
    historical = make_plan(subtipos=("SESGO_HISTORICO",))

    assert detected_biases(framing) == {BiasType.FRAMING} and detected_biases(historical) == {BiasType.HISTORICAL}
    assert detected_biases(make_plan()) == set()


def test_rules_and_llm_are_combined_per_type_and_the_llm_can_add_but_not_remove(monkeypatch):
    _floor(monkeypatch)
    # Las reglas sospechan FRAMING+HISTORICAL («aprobación»); el LLM no detecta ninguno de los dos y suma SELECTION con evidencia verificable.
    plan = make_plan(subtipos=("SESGO_DE_SELECCION",), evidencia=("aprobación del préstamo",))

    analysis, _ = analyze_problem_context(_inputs(), agent=FakeAgent(plan, citas=[CITA_LEY, CITA_ISO]))

    assert analysis["suspected_biases"] == ["FRAMING", "HISTORICAL", "SELECTION"]
    assert analysis["decision_trace"]["rules"]["suspected_biases"] == ["FRAMING", "HISTORICAL"]
    assert analysis["decision_trace"]["llm"]["suspected_biases"] == ["SELECTION"]


# --- El prompt de la Capa 1 ---------------------------------------------------------------------------------------------

def test_the_layer_1_prompt_carries_the_hierarchy_the_five_subtypes_and_the_strict_evidence_rule():
    for needle in ("LEY OBLIGATORIA", "ESTÁNDAR TÉCNICO", "SOPORTE ACADÉMICO (no es norma)", "NUNCA",
                   "PROXY_SIMPLIFICADO (¿QUÉ SE MIDE?)", "MEDICION_DIFERENCIAL", "PRECISION_DIFERENCIAL",
                   "SESGO_HISTORICO (¿DE DÓNDE VIENE Y?)", "SESGO_DE_SELECCION (¿PARA QUIÉN EXISTE Y?)", "No son excluyentes",
                   "evidencia_textual", "SIN CAMBIOS", "literal", "IDC"):
        assert needle in SYSTEM_PROMPT, needle


def test_the_plain_text_lists_each_suspected_type_with_its_definition_and_evidence(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    analysis, _ = analyze_problem_context(_inputs(), use_llm=False)
    points = " ".join(analysis["plain_language"]["points"])

    assert "Sospecha de sesgo de encuadre (a verificar con los datos)" in points
    assert "Sospecha de sesgo histórico (a verificar con los datos)" in points
    assert "Evidencia en lo declarado" in points and "sesgo de selección" not in points
    assert any("[HISTORICAL]" in i for i in analysis["instructions_for_data_profiler"])


# --- Tarea D: arnés con métricas por tipo --------------------------------------------------------------------------------

def _write_case(tmp_path, name, domain, description, labels, columns=("y", "g")):
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps({
        "id": name, "origen": "independiente", "columnas": list(columns),
        "contexto": {"application_domain": domain, "intended_objective": "Capacidad de pago", "target_column": "y",
                     "target_description": description, "sensitive_attribute": "g"},
        "etiqueta_humana": {"alcance": "IN_SCOPE", "sesgos": labels, "riesgo": None},
    }), encoding="utf-8")
    case, errors = load_case(path)
    assert errors == [], errors
    return case


def test_harness_reports_confusion_matrix_precision_recall_and_f1_per_bias_type_and_globally(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    cases = [
        _write_case(tmp_path, "a", "Crédito", "Decisión histórica de aprobación.", {"FRAMING": True, "HISTORICAL": True, "SELECTION": False}),
        _write_case(tmp_path, "b", "Crédito", "Impago observado en los créditos otorgados.", {"FRAMING": False, "HISTORICAL": False, "SELECTION": True}),
        # Las reglas NO lo ven (vocabulario distinto): falso negativo en HISTORICAL; SELECTION etiquetado como indeterminado.
        _write_case(tmp_path, "c", "Crédito", "Marca de aceptación registrada por el banco.", {"FRAMING": False, "HISTORICAL": True, "SELECTION": None}),
    ]

    results = [evaluate_case(c, ["reglas"], 5) for c in cases]
    metrics = compute_metrics(results, cases, ["reglas"])
    per_type = metrics["sesgos"]["reglas/final"]["por_tipo"]

    assert (per_type["FRAMING"]["tp"], per_type["FRAMING"]["tn"], per_type["FRAMING"]["fp"], per_type["FRAMING"]["fn"]) == (1, 2, 0, 0)
    assert (per_type["HISTORICAL"]["tp"], per_type["HISTORICAL"]["tn"], per_type["HISTORICAL"]["fn"]) == (1, 1, 1)
    assert per_type["HISTORICAL"]["recall"] == 0.5 and per_type["HISTORICAL"]["precision"] == 1.0
    assert per_type["SELECTION"]["n"] == 2  # el caso «indeterminado» no cuenta
    glob = metrics["sesgos"]["reglas/final"]["global"]
    assert glob["n"] == 8 and glob["tp"] == 3 and glob["fn"] == 1
    f1 = metrics["resumen_f1"]["reglas/final"]
    assert f1["F1_framing"] == 1.0 and f1["F1_historical"] == pytest.approx(0.667, abs=1e-3) and f1["F1_selection"] == 1.0
    assert f1["F1_global"] == binary_report([(True, True)] * 3 + [(True, False)] + [(False, False)] * 4)["f1"]


def test_labels_are_validated_per_type_and_the_legacy_framing_label_still_loads(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({
        "id": "bad", "columnas": ["y"],
        "contexto": {"application_domain": "Crédito", "intended_objective": "x", "target_column": "y", "target_description": "d"},
        "etiqueta_humana": {"alcance": "IN_SCOPE", "sesgos": {"FRAMING": "si", "RANDOM": True}},
    }), encoding="utf-8")
    _, errors = load_case(bad)
    assert any("tipos desconocidos ['RANDOM']" in e for e in errors) and any("sesgos.FRAMING debe ser" in e for e in errors)

    legacy = tmp_path / "legacy.json"
    legacy.write_text(json.dumps({
        "id": "legacy", "columnas": ["y"],
        "contexto": {"application_domain": "Crédito", "intended_objective": "x", "target_column": "y", "target_description": "d"},
        "etiqueta_humana": {"alcance": "IN_SCOPE", "sesgo_de_encuadre": True},
    }), encoding="utf-8")
    case, errors = load_case(legacy)
    assert errors == [] and case.label.biases == {"FRAMING": True, "HISTORICAL": None, "SELECTION": None}


def test_inter_rater_agreement_is_reported_per_bias_type(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    raters = lambda a, b: {"A": {"alcance": "IN_SCOPE", "sesgos": a}, "B": {"alcance": "IN_SCOPE", "sesgos": b}}  # noqa: E731
    cases = []
    for i, (a, b) in enumerate([
        ({"FRAMING": True, "HISTORICAL": True, "SELECTION": None}, {"FRAMING": True, "HISTORICAL": False, "SELECTION": None}),
        ({"FRAMING": False, "HISTORICAL": False, "SELECTION": None}, {"FRAMING": False, "HISTORICAL": False, "SELECTION": None}),
        ({"FRAMING": True, "HISTORICAL": False, "SELECTION": None}, {"FRAMING": False, "HISTORICAL": False, "SELECTION": None}),
    ]):
        case = _write_case(tmp_path, f"r{i}", "Crédito", "Decisión histórica de aprobación.", a)
        case.raters = {k: __import__("backend.arnes_evaluacion.casos", fromlist=["Label"]).Label(v["alcance"], {**{t: None for t in ("FRAMING", "HISTORICAL", "SELECTION")}, **v["sesgos"]}, None) for k, v in raters(a, b).items()}
        cases.append(case)

    metrics = compute_metrics([evaluate_case(c, ["reglas"], 1) for c in cases], cases, ["reglas"])
    agreement = metrics["acuerdo_entre_personas"]

    assert agreement["alcance"]["acuerdo"] == 1.0
    assert agreement["FRAMING"]["n"] == 3 and agreement["FRAMING"]["acuerdo"] == pytest.approx(2 / 3, abs=1e-3)
    assert agreement["HISTORICAL"]["acuerdo"] == pytest.approx(2 / 3, abs=1e-3)
    assert agreement["SELECTION"]["n"] == 0 and agreement["SELECTION"]["acuerdo"] is None


def test_el_origen_declarado_cuenta_como_texto_declarado_y_llega_al_prompt():
    from backend.capa1_contexto.analizador import _render_inputs
    from backend.esquemas.contexto import ProblemContextInput

    inputs = ProblemContextInput(
        application_domain="credit", intended_objective="decidir créditos", target_column="y",
        dataset_original_purpose="se creó para gestionar cobranza", creator_track_record="sanción de la superintendencia, resolución 123 de 2020",
        dataset_provenance="quién lo creó: banco x",
    )

    assert _in_declared("gestionar cobranza", _declared_text(inputs))
    assert _in_declared("resolución 123 de 2020", _declared_text(inputs))
    rendered = _render_inputs(inputs)
    assert "se creó para gestionar cobranza" in rendered and "banco x" in rendered and "resolución 123" in rendered
    assert "(no declarados)" in _render_inputs(ProblemContextInput(application_domain="d", intended_objective="o", target_column="y"))
