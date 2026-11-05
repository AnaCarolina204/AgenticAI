"""Propuesta de columnas candidatas a Y: solo columnas reales, citas literales del objetivo, citas normativas verificadas."""
import pandas as pd
import pytest

from backend.interfaz.chat.sesion import ChatSession
from backend.esquemas.contexto import NormCitation
from backend.capa1_contexto.conocimiento.recuperador import corpus
from backend.interfaz.variable_objetivo import column_facts, propose_targets
from backend.interfaz.variable_objetivo.proponedor import TargetCandidate, TargetProposal


def _df():
    n = 120
    return pd.DataFrame({
        "customer_id": range(n), "email": [f"p{i}@x.com" for i in range(n)], "constante": ["a"] * n,
        "loan_approved": [1, 0] * (n // 2), "actual_default": [0, 0, 0, 1] * (n // 4), "income": [1000 + 9 * i for i in range(n)],
    })


class FakeLLM:
    def __init__(self, proposal):
        self.proposal, self.sent = proposal, None

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        self.sent = messages
        return self.proposal


OBJECTIVE = "Quiero saber si un cliente va a pagar su préstamo"
GOOD = TargetCandidate(column="actual_default", fit="directa", reason="Registra si hubo incumplimiento.", objective_quote="va a pagar su préstamo",
                       facts_used=["tipo: binaria"], gap_note="")


def test_facts_never_list_values_of_identifying_columns_and_flag_kinds():
    facts = {f["name"]: f for f in column_facts(_df())}

    assert facts["email"]["kind"] == "identificador" and "values" not in facts["email"]
    assert facts["constante"]["kind"] == "constante" and facts["loan_approved"]["kind"] == "binaria" and facts["income"]["kind"] == "numérica"
    assert {v["value"] for v in facts["loan_approved"]["values"]} == {"0", "1"}


def test_a_valid_candidate_passes_and_the_prompt_carries_the_objective_and_the_columns():
    llm = FakeLLM(TargetProposal(candidates=[GOOD]))

    result = propose_targets(_df(), OBJECTIVE, llm=llm, retriever=None)

    assert result["status"] == "modelo" and [c["column"] for c in result["candidates"]] == ["actual_default"] and result["none_fits"] is False
    sent = " ".join(str(m) for m in llm.sent)
    assert OBJECTIVE in sent and "loan_approved" in sent and "p1@x.com" not in sent  # nunca valores de personas


@pytest.mark.parametrize("candidate,why", [
    (TargetCandidate(column="inventada", fit="directa", reason="x", objective_quote="va a pagar"), "no existe"),
    (TargetCandidate(column="email", fit="directa", reason="x", objective_quote="va a pagar"), "identificador"),
    (TargetCandidate(column="constante", fit="directa", reason="x", objective_quote="va a pagar"), "constante"),
    (TargetCandidate(column="loan_approved", fit="aproximada", reason="x", objective_quote="frase que la persona nunca dijo"), "literalmente"),
])
def test_invalid_candidates_are_dropped_with_the_reason(candidate, why):
    result = propose_targets(_df(), OBJECTIVE, llm=FakeLLM(TargetProposal(candidates=[candidate])), retriever=None)

    assert result["candidates"] == [] and why in result["dropped"][0]["why"]
    assert result["none_fits"] is True  # si nada supera la verificación, no se inventa una candidata


def test_no_none_fits_message_when_there_are_valid_candidates():
    result = propose_targets(_df(), OBJECTIVE, llm=FakeLLM(TargetProposal(candidates=[GOOD])), retriever=None)

    assert result["none_fits"] is False and result["none_fits_reason"] == ""


def test_numbers_that_do_not_come_from_the_computed_facts_are_flagged():
    bad = TargetCandidate(column="loan_approved", fit="aproximada", reason="El 87 % de las filas está aprobado.", objective_quote="va a pagar")

    result = propose_targets(_df(), OBJECTIVE, llm=FakeLLM(TargetProposal(candidates=[bad])), retriever=None)

    assert "87 %" in result["candidates"][0]["unverified_numbers"]


def test_none_fits_is_a_legitimate_answer():
    result = propose_targets(_df(), OBJECTIVE, llm=FakeLLM(TargetProposal(none_fits=True, none_fits_reason="Ninguna mide el pago.")), retriever=None)

    assert result["none_fits"] is True and result["none_fits_reason"] == "Ninguna mide el pago." and result["candidates"] == []


def test_without_a_model_only_binary_columns_are_listed_and_it_says_so():
    result = propose_targets(_df(), OBJECTIVE, llm=None)

    assert result["status"] == "sin_modelo" and {c["column"] for c in result["candidates"]} == {"loan_approved", "actual_default"}
    assert all(c["grounding"] == "estructura" and c["objective_quote"] is None for c in result["candidates"])


def test_a_model_failure_degrades_to_the_structural_list_with_the_cause():
    class Boom(FakeLLM):
        def invoke(self, messages):
            raise RuntimeError("RESOURCE_EXHAUSTED 429")

    result = propose_targets(_df(), OBJECTIVE, llm=Boom(None), retriever=None)

    assert result["status"] == "error_modelo" and "cuota" in result["llm_error"] and result["candidates"]


def test_too_short_objective_is_rejected():
    with pytest.raises(ValueError):
        propose_targets(_df(), "pagar", llm=None)


@pytest.mark.skipif(not any(c.standard == "HOYOS_2025" for c in corpus().values()), reason="falta HOYOS_2025.md (documento con derechos de autor, no se redistribuye)")
def test_norm_citations_are_validated_against_the_retrieved_passages(monkeypatch):
    monkeypatch.setenv("NORMS_RETRIEVER", "tfidf")
    from backend.capa1_contexto.conocimiento.recuperador import get_retriever

    real_id = next(c.chunk_id for c in corpus().values() if c.standard == "HOYOS_2025" and "No discriminación" in c.text)
    proposal = TargetProposal(candidates=[GOOD], citations=[NormCitation(chunk_id=f"[{real_id}]", supports="por qué importa la brecha"),
                                                              NormCitation(chunk_id="INVENTADO-1", supports="x")])

    result = propose_targets(_df(), "Quiero saber si un cliente va a pagar su préstamo sin discriminación", llm=FakeLLM(proposal), retriever=get_retriever())

    assert result["rejected_citations"] == ["INVENTADO-1"]
    assert all(c["standard"] in ("HOYOS_2025", "ISO_24027") for c in result["citations"])


def test_chat_path_requires_a_verbatim_quote_of_what_the_person_said(tmp_path):
    path = tmp_path / "d.csv"
    _df().to_csv(path, index=False)
    s = ChatSession(str(path), confirm=lambda f, v: True, llm=FakeLLM(TargetProposal(candidates=[GOOD])))
    s.user_messages.append(OBJECTIVE)

    assert s.suggest_targets("algo que nadie dijo", user_quote="algo que nadie dijo")["ok"] is False
    ok = s.suggest_targets(OBJECTIVE, user_quote="va a pagar su préstamo")

    assert ok["ok"] is True and ok["candidates"][0]["column"] == "actual_default"
