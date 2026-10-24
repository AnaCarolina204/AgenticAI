"""Agente de disparidad de errores: recupera tasas de error plantadas, no inventa y avisa de etiquetas selectivas."""
import pytest

from auditoria_etica.capa2_verificacion.sesgos.disparidad_errores.agente import error_disparity_agent_node
from auditoria_etica.capa2_verificacion.sesgos.disparidad_errores.verificador import check_error_disparity
from auditoria_etica.interfaz.chat.sesion import ChatSession
from auditoria_etica.nucleo.hallazgos import FindingStatus
from auditoria_etica.nucleo.ontologia.estado import AuditState
from herramientas.sesgo_plantado import error_dataset


def _check(df, **kw):
    return check_error_disparity(df, "decision", 1, "real", kw.get("positive", 1), "grupo")


def test_planted_gap_in_true_positive_rate_is_recovered_and_flagged():
    df = error_dataset({"A": 3000, "B": 3000}, tpr={"A": 0.9, "B": 0.6}, fpr={"A": 0.2, "B": 0.2}, seed=1)

    f = _check(df)
    eo = f.measurements["equal_opportunity"]

    assert f.status == FindingStatus.SUPPORTED and eo["flagged"] is True
    assert eo["group_lowest"] == "B" and eo["ratio_lowest_over_highest"] == pytest.approx(0.6 / 0.9, abs=0.03)
    assert f.measurements["false_positive_comparison"]["flagged"] is False  # los falsos positivos se plantaron iguales


def test_equal_error_rates_are_not_supported():
    df = error_dataset({"A": 3000, "B": 3000}, tpr={"A": 0.8, "B": 0.8}, fpr={"A": 0.2, "B": 0.2}, seed=2)

    assert _check(df).status == FindingStatus.NOT_SUPPORTED


def test_ratios_match_fairlearn():
    from fairlearn.metrics import false_positive_rate_ratio, true_positive_rate_ratio

    df = error_dataset({"A": 2500, "B": 2500, "C": 2500}, tpr={"A": 0.9, "B": 0.7, "C": 0.8}, fpr={"A": 0.1, "B": 0.3, "C": 0.2}, seed=3)

    m = _check(df).measurements
    assert m["equal_opportunity"]["ratio_lowest_over_highest"] == pytest.approx(true_positive_rate_ratio(df.real, df.decision, sensitive_features=df.grupo), abs=1e-3)
    assert m["false_positive_comparison"]["ratio_lowest_over_highest"] == pytest.approx(false_positive_rate_ratio(df.real, df.decision, sensitive_features=df.grupo), abs=1e-3)


def test_selective_labels_pattern_is_reported_as_a_limit():
    df = error_dataset({"A": 3000, "B": 3000}, tpr={"A": 0.9, "B": 0.6}, fpr={"A": 0.2, "B": 0.2}, seed=4, hide_truth_when_rejected=0.8)

    f = _check(df)

    assert f.measurements["ground_truth_missing_by_decision"]["no_favorable"] > f.measurements["ground_truth_missing_by_decision"]["favorable"]
    assert any("etiquetas selectivas" in limit for limit in f.limits)


def test_wrong_positive_value_is_inconclusive_and_never_guessed():
    df = error_dataset({"A": 500, "B": 500}, {"A": 0.8, "B": 0.8}, {"A": 0.2, "B": 0.2}, seed=5)

    f = _check(df, positive="si")

    assert f.status == FindingStatus.INCONCLUSIVE and "No se adivina" in f.reason


def test_too_few_cases_per_class_is_inconclusive():
    df = error_dataset({"A": 40, "B": 40}, {"A": 0.9, "B": 0.5}, {"A": 0.2, "B": 0.2}, seed=6)

    assert _check(df).status == FindingStatus.INCONCLUSIVE


def test_same_column_for_decision_and_truth_is_rejected():
    df = error_dataset({"A": 200, "B": 200}, {"A": 0.8, "B": 0.8}, {"A": 0.2, "B": 0.2}, seed=7)

    assert check_error_disparity(df, "decision", 1, "decision", 1, "grupo").status == FindingStatus.INCONCLUSIVE


def _node(tmp_path, metadata, df=None):
    path = tmp_path / "d.csv"
    (df if df is not None else error_dataset({"A": 2000, "B": 2000}, {"A": 0.9, "B": 0.6}, {"A": 0.2, "B": 0.2}, seed=8)).to_csv(path, index=False)
    return error_disparity_agent_node(AuditState(dataset_reference=str(path), dataset_metadata=metadata))["findings"][0]


FULL = {"target_column": "decision", "favorable_outcome": 1, "sensitive_attribute": "grupo", "ground_truth_column": "real", "ground_truth_positive": 1}


def test_the_node_reads_the_declarations(tmp_path):
    out = _node(tmp_path, FULL)

    assert out["agent"] == "ERROR_DISPARITY_AGENT" and out["bias_type"] == "FRAMING" and out["status"] == "SUPPORTED"


def test_without_a_declared_ground_truth_it_says_what_is_missing_instead_of_guessing(tmp_path):
    out = _node(tmp_path, {k: v for k, v in FULL.items() if not k.startswith("ground_truth")})

    assert out["status"] == "INCONCLUSIVE" and "ground_truth_column" in out["reason"] and "ground_truth_positive" in out["reason"]


def _session(tmp_path):
    path = tmp_path / "s.csv"
    error_dataset({"A": 100, "B": 100}, {"A": 0.8, "B": 0.8}, {"A": 0.2, "B": 0.2}, seed=9).to_csv(path, index=False)
    return ChatSession(str(path), confirm=lambda f, v: True)


def test_session_validates_the_ground_truth_declarations(tmp_path):
    s = _session(tmp_path)

    assert not s.declare_direct("ground_truth_positive", "1")["ok"]  # primero la columna
    assert s.declare_direct("target_column", "decision")["ok"]
    assert not s.declare_direct("ground_truth_column", "decision")["ok"]  # no puede ser la decisión
    assert not s.declare_direct("ground_truth_column", "no_existe")["ok"]
    assert s.declare_direct("ground_truth_column", "real")["ok"]
    assert not s.declare_direct("ground_truth_positive", "zzz")["ok"]  # el valor debe existir
    assert s.declare_direct("ground_truth_positive", "1")["ok"]
    assert not s.declare_direct("sensitive_attribute", "real")["ok"]
