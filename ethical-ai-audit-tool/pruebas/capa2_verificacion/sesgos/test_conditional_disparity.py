"""Disparidad condicionada: validada con datos de verdad conocida (efecto mediado, directo o ninguno), sin LLM ni red."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from auditoria_etica.capa2_verificacion.sesgos.condicionada.agente import conditional_disparity_agent_node
from auditoria_etica.capa2_verificacion.sesgos.condicionada.verificador import ALPHA, check_conditional_disparity, fit_logit
from auditoria_etica.nucleo.hallazgos import FindingStatus
from auditoria_etica.nucleo.ontologia.estado import AuditState
from herramientas.sesgo_plantado import conditional_dataset


def _run(mechanism, seed=0, factors=("formacion", "horas"), **kw):
    df, truth = conditional_dataset(mechanism=mechanism, seed=seed, **kw)
    return check_conditional_disparity(df, "resultado", "grupo", 1, list(factors)), truth


def test_a_gap_that_is_fully_mediated_by_a_legitimate_factor_disappears_when_it_is_controlled():
    finding, truth = _run("mediated", seed=1)
    m = finding.measurements

    assert m["unconditional_status"] == "SUPPORTED"  # la brecha marginal existe
    assert finding.status == FindingStatus.NOT_SUPPORTED
    assert m["standardized_rates"]["ratio"] == pytest.approx(1.0, abs=0.06)
    assert m["share_of_gap_explained_by_factors"] > 0.85
    assert "consecuencia de la discriminación" in finding.summary  # la advertencia de variables mediadoras va siempre


def test_a_direct_effect_persists_and_its_size_is_recovered():
    finding, truth = _run("direct", seed=2)
    s = finding.measurements["standardized_rates"]

    assert finding.status == FindingStatus.SUPPORTED
    assert s["ratio"] == pytest.approx(truth["standardized_ratio_B_over_A"], abs=0.05)
    assert s["ratio_ci95"][0] <= truth["standardized_ratio_B_over_A"] <= s["ratio_ci95"][1]
    assert finding.measurements["adjusted"]["odds_ratio_ci95"][1] < 1


def test_without_any_effect_false_alarms_stay_near_alpha():
    runs = 100
    flagged = sum(_run("none", seed=s, n_per_group=800)[0].status == FindingStatus.SUPPORTED for s in range(runs))

    assert flagged / runs <= ALPHA + 0.04


def test_power_a_direct_effect_is_found_in_almost_every_run():
    runs = 60
    found = sum(_run("direct", seed=s, n_per_group=800)[0].status == FindingStatus.SUPPORTED for s in range(runs))

    assert found / runs >= 0.95


def test_the_logit_matches_statsmodels():
    sm = pytest.importorskip("statsmodels.api")
    df, _ = conditional_dataset(mechanism="direct", seed=3, n_per_group=500)
    X = np.column_stack([np.ones(len(df)), (df.grupo == "B").astype(float), df.formacion, df.horas])
    y = df.resultado.to_numpy().astype(float)

    beta, cov = fit_logit(X, y)
    ref = sm.Logit(y, X).fit(disp=0)

    assert beta == pytest.approx(ref.params, abs=1e-6)
    assert np.sqrt(np.diag(cov)) == pytest.approx(ref.bse, abs=1e-6)


def test_categorical_factors_are_used_and_listed():
    finding, _ = _run("direct", seed=4, factors=("formacion", "region"))

    assert finding.measurements["factors_used"] == ["formacion", "region"]


def test_no_declared_factors_is_inconclusive_and_nothing_is_chosen_for_the_auditor():
    finding, _ = _run("direct", factors=())

    assert finding.status == FindingStatus.INCONCLUSIVE and "decisión de quien audita" in finding.reason


def test_undeclared_columns_or_unusable_factors_are_reported_not_ignored():
    df, _ = conditional_dataset(mechanism="direct")

    assert check_conditional_disparity(df, "resultado", "grupo", 1, ["no_existe"]).status == FindingStatus.INCONCLUSIVE
    constant = df.assign(fijo=1)
    result = check_conditional_disparity(constant, "resultado", "grupo", 1, ["fijo", "formacion"])
    assert result.measurements["factors_excluded"] == {"fijo": "sin variación"}


def test_the_target_or_protected_attribute_cannot_be_a_control():
    df, _ = conditional_dataset(mechanism="direct")

    result = check_conditional_disparity(df, "resultado", "grupo", 1, ["grupo", "formacion"])

    assert "grupo" in result.measurements["factors_excluded"] and result.measurements["factors_used"] == ["formacion"]


def test_a_factor_that_predicts_the_outcome_almost_perfectly_is_reported_instead_of_returning_nonsense():
    df, _ = conditional_dataset(mechanism="direct", seed=5)
    df["fuga"] = df.resultado + np.random.default_rng(0).normal(0, 0.001, len(df))  # casi idéntica a Y

    result = check_conditional_disparity(df, "resultado", "grupo", 1, ["fuga"])

    assert result.status == FindingStatus.INCONCLUSIVE and "controlar por Y" in result.reason


def test_too_many_factors_for_the_rows_is_inconclusive():
    df, _ = conditional_dataset(mechanism="direct", n_per_group=50)
    for i in range(12):
        df[f"ruido{i}"] = np.random.default_rng(i).normal(size=len(df))

    result = check_conditional_disparity(df, "resultado", "grupo", 1, ["formacion"] + [f"ruido{i}" for i in range(12)])

    assert result.status == FindingStatus.INCONCLUSIVE and "por coeficiente" in result.reason


def test_missing_numeric_values_are_imputed_and_counted():
    df, _ = conditional_dataset(mechanism="direct", seed=6)
    df.loc[:49, "formacion"] = np.nan

    result = check_conditional_disparity(df, "resultado", "grupo", 1, ["formacion", "horas"])

    assert result.measurements["numeric_values_imputed_with_median"] == {"formacion": 50}


def test_the_node_reads_the_declared_factors_as_a_list_or_a_comma_string(tmp_path):
    df, _ = conditional_dataset(mechanism="direct", seed=7)
    path = tmp_path / "d.csv"
    df.to_csv(path, index=False)
    base = {"target_column": "resultado", "sensitive_attribute": "grupo", "favorable_outcome": 1}

    as_list = conditional_disparity_agent_node(AuditState(dataset_reference=str(path), dataset_metadata={**base, "legitimate_factors": ["formacion", "horas"]}))
    as_text = conditional_disparity_agent_node(AuditState(dataset_reference=str(path), dataset_metadata={**base, "legitimate_factors": "formacion, horas"}))

    assert as_list["findings"][0]["status"] == as_text["findings"][0]["status"] == "SUPPORTED"
    assert as_list["findings"][0]["measurements"]["factors_used"] == ["formacion", "horas"]


def test_the_node_does_not_guess_missing_declarations(tmp_path):
    path = tmp_path / "d.csv"
    conditional_dataset()[0].to_csv(path, index=False)

    out = conditional_disparity_agent_node(AuditState(dataset_reference=str(path), dataset_metadata={"target_column": "resultado"}))

    assert out["findings"][0]["status"] == "INCONCLUSIVE" and "sensitive_attribute" in out["findings"][0]["reason"]


def test_a_rare_level_with_no_favorable_cases_is_grouped_instead_of_breaking_the_model():
    df, _ = conditional_dataset(mechanism="direct", seed=8)
    df["empleo"] = np.random.default_rng(1).choice(["a", "b", "c"], len(df))
    df.loc[:9, "empleo"] = "raro"        # 10 casos...
    df.loc[:9, "resultado"] = 0           # ...y ninguno favorable: separación perfecta si se deja como nivel propio

    result = check_conditional_disparity(df, "resultado", "grupo", 1, ["formacion", "empleo"])

    assert result.status != FindingStatus.INCONCLUSIVE and result.measurements["fit_method"].startswith("Firth")
    assert result.measurements["rare_levels_grouped_as_otros"] == {"empleo": ["raro"]}
    assert any("(otros)" in limit for limit in result.limits)
