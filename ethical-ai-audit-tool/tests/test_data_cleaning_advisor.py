"""Tests deterministas del motor de diagnóstico de calidad de datos (Nivel 1)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ethical_audit.quality.data_cleaning_advisor import DataCleaningAdvisor


@pytest.fixture
def advisor() -> DataCleaningAdvisor:
    return DataCleaningAdvisor()


def test_analyze_does_not_mutate_input_dataframe(advisor):
    df = pd.DataFrame({"edad": [20, 25, None, 30, 400]})
    original = df.copy(deep=True)

    advisor.analyze(df)

    pd.testing.assert_frame_equal(df, original)


def test_symmetric_numeric_column_suggests_mean(advisor):
    rng = np.random.default_rng(42)
    df = pd.DataFrame({"altura_cm": rng.normal(loc=170, scale=5, size=500)})
    df.loc[:9, "altura_cm"] = np.nan  # 2% de nulos -> bajo impacto

    reports = advisor.analyze(df)
    report = reports[0]

    assert abs(report.skewness) < 0.5
    assert report.imputation_suggestion == "MEDIA"


def test_skewed_numeric_column_suggests_median(advisor):
    rng = np.random.default_rng(7)
    df = pd.DataFrame({"salario": rng.lognormal(mean=8.0, sigma=1.2, size=500)})
    df.loc[:29, "salario"] = np.nan  # ~6% de nulos

    reports = advisor.analyze(df)
    report = reports[0]

    assert abs(report.skewness) >= 0.5
    assert report.imputation_suggestion == "MEDIANA"


def test_categorical_column_suggests_mode(advisor):
    df = pd.DataFrame({"ciudad": ["Bogota", "Medellin", None, "Bogota", "Cali"] * 20})

    reports = advisor.analyze(df)
    report = reports[0]

    assert report.imputation_suggestion == "MODA"


def test_high_null_ratio_flags_column_for_removal(advisor):
    df = pd.DataFrame({"campo_raro": [1.0, None, None, None, None, None]})

    reports = advisor.analyze(df)
    report = reports[0]

    assert report.nulls_pct > 0.5
    assert "ELIMINACIÓN" in report.imputation_suggestion


def test_low_null_ratio_does_not_flag_for_removal(advisor):
    df = pd.DataFrame({"campo_estable": list(range(100)) + [None]})  # ~1% nulos

    reports = advisor.analyze(df)
    report = reports[0]

    assert report.nulls_pct < 0.05
    assert report.imputation_suggestion in ("MEDIA", "MEDIANA")


def test_high_cardinality_column_is_not_imputed_as_identifier(advisor):
    df = pd.DataFrame({"email": [f"user{i}@example.com" for i in range(100)]})
    df.loc[0, "email"] = None

    reports = advisor.analyze(df)
    report = reports[0]

    assert "identificador" in report.imputation_suggestion.lower() or "NO IMPUTAR" in report.imputation_suggestion


def test_outliers_are_detected_via_iqr(advisor):
    values = [10.0] * 95 + [500.0] * 5  # 5% de outliers extremos
    df = pd.DataFrame({"monto": values})

    reports = advisor.analyze(df)
    report = reports[0]

    assert report.outliers_iqr_count > 0
    assert report.outlier_suggestion != "N/A"


def test_low_outlier_ratio_suggests_winsorization(advisor):
    rng = np.random.default_rng(1)
    values = list(rng.normal(loc=50, scale=2, size=195)) + [500.0, 510.0, 520.0]
    df = pd.DataFrame({"puntaje": values})

    reports = advisor.analyze(df)
    report = reports[0]

    assert report.outliers_iqr_count > 0
    assert "WINSORIZACIÓN" in report.outlier_suggestion


def test_clean_column_reports_no_suggestions(advisor):
    df = pd.DataFrame({"constante": [5.0] * 50})

    reports = advisor.analyze(df)
    report = reports[0]

    assert report.nulls_pct == 0.0
    assert report.imputation_suggestion == "N/A"


def test_to_health_matrix_has_expected_columns(advisor):
    df = pd.DataFrame({"edad": [20, 30, None, 40], "ciudad": ["A", "B", "B", None]})

    reports = advisor.analyze(df)
    matrix = advisor.to_health_matrix(reports)

    expected_columns = {
        "Columna",
        "Tipo_Dato",
        "Nulos_pct",
        "Asimetria",
        "Outliers_count",
        "Diagnostico",
        "Sugerencia_Imputacion",
        "Sugerencia_Outliers",
    }
    assert expected_columns.issubset(set(matrix.columns))
    assert len(matrix) == len(df.columns)


def test_justification_mentions_column_name(advisor):
    df = pd.DataFrame({"Salario": [1000, 1200, 1100, None, 50000]})

    reports = advisor.analyze(df)
    report = reports[0]

    assert "Salario" in report.justification
