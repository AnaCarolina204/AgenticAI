"""Taxonomía de tres sesgos decidibles sin mirar los datos: FRAMING, HISTORICAL y SELECTION."""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from ethical_audit.context.analyzer import _declared_text, _in_declared, _rule_matches, analyze_problem_context
from ethical_audit.context.knowledge_base import DOMAIN_KNOWLEDGE_BASE
from ethical_audit.context.prompt import CONTEXT_AGENT_SYSTEM_PROMPT
from ethical_audit.context.schema import BiasHypothesis, BiasType, NormCitation, ProblemContextAnalysis, ProblemContextInput
from ethical_audit.evaluation.cases import load_case
from ethical_audit.evaluation.metrics import binary_report
from ethical_audit.evaluation.runner import compute_metrics, evaluate_case
from ethical_audit.ontology.enums import RiskLevel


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

    analysis, _ = analyze_problem_context(_inputs(domain, y, description), _NoRetriever(), use_llm=False)

    assert analysis["suspected_biases"] == expected


def test_each_type_is_assessed_independently_and_rule_evidence_is_literal_text_from_the_declaration():
    inputs = _inputs(y="mora", description="Impago observado en los créditos otorgados.")

    matches = _rule_matches(inputs)

    declared = _declared_text(inputs)
    assert matches and all(_in_declared(quote, declared) for m in matches for quote in m["evidence"])
    analysis, _ = analyze_problem_context(inputs, _NoRetriever(), use_llm=False)
    by_type = {h["bias_type"]: h for h in analysis["bias_hypotheses"]}
    assert by_type["SELECTION"]["suspected"] and by_type["SELECTION"]["textual_evidence"]
    assert not by_type["FRAMING"]["suspected"] and not by_type["HISTORICAL"]["suspected"]  # uno no implica los otros
    assert analysis["framing_bias_suspected"] is False


# --- Evidencia textual estricta sobre las respuestas del LLM -----------------------------------------------------------

def _llm(hypotheses, cited=("AIACT-ANNEX-III-5b",)):
    result = _analysis(hypotheses)
    result = result.model_copy(update={"citations": [NormCitation(chunk_id=c, supports="s") for c in cited]})
    structured = MagicMock()
    structured.invoke.return_value = result
    llm = MagicMock()
    llm.with_structured_output.return_value = structured
    return llm


def _cite(*ids):
    return [NormCitation(chunk_id=i, supports="s") for i in ids]


def _floor(monkeypatch):
    from ethical_audit.knowledge.chunking import NormChunk

    chunk = NormChunk("AIACT-ANNEX-III-5b", "EU_AI_ACT", "primary", "r.md", "ANEXO III, pto. 5(b)", "evaluar la solvencia de personas físicas")
    monkeypatch.setattr("ethical_audit.context.grounding.get_chunk", {chunk.chunk_id: chunk}.get)
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")


def test_an_llm_suspicion_with_fabricated_evidence_is_dropped_and_the_reason_is_traced(monkeypatch):
    _floor(monkeypatch)
    # El modelo sospecha SELECTION citando algo que NO está en lo declarado.
    hyp = BiasHypothesis(bias_type=BiasType.SELECTION, suspected=True, hypothesis="solo se observa en aprobados",
                         textual_evidence=["solo se observa en quienes recibieron crédito"], citations=_cite("AIACT-ANNEX-III-5b"))

    with patch("ethical_audit.context.analyzer.get_llm", return_value=_llm([hyp])):
        analysis, source = analyze_problem_context(_inputs(y="pago", description="Pago observado."), _NoRetriever())

    assert "SELECTION" not in analysis["suspected_biases"]
    assert analysis["decision_trace"]["llm_suspicions_dropped"] == {"SELECTION": "sin evidencia textual verificable en lo declarado"}
    assert analysis["decision_trace"]["llm"]["suspected_biases"] == ["SELECTION"]  # lo que dijo el modelo queda registrado
    assert "sospecha del modelo descartada" in next(h["hypothesis"] for h in analysis["bias_hypotheses"] if h["bias_type"] == "SELECTION")


def test_an_llm_suspicion_with_verbatim_evidence_and_a_citation_is_kept(monkeypatch):
    _floor(monkeypatch)
    hyp = BiasHypothesis(bias_type=BiasType.SELECTION, suspected=True, hypothesis="solo observable en aprobados",
                         textual_evidence=["Pago observado en los créditos otorgados"], citations=_cite("AIACT-ANNEX-III-5b"))
    inputs = _inputs(y="pago", description="Pago observado en los créditos otorgados.")

    with patch("ethical_audit.context.analyzer.get_llm", return_value=_llm([hyp])):
        analysis, source = analyze_problem_context(inputs, _NoRetriever())

    assert source == "llm+normativas" and analysis["suspected_biases"] == ["SELECTION"]
    kept = next(h for h in analysis["bias_hypotheses"] if h["bias_type"] == "SELECTION")
    assert kept["textual_evidence"] == ["Pago observado en los créditos otorgados"]
    assert kept["citations"][0]["chunk_id"] == "AIACT-ANNEX-III-5b"


def test_an_llm_suspicion_without_a_valid_citation_is_dropped_unless_the_rules_already_suspect_it(monkeypatch):
    _floor(monkeypatch)
    no_cite = lambda bias: BiasHypothesis(bias_type=bias, suspected=True, hypothesis="h", textual_evidence=["Pago observado"])  # noqa: E731
    cited_elsewhere = BiasHypothesis(bias_type=BiasType.FRAMING, suspected=False, hypothesis="h", citations=_cite("AIACT-ANNEX-III-5b"))
    inputs = _inputs(y="pago", description="Pago observado.")

    with patch("ethical_audit.context.analyzer.get_llm", return_value=_llm([no_cite(BiasType.HISTORICAL), cited_elsewhere])):
        analysis, _ = analyze_problem_context(inputs, _NoRetriever())

    assert "HISTORICAL" not in analysis["suspected_biases"]
    assert analysis["decision_trace"]["llm_suspicions_dropped"]["HISTORICAL"] == "sin cita normativa válida"


def test_rules_and_llm_are_combined_per_type_and_the_llm_can_add_but_not_remove(monkeypatch):
    _floor(monkeypatch)
    # Las reglas sospechan FRAMING+HISTORICAL («aprobación»); el LLM niega ambos y suma SELECTION con evidencia verificable.
    llm_h = [
        BiasHypothesis(bias_type=BiasType.FRAMING, suspected=False, hypothesis="no"),
        BiasHypothesis(bias_type=BiasType.HISTORICAL, suspected=False, hypothesis="no"),
        BiasHypothesis(bias_type=BiasType.SELECTION, suspected=True, hypothesis="solo aprobados",
                       textual_evidence=["aprobación del préstamo"], citations=_cite("AIACT-ANNEX-III-5b")),
    ]

    with patch("ethical_audit.context.analyzer.get_llm", return_value=_llm(llm_h)):
        analysis, _ = analyze_problem_context(_inputs(), _NoRetriever())

    assert analysis["suspected_biases"] == ["FRAMING", "HISTORICAL", "SELECTION"]
    assert analysis["decision_trace"]["rules"]["suspected_biases"] == ["FRAMING", "HISTORICAL"]
    assert analysis["decision_trace"]["llm"]["suspected_biases"] == ["SELECTION"]


# --- Tarea C: el prompt ------------------------------------------------------------------------------------------------

def test_the_prompt_carries_the_three_operational_definitions_and_the_strict_evidence_rule():
    for needle in ("FRAMING (Sesgo de Encuadre) — ¿QUÉ SE MIDE?", "HISTORICAL (Sesgo Histórico) — ¿DE DÓNDE VIENE Y?",
                   "SELECTION (Sesgo de Selección) — ¿PARA QUIÉN EXISTE Y?", "NO mutuamente excluyentes", "INDEPENDIENTE",
                   "REGLA DE EVIDENCIA TEXTUAL", "SOLO con lo que está DECLARADO", "(S = 1)",
                   "EXACTAMENTE tres entradas", "fragmentos LITERALES", "se DESCARTA"):
        assert needle in CONTEXT_AGENT_SYSTEM_PROMPT, needle


def test_the_plain_text_lists_each_suspected_type_with_its_definition_and_evidence(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    analysis, _ = analyze_problem_context(_inputs(), _NoRetriever(), use_llm=False)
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

    results = [evaluate_case(c, ["reglas"], 5, None) for c in cases]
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
        case.raters = {k: __import__("ethical_audit.evaluation.cases", fromlist=["Label"]).Label(v["alcance"], {**{t: None for t in ("FRAMING", "HISTORICAL", "SELECTION")}, **v["sesgos"]}, None) for k, v in raters(a, b).items()}
        cases.append(case)

    metrics = compute_metrics([evaluate_case(c, ["reglas"], 1, None) for c in cases], cases, ["reglas"])
    agreement = metrics["acuerdo_entre_personas"]

    assert agreement["alcance"]["acuerdo"] == 1.0
    assert agreement["FRAMING"]["n"] == 3 and agreement["FRAMING"]["acuerdo"] == pytest.approx(2 / 3, abs=1e-3)
    assert agreement["HISTORICAL"]["acuerdo"] == pytest.approx(2 / 3, abs=1e-3)
    assert agreement["SELECTION"]["n"] == 0 and agreement["SELECTION"]["acuerdo"] is None
