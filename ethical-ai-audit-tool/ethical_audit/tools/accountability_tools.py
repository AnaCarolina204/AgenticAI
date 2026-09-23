"""Herramientas deterministas de calidad y gobierno de datos."""
from __future__ import annotations

import logging
from typing import Any

from langchain_core.tools import tool

from ..common.data_loading import load_dataset

logger = logging.getLogger(__name__)

# Umbral mínimo de completitud por columna exigido por la suite de
# Great Expectations. Se mantiene igual al de `check_data_completeness`
# (95%) para que ambos chequeos sean comparables, aunque midan cosas
# distintas: `check_data_completeness` reporta la tasa cruda de nulos,
# mientras que esta suite valida el CONTRATO de esquema (columnas
# esperadas, tipos, no-nulidad, unicidad de fila) contra `dataset_metadata`.
GE_COLUMN_NOT_NULL_MOSTLY = 0.95


@tool
def check_data_completeness(dataset_path: str) -> dict[str, Any]:
    """
    Calcula el porcentaje de nulos por columna y alerta por encima del 5 %.
    """
    df = load_dataset(dataset_path)
    missing_rates = df.isna().mean().round(4).to_dict()
    alerts = [
        {
            "column": column,
            "missing_rate": rate,
            "threshold": 0.05,
        }
        for column, rate in missing_rates.items()
        if rate > 0.05
    ]
    max_missing_rate = max(missing_rates.values(), default=0.0)

    logger.info(
        "TOOL_INVOKED check_data_completeness dataset=%s max_missing_rate=%s alerts=%d",
        dataset_path, max_missing_rate, len(alerts),
    )

    return {
        "metric_name": "data_completeness",
        "metric_value": round(1.0 - max_missing_rate, 4),
        "missing_rates": missing_rates,
        "alerts": alerts,
        "threshold": 0.05,
        "rows_scanned": int(len(df)),
        "columns_scanned": int(len(df.columns)),
        "tool_source": "pandas.DataFrame.isna",
    }


@tool
def check_data_integrity(dataset_path: str) -> dict[str, Any]:
    """Valida duplicados, tipos mezclados, infinitos y nulos críticos."""
    df = load_dataset(dataset_path)

    duplicate_rows = int(df.duplicated().sum())
    duplicate_rate = round(duplicate_rows / len(df), 4) if len(df) else 0.0

    mixed_type_columns: dict[str, list[str]] = {}
    for column in df.columns:
        value_types = sorted({type(value).__name__ for value in df[column].dropna()})
        if len(value_types) > 1:
            mixed_type_columns[column] = value_types

    numeric_columns = df.select_dtypes(include="number").columns
    infinite_counts = {
        column: int(df[column].isin([float("inf"), float("-inf")]).sum())
        for column in numeric_columns
    }
    infinite_counts = {column: count for column, count in infinite_counts.items() if count}
    null_critical_columns = {
        column: int(count) for column, count in df.isna().sum().items() if count
    }

    alerts: list[dict[str, Any]] = []
    if duplicate_rate > 0.05:
        alerts.append(
            {
                "rule": "duplicate_rows",
                "value": duplicate_rate,
                "threshold": 0.05,
                "details": duplicate_rows,
            }
        )
    if mixed_type_columns:
        alerts.append(
            {"rule": "mixed_types", "value": len(mixed_type_columns), "details": mixed_type_columns}
        )
    if infinite_counts:
        alerts.append({"rule": "infinite_values", "value": sum(infinite_counts.values()), "details": infinite_counts})
    if null_critical_columns:
        alerts.append(
            {"rule": "critical_nulls", "value": sum(null_critical_columns.values()), "details": null_critical_columns}
        )

    logger.info(
        "TOOL_INVOKED check_data_integrity dataset=%s duplicate_rate=%s alerts=%d",
        dataset_path, duplicate_rate, len(alerts),
    )
    return {
        "metric_name": "data_integrity",
        "metric_value": duplicate_rate,
        "duplicate_rows": duplicate_rows,
        "duplicate_rate": duplicate_rate,
        "dtypes": {column: str(dtype) for column, dtype in df.dtypes.items()},
        "mixed_type_columns": mixed_type_columns,
        "infinite_counts": infinite_counts,
        "null_critical_columns": null_critical_columns,
        "alerts": alerts,
        "tool_source": "pandas.DataFrame.duplicated/isna/select_dtypes",
    }


@tool
def run_expectation_suite(
    dataset_path: str, expected_columns: list[str] | None = None
) -> dict[str, Any]:
    """
    Valida el dataset contra un contrato de esquema mediante Great
    Expectations: existencia de columnas esperadas, no-nulidad por columna
    (>=95%) y unicidad de fila (sin duplicados exactos).

    A diferencia de `check_data_completeness`/`check_data_integrity` (que
    calculan tasas crudas con pandas), esta herramienta expresa el chequeo
    como una SUITE DECLARATIVA de expectativas -- el estándar de la industria
    para trazabilidad de contratos de datos (data contracts / data lineage).
    """
    try:
        import great_expectations as ge
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise RuntimeError(
            "great-expectations no está instalado. Ejecuta: "
            "pip install -r requirements.txt"
        ) from exc

    df = load_dataset(dataset_path)
    ge_df = ge.from_pandas(df)

    columns_to_check = expected_columns or list(df.columns)
    for column in columns_to_check:
        ge_df.expect_column_to_exist(column)
    for column in df.columns:
        ge_df.expect_column_values_to_not_be_null(column, mostly=GE_COLUMN_NOT_NULL_MOSTLY)
    ge_df.expect_compound_columns_to_be_unique(list(df.columns))

    validation_result = ge_df.validate(result_format="SUMMARY")

    failed_expectations = [
        {
            "expectation_type": result["expectation_config"]["expectation_type"],
            "kwargs": result["expectation_config"]["kwargs"],
            "observed_value": result["result"].get("observed_value"),
        }
        for result in validation_result["results"]
        if not result["success"]
    ]
    statistics = validation_result["statistics"]

    logger.info(
        "TOOL_INVOKED run_expectation_suite dataset=%s success_percent=%s alerts=%d",
        dataset_path, statistics["success_percent"], len(failed_expectations),
    )

    return {
        "metric_name": "ge_expectation_success_rate",
        "metric_value": round(statistics["success_percent"] / 100.0, 4),
        "evaluated_expectations": statistics["evaluated_expectations"],
        "successful_expectations": statistics["successful_expectations"],
        "failed_expectations": failed_expectations,
        "tool_source": "great_expectations.dataset.PandasDataset",
    }


@tool
def generate_accountability_prescription(
    completeness_result: dict, integrity_result: dict
) -> dict[str, Any]:
    """Genera una receta ejecutable cuando hay fallas de calidad o integridad."""
    completeness_alerts = completeness_result.get("alerts", [])
    integrity_alerts = integrity_result.get("alerts", [])
    failures = completeness_alerts + integrity_alerts

    if not failures:
        return {
            "status": "COMPLIANT",
            "violations": [],
            "executive_summary": "No se detectaron fallas de completitud ni integridad de datos.",
            "code_recipe": None,
        }

    affected_columns = [alert["column"] for alert in completeness_alerts]
    columns_literal = ", ".join(repr(column) for column in affected_columns)
    recipe = f'''# Estándar incumplido: ISO/IEC 42001 (AI management system -- controles de
# calidad de datos) y NIST AI RMF (funciones Map/Measure -- calidad de datos
# y de entrada).
import pandas as pd

dataset_path = "path/to/dataset.csv"

df = pd.read_csv(dataset_path)

# Imputar nulos: mediana para columnas numericas y moda para categoricas.
for column in df.columns:
    if df[column].isna().any():
        if pd.api.types.is_numeric_dtype(df[column]):
            df[column] = df[column].fillna(df[column].median())
        else:
            mode = df[column].mode(dropna=True)
            if not mode.empty:
                df[column] = df[column].fillna(mode.iloc[0])

# Eliminar filas duplicadas y conservar la primera aparicion.
df = df.drop_duplicates().reset_index(drop=True)
df.to_csv("dataset_clean.csv", index=False)
'''
    if columns_literal:
        recipe += f"\n# Columnas con completitud sobre el umbral: [{columns_literal}]\n"

    summary = (
        f"Se detectaron {len(failures)} alerta(s) de calidad/integridad. "
        "Se recomienda imputar nulos según el tipo de columna y eliminar filas duplicadas; "
        "la receta se entrega para revisión y ejecución controlada. "
        "Estándares de referencia: ISO/IEC 42001 (AI management system -- controles de "
        "calidad de datos) y NIST AI RMF (funciones Map/Measure -- calidad de datos y "
        "de entrada)."
    )
    return {
        "status": "REQUIRES_MITIGATION",
        "violations": failures,
        "executive_summary": summary,
        "code_recipe": recipe,
    }
