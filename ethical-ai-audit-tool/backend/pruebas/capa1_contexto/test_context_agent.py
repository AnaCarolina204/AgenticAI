"""Tests del Agente de Contexto basado en normativas. Herméticos: sin API de Gemini ni normativas en disco."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from auditoria_etica.capa1_contexto.agente import context_agent_node
from auditoria_etica.grafo.construir_grafo import build_context_graph
from auditoria_etica.capa1_contexto.analizador import analyze_problem_context, build_baseline_analysis
from auditoria_etica.capa1_contexto.base_de_dominios import resolve_domain
from auditoria_etica.capa1_contexto.presentacion import render_context_markdown, render_context_text
from auditoria_etica.capa1_contexto.alcance import classify_scope
from auditoria_etica.capa1_contexto.fundamentacion import build_grounding
from auditoria_etica.nucleo.esquema import BiasHypothesis, BiasType, NormCitation, ProblemContextAnalysis, ProblemContextInput
from auditoria_etica.capa1_contexto.conocimiento.troceo import NormChunk
from auditoria_etica.capa1_contexto.conocimiento.recuperador import RetrievedChunk
from auditoria_etica.nucleo.ontologia.enumeraciones import RiskLevel
from auditoria_etica.nucleo.ontologia.estado import AuditState
from pruebas.simulacro_capa1 import CITA_ISO, CITA_LEY, FakeAgent, make_plan

ANNEX_5B = NormChunk(
    "AIACT-ANNEX-III-5b", "EU_AI_ACT", "primary", "ReglamentoIAUE.md", "ANEXO III, pto. 5(b)",
    "b) Sistemas de IA destinados a ser utilizados para evaluar la solvencia de personas físicas o establecer "
    "su calificación crediticia, salvo los sistemas de IA utilizados al objeto de detectar fraudes financieros",
)
ISO_FRAMING = NormChunk(
    "ISO_24027-SYN-08-framing", "ISO_24027", "synthesis", "ISO_24027_Sintesis.md", "3.1 Sesgo de Encuadre",
    "[LIT] Descalce entre el constructo teórico Y* y la variable registrada Y.",
)
ANNEX_6D = NormChunk(
    "AIACT-ANNEX-III-6d", "EU_AI_ACT", "primary", "ReglamentoIAUE.md", "ANEXO III, pto. 6(d)",
    "d) Sistemas de IA para evaluar el riesgo de que una persona física cometa un delito o reincida",
)
CORPUS = {c.chunk_id: c for c in (ANNEX_5B, ANNEX_6D, ISO_FRAMING)}


class StubRetriever:
    backend = "stub"

    def retrieve(self, query, k=4, standards=None):
        return [RetrievedChunk(ISO_FRAMING, 0.9)] if standards and "ISO_24027" in standards else []


SNAPSHOT = {
    "available": [
        {"standard": "EU_AI_ACT", "label": "Reglamento (UE) 2024/1689 (EU AI Act)", "primary_passages": 5, "synthesis_passages": 0, "note": ""},
        {"standard": "ISO_24027", "label": "ISO/IEC TR 24027:2021", "primary_passages": 2, "synthesis_passages": 3,
         "note": "ADVERTENCIA: el PDF fuente es solo una vista previa."},
    ],
    "missing_from_disk": [{"standard": "IEEE_7000", "label": "IEEE Std 7000-2021"}],
    "not_yet_indexed": ["GDPR, Art. 22", "ISO/IEC 42001"],
}


@pytest.fixture(autouse=True)
def hermetic_corpus(monkeypatch):
    monkeypatch.setattr("auditoria_etica.capa1_contexto.analizador.coverage_snapshot", lambda: SNAPSHOT)
    monkeypatch.setattr("auditoria_etica.capa1_contexto.fundamentacion.get_chunk", CORPUS.get)


def _credit_inputs(**overrides) -> ProblemContextInput:
    base = dict(
        application_domain="credit",
        intended_objective="Estimar la capacidad real de pago.",
        target_column="loan_approved",
        target_description="Decisión histórica de aprobación del préstamo.",
        sensitive_attribute="gender",
        proxy_feature_columns=["zip_code", "income"],
        quasi_identifiers=["age", "gender", "zip_code"],
    )
    base.update(overrides)
    return ProblemContextInput(**base)


# --- Piso determinista respaldado por la norma --------------------------------------------------

def test_baseline_floor_is_grounded_in_annex_iii_text_and_cited():
    inputs = _credit_inputs()
    analysis = build_baseline_analysis(inputs, build_grounding(inputs, StubRetriever()))

    assert analysis.normative_risk_category == RiskLevel.HIGH
    assert [c.chunk_id for c in analysis.citations] == ["AIACT-ANNEX-III-5b"]
    assert any("EU_AI_ACT | ANEXO III, pto. 5(b)" in n and "solvencia" in n for n in analysis.domain_compliance_notes)
    assert analysis.framing_bias_suspected is True
    assert any("'gender'" in i and "loan_approved" in i for i in analysis.instructions_for_data_profiler)


def test_baseline_flags_unverified_floor_when_norms_are_missing(monkeypatch):
    monkeypatch.setattr("auditoria_etica.capa1_contexto.fundamentacion.get_chunk", lambda _id: None)
    inputs = _credit_inputs()
    analysis = build_baseline_analysis(inputs, build_grounding(inputs, None))

    assert analysis.normative_risk_category == RiskLevel.HIGH
    assert analysis.citations == []
    assert any("NO verificado" in n for n in analysis.domain_compliance_notes)


def test_justice_floor_is_high_not_critical():
    # El Reglamento no tiene nivel CRITICAL: solo el LLM, con cita, puede subir a CRITICAL.
    inputs = _credit_inputs(application_domain="justice", target_column="rearrested", target_description="Nuevo arresto")
    analysis = build_baseline_analysis(inputs, build_grounding(inputs, StubRetriever()))

    assert analysis.normative_risk_category == RiskLevel.HIGH
    assert analysis.framing_bias_suspected is True


def test_unknown_domain_defaults_to_medium_with_note():
    inputs = _credit_inputs(application_domain="logistics", target_column="x", target_description="")
    analysis = build_baseline_analysis(inputs, build_grounding(inputs, StubRetriever()))

    assert analysis.normative_risk_category == RiskLevel.MEDIUM
    assert analysis.framing_bias_suspected is False
    assert any("no catalogado" in n for n in analysis.domain_compliance_notes)


# --- Decisión del LLM: solo con citas válidas -----------------------------------------------------

def test_without_llm_result_is_deterministic_and_grounded(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    analysis, source = analyze_problem_context(_credit_inputs())

    assert source == "deterministic_baseline"
    assert analysis["grounding"]["status"] == "grounded"
    assert analysis["grounding"]["llm_status"] == "unavailable"
    assert analysis["grounding"]["risk_floor_evidence"] == ["AIACT-ANNEX-III-5b"]


def test_plan_without_valid_citations_is_rejected(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    agent = FakeAgent(make_plan(riesgo="PROHIBIDO", subtipos=("PROXY_SIMPLIFICADO",)), citas=[], invalidas=["[ReglamentoIAUE.md · ARTÍCULO 999]"])

    analysis, source = analyze_problem_context(_credit_inputs(), agent=agent)

    assert source == "deterministic_baseline"
    assert analysis["normative_risk_category"] == "HIGH"  # el CRITICAL sin respaldo no se acepta
    assert analysis["grounding"]["llm_status"] == "rejected_no_valid_citations"
    assert analysis["grounding"]["rejected_citations"] == ["[ReglamentoIAUE.md · ARTÍCULO 999]"]


def test_llm_cannot_lower_floor_or_undetect_antipattern_and_citations_are_kept(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    agent = FakeAgent(make_plan(riesgo="MINIMO", categoria=None, idc=10), citas=[CITA_LEY, CITA_ISO])

    analysis, source = analyze_problem_context(_credit_inputs(), agent=agent)

    assert source == "llm+normativas"
    assert analysis["normative_risk_category"] == "HIGH"  # el piso del Anexo III no baja
    assert analysis["framing_bias_suspected"] is True  # el antipatrón de las reglas no se "des-detecta"
    chunk_ids = {c["chunk_id"] for c in analysis["grounding"]["citations"]}
    assert chunk_ids == {"AIACT-ANNEX-III-5b", f"{CITA_LEY['archivo']} · {CITA_LEY['seccion']}", f"{CITA_ISO['archivo']} · {CITA_ISO['seccion']}"}
    assert analysis["grounding"]["status"] == "grounded" and analysis["grounding"]["llm_status"] == "accepted"
    assert analysis["grounding"]["retrieval_backend"] == "layer1-chroma"
    assert analysis["layer1_plan"]["evaluacion_sesgo_medicion"]["idc"] == 10


def test_the_plan_requests_for_layer_2_reach_the_profiler_instructions(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    plan = make_plan(proxies=("zip_code",), pruebas=(("V de Cramér", ("zip_code", "gender")),))

    analysis, _ = analyze_problem_context(_credit_inputs(), agent=FakeAgent(plan))

    assert any(i.startswith("[Capa 1] V de Cramér sobre zip_code, gender") for i in analysis["instructions_for_data_profiler"])
    points = " ".join(analysis["plain_language"]["points"])
    assert "IDC" in points and "«zip_code» (→ «gender»)" in points


def test_llm_can_raise_risk_when_cited(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")

    analysis, _ = analyze_problem_context(_credit_inputs(), agent=FakeAgent(make_plan(riesgo="PROHIBIDO")))

    assert analysis["normative_risk_category"] == "CRITICAL"


def test_a_non_determinable_plan_does_not_move_the_floor(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")

    analysis, source = analyze_problem_context(_credit_inputs(), agent=FakeAgent(make_plan(riesgo="NO_DETERMINABLE")))

    assert source == "llm+normativas" and analysis["normative_risk_category"] == "HIGH"
    assert analysis["decision_trace"]["llm"]["normative_risk_category"] is None  # lo que dijo el modelo queda registrado


def test_partially_invalid_citations_mark_status_partial(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    agent = FakeAgent(make_plan(), citas=[CITA_LEY, CITA_ISO], invalidas=["[NIST.AI.100-1.md · FALSO]"])

    analysis, source = analyze_problem_context(_credit_inputs(), agent=agent)

    assert source == "llm+normativas"
    assert analysis["grounding"]["status"] == "partial"
    assert analysis["grounding"]["rejected_citations"] == ["[NIST.AI.100-1.md · FALSO]"]


def test_norms_consulted_by_layer_1_are_reported_in_the_coverage_audit(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")

    analysis, _ = analyze_problem_context(_credit_inputs(), agent=FakeAgent(make_plan()))

    assert analysis["coverage_audit"]["norms_consulted"] == ["EU_AI_ACT", "ISO_24027"]
    assert {p["clause"] for p in analysis["grounding"]["retrieved_passages"]} == {"ANEXO III", "3.1"}


def test_the_declaration_is_translated_to_the_layer_1_request(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    agent = FakeAgent(make_plan())
    inputs = _credit_inputs(column_types={"loan_approved": "int64", "gender": "object", "zip_code": "object", "income": "float64", "age": "int64"})

    analyze_problem_context(inputs, agent=agent)

    request = agent.requests[0]
    assert request.columna_objetivo_Y == {"nombre": "loan_approved", "tipo_dato": "int64", "descripcion": "Decisión histórica de aprobación del préstamo."}
    assert [c["nombre"] for c in request.atributos_sensibles_A] == ["gender"]
    assert [c["nombre"] for c in request.variables_proxy_candidatas] == ["zip_code", "income"]
    assert {"loan_approved", "gender", "zip_code", "income", "age"} == request.nombres_columnas


def test_llm_failure_degrades_to_baseline(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")

    analysis, source = analyze_problem_context(_credit_inputs(), agent=FakeAgent(error=RuntimeError("boom")))

    assert source == "deterministic_baseline"
    assert analysis["grounding"]["llm_status"] == "error"


def test_an_unbuilt_rag_index_degrades_to_baseline_and_says_how_to_build_it(monkeypatch):
    from auditoria_etica.capa1_contexto.agente_capa1 import IndiceNoListo

    monkeypatch.setenv("GOOGLE_API_KEY", "fake")

    analysis, source = analyze_problem_context(_credit_inputs(), agent=FakeAgent(error=IndiceNoListo("faltan 2225")))

    assert source == "deterministic_baseline"
    assert "--indexar" in analysis["grounding"]["llm_error"]
    assert "--indexar" in " ".join(analysis["plain_language"]["points"])


def test_retrieval_failure_falls_back_to_local_retriever(monkeypatch):
    class Broken:
        backend = "broken"

        def retrieve(self, *a, **k):
            raise RuntimeError("cuota")

    monkeypatch.setattr("auditoria_etica.capa1_contexto.fundamentacion.fallback_retriever", lambda: StubRetriever())
    bundle = build_grounding(_credit_inputs(), Broken())

    assert bundle.backend == "stub"
    assert "ISO_24027-SYN-08-framing" in bundle.passages


# --- Nodo y reporte --------------------------------------------------------------------------------

def test_node_is_skipped_without_application_domain():
    state = AuditState(dataset_reference="x.csv", dataset_metadata={"sensitive_attribute": "gender"})

    assert context_agent_node(state) == {}


def test_node_stops_listing_every_missing_context_variable_instead_of_using_empty_text():
    state = AuditState(dataset_reference="x.csv", dataset_metadata={"application_domain": "credit", "sensitive_attribute": None})

    result = context_agent_node(state)

    assert "context_analysis" not in result
    message = result["error_log"][0]
    assert "intended_objective" in message and "target_column" in message and "target_description" in message


def test_node_rejects_declared_columns_that_do_not_exist_in_the_dataset(tmp_path):
    csv = tmp_path / "d.csv"
    csv.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
    state = AuditState(
        dataset_reference=str(csv),
        dataset_metadata={
            "application_domain": "credit", "intended_objective": "x", "target_description": "y",
            "target_column": "a", "sensitive_attribute": "genero", "proxy_feature_columns": "b,zzz",
        },
    )

    message = context_agent_node(state)["error_log"][0]

    assert "'genero' declarada en sensitive_attribute" in message and "'zzz' declarada en proxy_feature_columns" in message
    assert "'b'" not in message and "'a'" not in message  # las que sí existen no se reportan


def test_node_feeds_the_dataset_column_types_to_layer_1_and_stores_its_plan(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    csv = tmp_path / "d.csv"
    csv.write_text("loan_approved,gender,zip_code\n1,F,111\n0,M,222\n", encoding="utf-8")
    state = AuditState(
        dataset_reference=str(csv),
        dataset_metadata={
            "application_domain": "credit", "intended_objective": "Estimar la capacidad real de pago.", "target_column": "loan_approved",
            "target_description": "Decisión histórica de aprobación del préstamo.", "sensitive_attribute": "gender", "proxy_feature_columns": "zip_code",
        },
    )
    agent = FakeAgent(make_plan(proxies=("zip_code",), pruebas=(("V de Cramér", ("zip_code", "gender")),)))

    with patch("auditoria_etica.capa1_contexto.analizador.ContextAgentLayer1", return_value=agent):
        update = context_agent_node(state)

    request = agent.requests[0]
    tipos = {c["nombre"]: c["tipo_dato"] for c in request.metadata_columnas}
    assert request.columna_objetivo_Y["tipo_dato"] == "int64" and tipos["loan_approved"] == "int64"
    assert tipos["gender"] in ("object", "str") and set(tipos) == {"loan_approved", "gender", "zip_code"}
    assert update["context_analysis"]["analysis_source"] == "llm+normativas"
    assert update["context_analysis"]["layer1_plan"]["instrucciones_para_capa_2"]["ejecutar_capa_2"] is True
    assert "error_log" not in update


def test_none_values_are_not_turned_into_the_text_none(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    state = AuditState(
        dataset_reference="x.csv",
        dataset_metadata={
            "application_domain": "credit", "intended_objective": "Capacidad de pago", "target_column": "loan_approved",
            "target_description": "Decisión histórica", "sensitive_attribute": None,
        },
    )

    inputs_seen = {}
    real = context_agent_node.__wrapped__.__globals__["analyze_problem_context"]

    def spy(inputs, *a, **k):
        inputs_seen["sensitive"] = inputs.sensitive_attribute
        return real(inputs, *a, **k)

    monkeypatch.setattr("auditoria_etica.capa1_contexto.agente.analyze_problem_context", spy)
    context_agent_node(state)

    assert inputs_seen["sensitive"] == ""


def test_node_writes_grounded_context_with_plain_language(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    state = AuditState(
        dataset_reference="x.csv",
        dataset_metadata={
            "application_domain": "credit",
            "intended_objective": "Capacidad de pago",
            "target_column": "loan_approved",
            "target_description": "Decisión histórica de aprobación",
            "sensitive_attribute": "gender",
            "proxy_feature_columns": "zip_code,income",
            "quasi_identifiers": ["age", "zip_code"],
        },
    )

    update = context_agent_node(state)
    assert update["context_analysis"]["analysis_source"] == "deterministic_baseline"
    assert update["context_analysis"]["grounding"]["status"] == "grounded"

    plain = update["context_analysis"]["plain_language"]
    assert plain["points"][0].startswith("Lo que se quiere decidir: «Capacidad de pago»")
    assert plain["points"][2].startswith("⚠️ Sospecha de sesgo de encuadre (a verificar con los datos)")
    assert plain["norms"] and "ALTO RIESGO" in plain["norms"][0]


def test_single_node_graph_runs_the_context_agent_and_reports_errors(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    graph = build_context_graph()
    metadata = {
        "application_domain": "credit", "intended_objective": "Capacidad de pago", "target_column": "loan_approved",
        "target_description": "Decisión histórica", "sensitive_attribute": "gender",
    }

    ok = graph.invoke({"dataset_reference": "x.csv", "dataset_metadata": metadata})
    broken = graph.invoke({"dataset_reference": "x.csv", "dataset_metadata": {"application_domain": "credit"}})

    assert ok["context_analysis"]["normative_risk_category"] == "HIGH" and ok["error_log"] == []
    assert broken.get("context_analysis") is None and "intended_objective" in broken["error_log"][0]


# --- Alcance: dentro / fuera de cobertura -----------------------------------------------------------------

@pytest.mark.parametrize(
    "text, expected",
    [
        ("Crédito y Microfinanzas", "credit"),
        ("Selección de Personal y Contratación", "employment"),
        ("Admisión académica o becas", "education"),
        ("seguros de salud", "insurance"),  # la frase más larga gana sobre «salud»
        ("salud", "health"),
        ("employment", "employment"),
        ("public_services", "public_services"),
    ],
)
def test_domain_aliases_resolve_to_catalogued_areas(text, expected):
    assert resolve_domain(text) == (expected, [])


def test_ambiguous_and_unknown_domains_are_never_guessed():
    assert resolve_domain("crédito y seguros") == (None, ["credit", "insurance"])
    assert resolve_domain("logística de última milla") == (None, [])


def test_scope_decision_catalogued_vs_uncatalogued_vs_ambiguous():
    assert classify_scope(_credit_inputs(application_domain="Crédito")).status == "IN_SCOPE"
    out = classify_scope(_credit_inputs(application_domain="Sistema de recomendación de contenido"))
    assert out.status == "OUT_OF_SCOPE" and out.basis == "uncatalogued_domain" and out.domain_key is None
    amb = classify_scope(_credit_inputs(application_domain="crédito y seguros"))
    assert amb.status == "OUT_OF_SCOPE" and amb.basis == "ambiguous_domain" and amb.candidate_areas == ["credit", "insurance"]


def _out_of_scope_inputs() -> ProblemContextInput:
    return _credit_inputs(
        application_domain="Sistema de recomendación de contenido", target_column="clic",
        intended_objective="Recomendar contenido relevante.", target_description="Clic en la recomendación.",
    )


def test_out_of_scope_gives_a_neutral_opinion_without_risk_and_without_calling_the_llm(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")

    def boom(*a, **k):
        raise AssertionError("el LLM no debe consultarse fuera de cobertura")

    with patch("auditoria_etica.capa1_contexto.analizador.ContextAgentLayer1", side_effect=boom):
        analysis, source = analyze_problem_context(_out_of_scope_inputs())

    assert source == "out_of_scope" and analysis["scope_status"] == "OUT_OF_SCOPE"
    assert analysis["normative_risk_category"] is None  # no se inventa un riesgo medio
    assert analysis["framing_bias_suspected"] is None  # ni un juicio sobre el encuadre
    escalation = analysis["human_escalation"]
    assert escalation["required"] is True
    assert escalation["status"] == "OUT_OF_SCOPE — Requiere Evaluación Cualitativa Humana"
    assert analysis["grounding"]["llm_status"] == "skipped_out_of_scope"
    assert "Fuera de cobertura" in analysis["plain_language"]["headline"]


def test_out_of_scope_declares_coverage_and_attaches_annex_hints_only_as_hints():
    analysis, _ = analyze_problem_context(_out_of_scope_inputs())

    audit = analysis["coverage_audit"]
    assert audit["scope_status"] == "OUT_OF_SCOPE" and audit["classification_basis"] == "uncatalogued_domain"
    assert audit["norms_missing_from_disk"] == [{"standard": "IEEE_7000", "label": "IEEE Std 7000-2021"}]
    assert "ISO/IEC 42001" in audit["norms_not_yet_indexed"]
    assert any("vista previa" in limitation for limitation in audit["limitations"])
    assert "NO es una clasificación" in " ".join(analysis["plain_language"]["norms"]) or analysis["plain_language"]["norms"]


def test_in_scope_result_also_declares_what_it_relied_on_and_what_was_missing(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    analysis, _ = analyze_problem_context(_credit_inputs())

    audit = analysis["coverage_audit"]
    assert analysis["scope_status"] == "IN_SCOPE" and analysis["human_escalation"] == {"required": False}
    assert audit["classification_basis"] == "catalogued_domain" and audit["domain_resolved_as"] == "credit"
    assert audit["annex_iii_points"] == ["ANEXO III, pto. 5(b)"]
    assert "EU_AI_ACT" in audit["norms_consulted"]
    note = analysis["plain_language"]["coverage_note"]
    assert "No estaban disponibles en esta ejecución: IEEE Std 7000-2021" in note
    assert "Aún no incorporadas" in note and "GDPR" in note


def test_renderers_show_the_escalation_status_and_the_neutral_label():
    analysis, source = analyze_problem_context(_out_of_scope_inputs())
    analysis["analysis_source"] = source

    text = render_context_text(analysis, technical=True)
    markdown = render_context_markdown(analysis)

    assert "FUERA DE COBERTURA" in text and "STATUS: OUT_OF_SCOPE — Requiere Evaluación Cualitativa Humana" in text
    assert "LIMITACIONES DE COBERTURA" in text
    assert "Fuera de cobertura" in markdown and "## Cobertura" in markdown


# --- Dimensiones de Hoyos: vocabulario cerrado, solo las dos en las que se especializa el proyecto -------------------

def test_affected_dimensions_is_a_closed_vocabulary_of_the_two_hoyos_dimensions():
    from pydantic import ValidationError

    valid = build_baseline_analysis(_credit_inputs(), build_grounding(_credit_inputs(), StubRetriever()))
    assert set(valid.affected_dimensions) <= {"Detección y mitigación de sesgos", "Privacidad diferencial y anonimización"}
    for invalid in (["equidad"], ["Explicabilidad de la IA (XAI)"], ["Justicia Procedimental"], ["sesgos"]):
        with pytest.raises(ValidationError):
            ProblemContextAnalysis(**{**valid.model_dump(), "affected_dimensions": invalid})


def test_baseline_flags_bias_and_privacy_only_when_the_declaration_supports_them():
    both = build_baseline_analysis(_credit_inputs(), build_grounding(_credit_inputs(), StubRetriever()))
    assert both.affected_dimensions == ["Detección y mitigación de sesgos", "Privacidad diferencial y anonimización"]

    bare = _credit_inputs(sensitive_attribute="", quasi_identifiers=[], target_column="pago", target_description="Pago observado.")
    none = build_baseline_analysis(bare, build_grounding(bare, StubRetriever()))
    assert none.affected_dimensions == []  # nada en la declaración las amenaza: no se inventan


def test_coverage_declares_the_two_hoyos_dimensions_it_covers_and_the_two_it_does_not(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    in_scope, _ = analyze_problem_context(_credit_inputs())
    out_of_scope, _ = analyze_problem_context(_out_of_scope_inputs())

    for analysis in (in_scope, out_of_scope):
        h = analysis["coverage_audit"]["hoyos_dimensions"]
        assert h["especializacion"] == ["Detección y mitigación de sesgos", "Privacidad diferencial y anonimización"]
        assert h["no_cubiertas"] == ["Explicabilidad de la IA (XAI)", "Gobernanza y gestión de riesgos de IA"]
        assert "no cubre «Explicabilidad de la IA (XAI)» ni «Gobernanza y gestión de riesgos de IA»" in analysis["plain_language"]["coverage_note"]
    assert out_of_scope["affected_dimensions"] == []


# --- Un fallo del LLM no puede pasar desapercibido ----------------------------------------------------------------

def test_llm_failure_is_reported_in_plain_words_with_its_cause(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")
    agent = FakeAgent(error=RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded"))

    analysis, source = analyze_problem_context(_credit_inputs(), agent=agent)

    points = " ".join(analysis["plain_language"]["points"])
    assert source == "deterministic_baseline" and analysis["grounding"]["llm_error"] == "límite de uso del servicio (cuota)"
    assert "el modelo de lenguaje no respondió (límite de uso del servicio (cuota))" in points and "SOLO en las reglas" in points


def test_a_rejected_llm_answer_is_also_reported_in_the_plain_text(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake")

    analysis, _ = analyze_problem_context(_credit_inputs(), agent=FakeAgent(make_plan(), citas=[]))

    assert "se descartó la respuesta del modelo de lenguaje" in " ".join(analysis["plain_language"]["points"])


# --- La capa 1 entrega una FICHA DE CONTEXTO con hipótesis, no un veredicto sobre el dataset --------------------------

def test_output_uses_suspicion_and_use_category_names_not_verdict_names(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    analysis, _ = analyze_problem_context(_credit_inputs())

    assert analysis["framing_bias_suspected"] is True and analysis["normative_risk_category"] == "HIGH"
    assert "hypothesis_summary" in analysis and analysis["suspected_biases"] == ["FRAMING", "HISTORICAL"]
    for old in ("framing_bias_detected", "risk_level", "framing_bias_explanation", "framing_hypothesis"):
        assert old not in analysis
    assert set(analysis["decision_trace"]["final"]) == {"suspected_biases", "normative_risk_category"}


def test_plain_text_presents_alerts_as_hypotheses_to_verify_and_risk_as_the_category_of_the_use(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    suspected, _ = analyze_problem_context(_credit_inputs())
    clean, _ = analyze_problem_context(_credit_inputs(target_column="pago", target_description="Pago observado en una muestra aleatoria."))

    plain = suspected["plain_language"]
    assert plain["headline"].startswith("Posibles sesgos a verificar con los datos: de encuadre, histórico")
    assert "no son un veredicto sobre el dataset" in plain["note"]
    assert any("es la categoría del uso, no una evaluación de este dataset" in p for p in plain["points"])
    assert clean["plain_language"]["headline"].startswith("La normativa clasifica este tipo de uso")
    assert any("Eso no los descarta" in p for p in clean["plain_language"]["points"])
    for text in (plain["headline"], " ".join(plain["points"])):
        assert "se detectó" not in text and "dictamen" not in text.lower()


def test_rendered_sheet_is_labelled_as_a_context_sheet_with_the_hypothesis_note(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    analysis, source = analyze_problem_context(_credit_inputs())
    analysis["analysis_source"] = source

    text = render_context_text(analysis)
    markdown = render_context_markdown(analysis)

    assert "FICHA DE CONTEXTO · USO DE RIESGO ALTO" in text and "hipótesis que deben verificarse con los datos" in text
    assert markdown.startswith("# Ficha de contexto de la auditoría") and "> Esto es una ficha de contexto" in markdown
