"""Agente de disparidad: validado con datos sintéticos de verdad conocida (sesgo plantado), sin LLM ni red."""
from __future__ import annotations

import pandas as pd
import pytest

from auditoria_etica.capa2_verificacion.sesgos.disparidad.agente import disparity_agent_node
from auditoria_etica.capa2_verificacion.sesgos.disparidad.verificador import ALPHA, check_disparity
from auditoria_etica.nucleo.hallazgos import FindingStatus
from auditoria_etica.capa1_contexto.conocimiento.recuperador import corpus
from auditoria_etica.nucleo.ontologia.estado import AuditState
from herramientas.sesgo_plantado import disparity_dataset


def _check(df, favorable=1):
    return check_disparity(df, "resultado", "grupo", favorable)


# --- Recupera lo plantado -------------------------------------------------------------------------------------------

def test_a_planted_ratio_of_one_half_is_recovered_and_flagged_as_supported():
    df = disparity_dataset({"A": 1000, "B": 1000}, {"A": 0.6, "B": 0.3}, seed=1)

    finding = _check(df)
    m = finding.measurements

    assert finding.status == FindingStatus.SUPPORTED
    assert (m["group_lowest_rate"], m["group_highest_rate"]) == ("B", "A")
    assert m["ratio_lowest_over_highest"] == pytest.approx(0.5, abs=0.08)
    assert m["ratio_ci95"][0] <= 0.5 <= m["ratio_ci95"][1]  # el intervalo contiene la razón sembrada
    assert "no una prueba de discriminación" in finding.summary


def test_without_planted_disparity_false_alarms_stay_near_alpha():
    """Tasa de error tipo I: con razón sembrada de 1,0 el agente no debe declarar disparidad más que ≈ alfa de las veces."""
    runs = 300
    flagged = sum(
        _check(disparity_dataset({"A": 300, "B": 300}, {"A": 0.4, "B": 0.4}, seed=s)).status == FindingStatus.SUPPORTED
        for s in range(runs)
    )

    assert flagged / runs <= ALPHA + 0.03


def test_power_a_real_gap_is_found_in_almost_every_run():
    runs = 100
    found = sum(
        _check(disparity_dataset({"A": 400, "B": 400}, {"A": 0.6, "B": 0.3}, seed=s)).status == FindingStatus.SUPPORTED
        for s in range(runs)
    )

    assert found / runs >= 0.95


def test_a_small_gap_is_significant_with_huge_samples_but_not_flagged_because_it_is_above_the_convention():
    df = disparity_dataset({"A": 20000, "B": 20000}, {"A": 0.50, "B": 0.45}, seed=3)  # razón 0,9

    finding = _check(df)

    assert finding.status == FindingStatus.NOT_SUPPORTED
    assert "estadísticamente significativa" in finding.summary and "pequeña" in finding.summary


def test_ratio_below_the_threshold_with_few_cases_is_inconclusive_not_supported():
    rows = [("A", 1)] * 20 + [("A", 0)] * 20 + [("B", 1)] * 12 + [("B", 0)] * 28  # razón 0,6; p ≈ 0,068
    df = pd.DataFrame(rows, columns=["grupo", "resultado"])

    finding = _check(df)

    assert finding.status == FindingStatus.INCONCLUSIVE and "azar" in finding.reason


# --- Cuando no se puede, lo dice (nunca rellena ni adivina) -----------------------------------------------------------

def test_groups_with_too_few_cases_are_excluded_and_reported():
    df = disparity_dataset({"A": 500, "B": 500, "C": 10}, {"A": 0.6, "B": 0.3, "C": 0.9}, seed=4)

    finding = _check(df)

    assert finding.status == FindingStatus.SUPPORTED
    assert finding.measurements["groups_excluded_too_small"] == [{"group": "C", "n": 10}]
    assert any("excluyeron" in limit for limit in finding.limits)


def test_only_one_usable_group_is_inconclusive():
    df = disparity_dataset({"A": 500, "B": 5}, {"A": 0.5, "B": 0.5}, seed=5)

    assert _check(df).status == FindingStatus.INCONCLUSIVE


def test_a_favorable_value_that_never_appears_is_inconclusive_instead_of_guessing_another():
    df = disparity_dataset({"A": 100, "B": 100}, {"A": 0.5, "B": 0.5}, seed=6)

    finding = _check(df, favorable="aprobado")

    assert finding.status == FindingStatus.INCONCLUSIVE and "No se adivina" in finding.reason


def test_declared_columns_must_exist():
    df = disparity_dataset({"A": 100, "B": 100}, {"A": 0.5, "B": 0.5})

    assert check_disparity(df, "resultado", "genero", 1).status == FindingStatus.INCONCLUSIVE


def test_value_matching_tolerates_whitespace_and_numeric_formatting():
    base = disparity_dataset({"A": 500, "B": 500}, {"A": 0.6, "B": 0.3}, seed=7)
    texty = base.assign(resultado=base.resultado.map({1: " >50K", 0: " <=50K"}), grupo=" " + base.grupo)

    assert check_disparity(texty, "resultado", "grupo", ">50K").measurements["ratio_lowest_over_highest"] == pytest.approx(
        _check(base).measurements["ratio_lowest_over_highest"]
    )
    assert _check(base.assign(resultado=base.resultado.astype(float)), favorable="1").status == FindingStatus.SUPPORTED


def test_missing_values_are_dropped_and_counted():
    df = disparity_dataset({"A": 500, "B": 500}, {"A": 0.6, "B": 0.3}, seed=8)
    df.loc[:9, "resultado"] = None
    df.loc[10:14, "grupo"] = None

    m = _check(df).measurements

    assert m["rows_dropped_missing_target"] == 10 and m["rows_dropped_missing_sensitive"] == 5 and m["rows_used"] == 985


def test_small_expected_counts_switch_to_fishers_exact_test():
    rows = [("A", 1)] * 3 + [("A", 0)] * 37 + [("B", 1)] * 0 + [("B", 0)] * 40
    finding = _check(pd.DataFrame(rows, columns=["grupo", "resultado"]))

    assert finding.measurements["test"]["name"] == "Fisher exacta"


def test_three_groups_compare_the_lowest_with_the_highest():
    df = disparity_dataset({"A": 600, "B": 600, "C": 600}, {"A": 0.6, "B": 0.45, "C": 0.3}, seed=9)

    finding = _check(df)

    assert (finding.measurements["group_lowest_rate"], finding.measurements["group_highest_rate"]) == ("C", "A")
    assert finding.measurements["test"]["dof"] == 2


def test_ratio_and_difference_match_a_hand_computation_of_the_group_rates():
    df = disparity_dataset({"A": 700, "B": 500, "C": 900}, {"A": 0.6, "B": 0.4, "C": 0.5}, seed=10)
    m = _check(df).measurements

    rates = df.groupby("grupo").resultado.mean()
    assert m["ratio_lowest_over_highest"] == pytest.approx(rates.min() / rates.max(), abs=1e-4)
    assert m["difference_highest_minus_lowest"] == pytest.approx(rates.max() - rates.min(), abs=1e-4)
    assert m["computed_with"].startswith("fairlearn")


# --- El nodo del grafo -----------------------------------------------------------------------------------------------

def _state(tmp_path, metadata, df=None):
    path = tmp_path / "datos.csv"
    (df if df is not None else disparity_dataset({"A": 500, "B": 500}, {"A": 0.6, "B": 0.3}, seed=11)).to_csv(path, index=False)
    return AuditState(dataset_reference=str(path), dataset_metadata=metadata)


def test_the_node_reads_the_declarations_and_appends_one_finding(tmp_path):
    state = _state(tmp_path, {"target_column": "resultado", "sensitive_attribute": "grupo", "favorable_outcome": 1})

    out = disparity_agent_node(state)

    assert len(out["findings"]) == 1
    assert out["findings"][0]["status"] == "SUPPORTED" and out["findings"][0]["context_suspected"] is None


def test_the_node_does_not_guess_missing_declarations(tmp_path):
    out = disparity_agent_node(_state(tmp_path, {"target_column": "resultado", "sensitive_attribute": "grupo"}))

    finding = out["findings"][0]
    assert finding["status"] == "INCONCLUSIVE" and "favorable_outcome" in finding["reason"]


def test_an_unreadable_dataset_is_an_inconclusive_finding_not_a_crash(tmp_path):
    state = AuditState(
        dataset_reference=str(tmp_path / "no_existe.csv"),
        dataset_metadata={"target_column": "y", "sensitive_attribute": "g", "favorable_outcome": 1},
    )

    assert disparity_agent_node(state)["findings"][0]["status"] == "INCONCLUSIVE"


@pytest.mark.skipif(not corpus(), reason="faltan las normativas en disco")
def test_in_the_graph_the_verifier_contrasts_the_context_suspicion_and_runs_even_without_it(tmp_path, monkeypatch):
    from auditoria_etica.grafo.construir_grafo import build_audit_graph

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("NORMS_RETRIEVER", "tfidf")
    metadata = {
        "application_domain": "Crédito", "intended_objective": "Capacidad de pago", "target_column": "resultado",
        "target_description": "Decisión histórica de aprobación del préstamo.", "sensitive_attribute": "grupo", "favorable_outcome": 1,
    }
    result = build_audit_graph().invoke(_state(tmp_path, metadata).model_dump())

    disparity = next(f for f in result["findings"] if f["agent"] == "DISPARITY_AGENT")
    assert result["context_analysis"] is not None
    assert disparity["context_suspected"] is True  # las reglas ven «aprobación» → sospecha histórica
    assert disparity["status"] == "SUPPORTED"

    sin_contexto = build_audit_graph().invoke(
        _state(tmp_path, {"target_column": "resultado", "sensitive_attribute": "grupo", "favorable_outcome": 1}).model_dump()
    )
    assert sin_contexto.get("context_analysis") is None
    assert next(f for f in sin_contexto["findings"] if f["agent"] == "DISPARITY_AGENT")["status"] == "SUPPORTED"


def test_unknown_codes_in_the_protected_attribute_are_not_treated_as_a_group_of_people():
    known = disparity_dataset({"A": 800, "B": 800}, {"A": 0.6, "B": 0.3}, seed=12)
    unknown = disparity_dataset({"Unknown": 300}, {"Unknown": 0.95}, seed=13)  # la «categoría» con más favorables sería la de dato ausente
    df = pd.concat([known, unknown.assign(id_persona=unknown.id_persona + 10_000)], ignore_index=True)

    finding = _check(df)

    assert finding.measurements["group_highest_rate"] == "A" and finding.measurements["rows_dropped_unknown_group"] == 300
    assert all(g["group"] != "Unknown" for g in finding.measurements["groups"])
    assert any("desconocido" in limit for limit in finding.limits)
