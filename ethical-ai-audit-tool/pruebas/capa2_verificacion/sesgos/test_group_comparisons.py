"""Todos los grupos frente a un grupo de referencia: se muestran, no cambian el veredicto, y la referencia la puede declarar quien audita."""
import numpy as np
import pandas as pd

from auditoria_etica.capa2_verificacion.sesgos.disparidad.verificador import check_disparity
from auditoria_etica.capa2_verificacion.sesgos.disparidad_errores.verificador import check_error_disparity


def _three_groups():
    rng = np.random.default_rng(0)
    rows = []
    for group, n, rate in (("A", 400, 0.60), ("B", 400, 0.45), ("C", 400, 0.30), ("D", 10, 0.50)):
        rows += [{"g": group, "y": int(rng.random() < rate)} for _ in range(n)]
    return pd.DataFrame(rows)


def test_without_declaration_every_usable_group_is_compared_with_the_highest_rate_group():
    m = check_disparity(_three_groups(), "y", "g", 1).measurements
    assert m["reference_origin"] == "mayor_tasa" and m["reference_group"] == "A"
    assert {c["group"] for c in m["comparisons"]} == {"B", "C"}  # D tiene menos de 30 casos: no se compara
    assert all(c["ratio_vs_reference"] < 1 for c in m["comparisons"])


def test_a_declared_reference_group_changes_the_comparisons_but_not_the_verdict():
    base = check_disparity(_three_groups(), "y", "g", 1)
    declared = check_disparity(_three_groups(), "y", "g", 1, reference_group="C")
    m = declared.measurements
    assert m["reference_origin"] == "declarado" and m["reference_group"] == "C"
    assert {c["group"]: c["ratio_vs_reference"] > 1 for c in m["comparisons"]} == {"A": True, "B": True}
    assert declared.status == base.status and m["ratio_lowest_over_highest"] == base.measurements["ratio_lowest_over_highest"]


def test_an_unusable_reference_group_is_reported_and_nothing_is_guessed():
    m = check_disparity(_three_groups(), "y", "g", 1, reference_group="D").measurements
    assert m["comparisons"] == [] and m["reference_origin"] == "declarado_no_usable" and "D" in m["note"]


def test_error_rates_are_compared_for_every_group_too():
    rng = np.random.default_rng(1)
    rows = []
    for group, tpr in (("A", 0.8), ("B", 0.6), ("C", 0.4)):
        for _ in range(600):
            truth = int(rng.random() < 0.5)
            rows.append({"g": group, "truth": truth, "dec": int(rng.random() < (tpr if truth else 0.2))})
    df = pd.DataFrame(rows)
    side = check_error_disparity(df, "dec", 1, "truth", 1, "g", reference_group="B").measurements["equal_opportunity"]
    assert side["reference_group"] == "B" and {c["group"] for c in side["comparisons"]} == {"A", "C"}


def test_error_finding_warns_that_different_base_rates_make_equal_error_rates_impossible_for_a_calibrated_decision():
    rng = np.random.default_rng(2)
    rows = []
    for group, prevalence in (("A", 0.55), ("B", 0.40)):
        for _ in range(800):
            truth = int(rng.random() < prevalence)
            rows.append({"g": group, "truth": truth, "dec": int(rng.random() < (0.7 if truth else 0.3))})
    f = check_error_disparity(pd.DataFrame(rows), "dec", 1, "truth", 1, "g")
    assert any("ec. 2.4" in limit for limit in f.limits)
    assert {r["group"]: r["prevalence"] for r in f.measurements["groups"]}["A"] > 0.5 and all(r["ppv"] for r in f.measurements["groups"])


def test_no_warning_when_base_rates_are_similar():
    rng = np.random.default_rng(3)
    rows = [{"g": g, "truth": int(rng.random() < 0.5), "dec": int(rng.random() < 0.5)} for g in "AB" for _ in range(800)]
    assert not any("ec. 2.4" in limit for limit in check_error_disparity(pd.DataFrame(rows), "dec", 1, "truth", 1, "g").limits)


def _counts_df(spec):
    """spec: {grupo: (n, favorables)} -> DataFrame con columnas g, y."""
    rows = []
    for group, (n, k) in spec.items():
        rows += [{"g": group, "y": 1 if i < k else 0} for i in range(n)]
    return pd.DataFrame(rows)


def test_pairwise_flags_use_a_bonferroni_corrected_alpha_while_showing_the_raw_p():
    # B (35 de 100) frente a la referencia A (50 de 100): razón 0,70 y p ≈ 0,032 < 0,05, pero con 5 pares el α corregido es 0,01: no se marca.
    spec = {"A": (100, 50), "B": (100, 35)} | {g: (100, 50) for g in "CDEF"}
    comparisons = {c["group"]: c for c in check_disparity(_counts_df(spec), "y", "g", 1, reference_group="A").measurements["comparisons"]}
    b = comparisons["B"]
    assert b["ratio_vs_reference"] < 0.8 and 0.01 < b["p_value"] < 0.05
    assert b["alpha_corrected"] == 0.01 and b["flagged"] is False
    # con un solo par (dos grupos) el α no se corrige y el mismo caso sí se marca
    only = check_disparity(_counts_df({"A": (100, 50), "B": (100, 35)}), "y", "g", 1, reference_group="A").measurements["comparisons"][0]
    assert only["alpha_corrected"] == 0.05 and only["flagged"] is True


def test_with_more_than_two_groups_an_unreliable_chi_squared_does_not_support_a_finding():
    # Tres grupos de 40 casos con 1, 1 y 10 favorables: celdas esperadas < 5 en más del 20 % de la tabla (Kim, 2017).
    f = check_disparity(_counts_df({"A": (40, 10), "B": (40, 1), "C": (40, 1)}), "y", "g", 1)
    assert f.measurements["test"]["reliable"] is False and f.measurements["test"]["assumptions"]["ok"] is False
    assert f.status.value == "INCONCLUSIVE" and "aproximación chi-cuadrado no es fiable" in f.reason


def test_a_reliable_table_with_more_than_two_groups_still_supports_a_finding():
    f = check_disparity(_counts_df({"A": (400, 240), "B": (400, 120), "C": (400, 200)}), "y", "g", 1)
    assert f.measurements["test"]["reliable"] is True and f.status.value == "SUPPORTED"
