"""Agente conversacional: el LLM se simula (guion); lo que se prueba es lo que NO puede hacer el modelo aunque quiera."""
from __future__ import annotations

import json

import pytest
from langchain_core.messages import AIMessage

from backend.interfaz.chat.agente import ChatAgent, build_tools
from backend.interfaz.chat.sesion import ChatSession, unverified_numbers
from backend.capa1_contexto.conocimiento.recuperador import corpus
from utilidades.sesgo_plantado import disparity_dataset


class ScriptedLLM:
    """Modelo simulado: devuelve respuestas de un guion y registra lo que vio."""

    def __init__(self, replies):
        self.replies, self.seen = list(replies), []

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self.seen.append(list(messages))
        return self.replies.pop(0)


def call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"c-{name}"}])


def _csv(tmp_path, n=800):
    df = disparity_dataset({"A": n, "B": n}, {"A": 0.6, "B": 0.3}, seed=3).rename(columns={"grupo": "genero", "resultado": "aprobado"})
    path = tmp_path / "datos.csv"
    df.to_csv(path, index=False)
    return str(path)


def _session(tmp_path, confirm=lambda f, v: True):
    return ChatSession(_csv(tmp_path), confirm=confirm, require_ficha=False)


# --- Lo que el modelo no puede inventar ------------------------------------------------------------------------------

def test_a_free_text_declaration_needs_a_literal_quote_of_what_the_person_said(tmp_path):
    s = _session(tmp_path)
    s.user_messages.append("Quiero apoyar la aprobación de créditos de consumo")

    invented = s.propose("intended_objective", "Maximizar la rentabilidad del banco", "Quiero maximizar la rentabilidad")
    grounded = s.propose("application_domain", "Crédito de consumo", "aprobación de créditos de consumo")

    assert invented["ok"] is False and "LITERAL" in invented["reason"]
    assert grounded["ok"] is True and s.declarations["application_domain"] == "Crédito de consumo"
    assert "intended_objective" not in s.declarations


def test_nothing_is_stored_unless_the_person_confirms(tmp_path):
    s = _session(tmp_path, confirm=lambda f, v: False)

    result = s.propose("target_column", "aprobado")

    assert result["ok"] is False and "NO confirmó" in result["reason"] and s.declarations == {}


def test_columns_must_exist_and_the_protected_attribute_cannot_be_the_target(tmp_path):
    s = _session(tmp_path)

    assert "no existe" in s.propose("target_column", "inexistente")["reason"]
    assert "Quisiste decir" in s.propose("target_column", "APROBADO")["reason"]
    assert s.propose("target_column", "aprobado")["ok"]
    assert "misma columna" in s.propose("sensitive_attribute", "aprobado")["reason"]
    assert s.propose("legitimate_factors", "genero, inexistente")["ok"] is False


def test_the_favorable_value_must_exist_in_y_and_is_never_guessed(tmp_path):
    s = _session(tmp_path)

    assert "primero" in s.propose("favorable_outcome", "1")["reason"]
    s.propose("target_column", "aprobado")
    assert s.propose("favorable_outcome", "si")["ok"] is False
    assert s.propose("favorable_outcome", "1")["ok"] is True


def test_unknown_fields_are_rejected(tmp_path):
    assert _session(tmp_path).propose("veredicto", "sesgado")["ok"] is False


def test_run_audit_refuses_until_the_minimum_declarations_are_confirmed(tmp_path):
    result = _session(tmp_path).run_audit()

    assert result["ok"] is False and "application_domain" in result["missing_required"]


# --- Cifras ---------------------------------------------------------------------------------------------------------

def test_numbers_must_come_from_tool_results_rounding_and_percentages_allowed():
    evidence = ['{"ratio": 0.9606, "rate": 0.1095, "n": 32561, "p_value": 0.0}']

    assert unverified_numbers("La razón es 0,96 y el 10,9 % de 32.561 filas; son 3 sesgos en 2024.", evidence) == []  # punto de miles
    assert unverified_numbers("Hay 40.000 filas.", evidence) == ["40.000"]
    assert unverified_numbers("La razón es 0,96 y el 10,9 %.", evidence) == []
    assert unverified_numbers("La razón es 0,42 y el 55 %.", evidence) == ["0,42", "55 %"]
    assert unverified_numbers("Son 3 sesgos y 2 capas en 2024.", evidence) == []


def test_the_assistant_is_flagged_when_it_states_a_number_no_tool_returned(tmp_path):
    s = _session(tmp_path)
    agent = ChatAgent(s, ScriptedLLM([AIMessage(content="La brecha es del 73,4 %.")]))

    answer = agent.turn("¿cuánta brecha hay?")

    assert "73,4 %" in answer and "no están verificadas" in answer


# --- La conversación --------------------------------------------------------------------------------------------------

def test_the_greeting_is_deterministic_and_gives_minimal_context_without_calling_the_model(tmp_path):
    llm = ScriptedLLM([])
    agent = ChatAgent(_session(tmp_path), llm)

    greeting = agent.start()

    assert "1.600 filas" in greeting and "aprobado" in greeting and "¿para qué se va a usar el modelo?" in greeting and llm.seen == []


def test_a_full_scripted_conversation_declares_with_confirmation_and_saves_the_transcript(tmp_path):
    s = _session(tmp_path)
    llm = ScriptedLLM([
        call("propose_declaration", field="application_domain", value="Crédito de consumo", user_quote="créditos de consumo"),
        AIMessage(content="Anotado. ¿Qué quieres decidir realmente?"),
        call("propose_declaration", field="target_column", value="aprobado"),
        AIMessage(content="Perfecto, Y es «aprobado»."),
    ])
    agent = ChatAgent(s, llm)
    agent.start()

    first = agent.turn("Quiero apoyar la aprobación de créditos de consumo")
    second = agent.turn("la columna es aprobado")
    path = s.save(tmp_path / "chat.json", agent.transcript, "modelo-simulado")
    saved = json.loads(path.read_text(encoding="utf-8"))

    assert first.startswith("Anotado") and second.startswith("Perfecto")
    assert saved["declaraciones_confirmadas"] == {"application_domain": "Crédito de consumo", "target_column": "aprobado"}
    assert [t["tool"] for t in saved["utilidades_usadas"]] == ["propose_declaration", "propose_declaration"]
    assert [m["rol"] for m in saved["conversacion"]][:3] == ["asistente", "persona", "asistente"]


def test_a_failing_model_is_reported_in_plain_words_and_the_conversation_survives(tmp_path):
    class Broken(ScriptedLLM):
        def invoke(self, messages):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")

    answer = ChatAgent(_session(tmp_path), Broken([])).turn("hola")

    assert "cuota" in answer


def test_tool_errors_are_returned_to_the_model_instead_of_crashing(tmp_path):
    agent = ChatAgent(_session(tmp_path), ScriptedLLM([call("column_values", column="inexistente"), AIMessage(content="Esa columna no existe.")]))

    assert agent.turn("¿qué valores tiene X?").startswith("Esa columna")


@pytest.mark.skipif(not corpus(), reason="faltan las normativas en disco")
def test_running_the_audit_through_the_chat_explains_with_numbers_from_the_tools(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "")  # vacío: python-dotenv no lo sobrescribe, y no se gasta cuota
    monkeypatch.setenv("NORMS_RETRIEVER", "tfidf")
    s = _session(tmp_path)
    s.user_messages.append("Quiero decidir la capacidad de pago en créditos; el resultado es la decisión histórica de aprobación del préstamo")
    for field, value, quote in [
        ("application_domain", "Crédito", "créditos"), ("intended_objective", "Capacidad de pago", "capacidad de pago"),
        ("target_description", "Decisión histórica de aprobación del préstamo", "decisión histórica de aprobación del préstamo"),
        ("target_column", "aprobado", ""), ("sensitive_attribute", "genero", ""), ("favorable_outcome", "1", ""),
    ]:
        assert s.propose(field, value, quote)["ok"], field

    result = s.run_audit()
    verdicts = {r["bias_type"]: r["verdict"] for r in result["bias_report"]}

    assert result["ok"] and verdicts["HISTORICAL"] in ("confirmed", "supported_without_context")
    details = s.finding_details("DISPARITY_AGENT")
    assert details["ok"] and details["status"] == "SUPPORTED" and details["measurements"]["ratio_lowest_over_highest"] < 0.8
    assert {t.name for t in build_tools(s)} == {"dataset_overview", "column_values", "suggest_target_columns", "propose_declaration", "show_declarations", "run_audit", "finding_details", "faq"}


def test_column_values_never_returns_values_of_columns_that_identify_people(tmp_path):
    import pandas as pd

    n = 60
    path = tmp_path / "p.csv"
    pd.DataFrame({"email": [f"p{i}@x.com" for i in range(n)], "customer_id": range(n), "grupo": ["A", "B"] * (n // 2), "resultado": [1, 0, 0] * (n // 3)}).to_csv(path, index=False)
    s = ChatSession(str(path), confirm=lambda f, v: True)

    for column in ("email", "customer_id"):
        info = s.column_values(column)
        assert info["restricted"] is True and "top_values" not in info and "summary" not in info
    assert "p1@x.com" not in str(s.column_values("email")) and s.column_values("grupo")["top_values"]


def test_the_k_threshold_is_declared_as_an_integer_and_an_invalid_one_is_refused(tmp_path):
    s = _session(tmp_path)
    ok = s.declare_direct("k_threshold", "8")
    bad = s.declare_direct("k_threshold", "1")

    assert ok["ok"] is True and s.declarations["k_threshold"] == 8
    assert bad["ok"] is False and "entero ≥ 2" in bad["reason"] and s.declarations["k_threshold"] == 8


def test_el_100_de_de_cada_100_personas_no_se_marca_como_cifra_sin_verificar():
    from backend.interfaz.chat.sesion import unverified_numbers

    texto = "45 de cada 100 personas frente a 23 de cada 100"
    assert unverified_numbers(texto, ["45 y 23"]) == []
    assert unverified_numbers("hubo 250 casos", ["45 y 23"]) == ["250"]  # una cifra grande sin respaldo sí se marca
