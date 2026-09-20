"""Herramientas deterministas de calidad y gobierno de datos."""
from __future__ import annotations

import logging
from typing import Any

from langchain_core.tools import tool

from ..common.data_loading import load_dataset

logger = logging.getLogger(__name__)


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
    recipe = f'''import pandas as pd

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
        "la receta se entrega para revisión y ejecución controlada."
    )
    return {
        "status": "REQUIRES_MITIGATION",
        "violations": failures,
        "executive_summary": summary,
        "code_recipe": recipe,
    }
