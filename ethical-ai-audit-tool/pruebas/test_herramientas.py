"""Las herramientas de cálculo no tienen umbrales propios y dan lo mismo que los verificadores que las usan."""
from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from backend.nucleo.herramientas import calculo_privacidad as priv
from backend.nucleo.herramientas import calculo_sesgos as sesgos


def _module_constants(module) -> list[str]:
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    out = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, (int, float)):
            out += [t.id for t in node.targets if isinstance(t, ast.Name) and t.id.isupper()]
    return out


def test_the_calculation_modules_define_no_numeric_thresholds_of_their_own():
    assert _module_constants(sesgos) == [] and _module_constants(priv) == []


def test_the_thresholds_reach_the_calculation_as_explicit_arguments():
    rows = [{"group": "A", "n": 100, "hits": 80, "rate": 0.8}, {"group": "B", "n": 100, "hits": 40, "rate": 0.4}]
    kw = {"min_group_size": 30, "alpha": 0.05, "ratio_threshold": 0.8, "min_expected_count": 5}
    flagged = sesgos.compare_each_group(rows, "n", "hits", "rate", rows[0], **kw)[0]["flagged"]
    lax = sesgos.compare_each_group(rows, "n", "hits", "rate", rows[0], **{**kw, "ratio_threshold": 0.4})[0]["flagged"]
    assert flagged is True and lax is False  # la razón es 0,5: bajo 0,8 se marca; bajo 0,4 no


def test_favorable_mask_tolerates_spaces_and_float_formatting():
    s = pd.Series(["1", "1.0", " 1 ", "0", "x"])
    assert sesgos.favorable_mask(s, 1).tolist() == [True, True, True, False, False]
    assert sesgos.favorable_mask(pd.Series(["Yes", " Yes", "No"]), "Yes").tolist() == [True, True, False]


def test_fit_logit_recovers_known_coefficients():
    rng = np.random.default_rng(1)
    x = rng.normal(size=20000)
    y = (rng.random(20000) < 1 / (1 + np.exp(-(0.5 + 1.2 * x)))).astype(float)
    beta, cov = sesgos.fit_logit(np.column_stack([np.ones_like(x), x]), y)
    assert beta == pytest.approx([0.5, 1.2], abs=0.08) and cov.shape == (2, 2)


def test_fit_logit_refuses_perfect_separation_instead_of_returning_a_number():
    x = np.concatenate([np.zeros(50), np.ones(50)])
    with pytest.raises(sesgos.ModelError):
        sesgos.fit_logit(np.column_stack([np.ones_like(x), x]), x.copy())


def test_equivalence_class_profile_matches_the_hand_computed_truth():
    df = pd.DataFrame({"a": ["x"] * 1 + ["y"] * 4 + ["z"] * 10})
    p = priv.equivalence_class_profile(df, ["a"], k_threshold=5)
    assert (p["n"], p["k"], p["unique_records"], p["records_in_classes_smaller_than_k"], p["equivalence_classes"]) == (15, 1, 1, 5, 3)
    assert p["max_prosecutor_risk"] == 1.0 and p["average_prosecutor_risk"] == pytest.approx(3 / 15, abs=1e-4)


def test_homogeneity_counts_the_records_whose_class_shares_one_sensitive_value():
    df = pd.DataFrame({"q": ["a"] * 3 + ["b"] * 3, "s": ["u", "u", "u", "u", "v", "w"]})
    sizes = priv.equivalence_class_profile(df, ["q"], 5)["sizes"]
    h = priv.homogeneity_profile(df, ["q"], "s", sizes)
    assert h["uniform_records"] == 3 and h["l_min_distinct_sensitive_values"] == 1


def test_column_redundancy_finds_constants_and_exact_duplicates():
    df = pd.DataFrame({"a": [1, 2, 3], "b": [1, 2, 3], "c": [7, 7, 7], "d": [3, 2, 1]})
    constant, duplicated = priv.column_redundancy(df, ["a", "b", "c", "d"])
    assert constant == ["c"] and duplicated == {"b": "a"}


def test_direct_identifiers_by_name_and_by_email_shape():
    df = pd.DataFrame({"first": ["a"], "last_login": ["x"], "contacto": ["ana@correo.com"], "edad": [3]})
    assert [d["column"] for d in priv.direct_identifier_columns(df)] == ["first", "contacto"]
    assert priv.looks_like_birth_date("fecha_nacimiento") and not priv.looks_like_birth_date("edad")
