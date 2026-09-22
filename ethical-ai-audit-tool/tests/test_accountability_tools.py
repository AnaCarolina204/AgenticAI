"""Tests deterministas de las herramientas de Accountability.

`run_expectation_suite` depende de `great-expectations`, una dependencia
pesada y opcional en algunos entornos de CI -- por eso el módulo entero se
salta (`pytest.importorskip`) si el paquete no está instalado, en vez de
fallar la suite completa.
"""
from __future__ import annotations

import pandas as pd
import pytest

pytest.importorskip("great_expectations")

from ethical_audit.tools.accountability_tools import (  # noqa: E402
    check_data_completeness,
    check_data_integrity,
    run_expectation_suite,
)


@pytest.fixture
def clean_dataset_path(tmp_path):
    df = pd.DataFrame(
        {
            "gender": ["M", "F", "M", "F"],
            "income": [1000, 2000, 3000, 4000],
            "loan_approved": [1, 0, 1, 0],
        }
    )
    path = tmp_path / "clean.csv"
    df.to_csv(path, index=False)
    return str(path)


@pytest.fixture
def dirty_dataset_path(tmp_path):
    df = pd.DataFrame(
        {
            "gender": ["M", "F", None, "F", "M", "F"],
            "income": [1000, 2000, 3000, None, 5000, 6000],
            "loan_approved": [1, 0, 1, 0, 1, 0],
        }
    )
    # Duplicar una fila para forzar una violación de unicidad.
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    path = tmp_path / "dirty.csv"
    df.to_csv(path, index=False)
    return str(path)


def test_run_expectation_suite_on_clean_dataset_is_fully_compliant(clean_dataset_path):
    result = run_expectation_suite.invoke(
        {"dataset_path": clean_dataset_path, "expected_columns": ["gender", "income", "loan_approved"]}
    )

    assert result["metric_value"] == 1.0
    assert result["failed_expectations"] == []
    assert result["successful_expectations"] == result["evaluated_expectations"]


def test_run_expectation_suite_flags_nulls_and_duplicates(dirty_dataset_path):
    result = run_expectation_suite.invoke({"dataset_path": dirty_dataset_path, "expected_columns": None})

    assert result["metric_value"] < 1.0
    assert result["failed_expectations"]
    failed_types = {item["expectation_type"] for item in result["failed_expectations"]}
    assert "expect_compound_columns_to_be_unique" in failed_types


def test_run_expectation_suite_reports_missing_expected_column(clean_dataset_path):
    result = run_expectation_suite.invoke(
        {"dataset_path": clean_dataset_path, "expected_columns": ["gender", "income", "credit_score"]}
    )

    failed_types = {item["expectation_type"] for item in result["failed_expectations"]}
    assert "expect_column_to_exist" in failed_types


def test_check_data_completeness_matches_expectation_suite_signal(dirty_dataset_path):
    completeness = check_data_completeness.invoke({"dataset_path": dirty_dataset_path})
    ge_result = run_expectation_suite.invoke({"dataset_path": dirty_dataset_path, "expected_columns": None})

    assert completeness["alerts"]
    assert ge_result["metric_value"] < 1.0


def test_check_data_integrity_detects_duplicates(dirty_dataset_path):
    integrity = check_data_integrity.invoke({"dataset_path": dirty_dataset_path})

    assert integrity["duplicate_rows"] >= 1
    assert any(alert["rule"] == "duplicate_rows" for alert in integrity["alerts"]) or integrity[
        "duplicate_rate"
    ] > 0
