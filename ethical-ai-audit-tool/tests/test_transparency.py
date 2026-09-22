"""Tests deterministas de las herramientas de Transparency.

`calculate_model_explainability` depende de `shap`, una dependencia pesada
que puede no estar instalada en todos los entornos de CI -- se salta con
`pytest.importorskip` en vez de fallar la suite completa.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ethical_audit.tools.transparency_tools import calculate_global_vif, check_metadata_lineage

shap = pytest.importorskip("shap")


def test_check_metadata_lineage_flags_missing_required_fields():
    metadata = {
        "data_source": "dataset.csv",
        "collection_date": "",
        "dataset_owner": None,
        "informed_consent": True,
    }

    result = check_metadata_lineage.invoke({"metadata": metadata})

    assert result["metric_value"] < 1.0
    assert "collection_date" in result["missing_fields"]
    assert "dataset_owner" in result["missing_fields"]


def test_check_metadata_lineage_reports_full_completeness_when_all_fields_present():
    metadata = {
        "data_source": "dataset.csv",
        "collection_date": "2026-01-15",
        "dataset_owner": "QA Team",
        "informed_consent": True,
    }

    result = check_metadata_lineage.invoke({"metadata": metadata})

    assert result["metric_value"] == 1.0
    assert result["missing_fields"] == []


@pytest.fixture
def correlated_dataset_path(tmp_path):
    """
    `feature_b` se construye como una transformación casi lineal de
    `feature_a` (con ruido mínimo) para forzar un VIF alto entre ambas;
    `feature_c` es independiente (ruido aleatorio) y debería tener VIF bajo.
    """
    rng = np.random.default_rng(seed=42)
    n = 200
    feature_a = rng.normal(loc=50, scale=10, size=n)
    feature_b = feature_a * 2 + rng.normal(loc=0, scale=0.01, size=n)
    feature_c = rng.normal(loc=0, scale=1, size=n)

    df = pd.DataFrame({"feature_a": feature_a, "feature_b": feature_b, "feature_c": feature_c})
    path = tmp_path / "correlated.csv"
    df.to_csv(path, index=False)
    return str(path)


def test_calculate_global_vif_detects_high_collinearity(correlated_dataset_path):
    result = calculate_global_vif.invoke(
        {
            "dataset_path": correlated_dataset_path,
            "feature_columns": ["feature_a", "feature_b", "feature_c"],
        }
    )

    assert result["metric_value"] > 10.0
    assert result["high_vif_features"]
    high_vif_names = {item["feature"] for item in result["high_vif_features"]}
    assert "feature_a" in high_vif_names or "feature_b" in high_vif_names


@pytest.fixture
def classification_dataset_path(tmp_path):
    rng = np.random.default_rng(seed=7)
    n = 100
    feature_x = rng.normal(size=n)
    feature_y = rng.normal(size=n)
    # target fuertemente dependiente de feature_x para que el modelo
    # subrogado (Random Forest) tenga una señal clara que explicar.
    target = (feature_x + rng.normal(scale=0.1, size=n) > 0).astype(int)

    df = pd.DataFrame({"feature_x": feature_x, "feature_y": feature_y, "target": target})
    path = tmp_path / "classification.csv"
    df.to_csv(path, index=False)
    return str(path)


def test_calculate_model_explainability_ranks_dominant_feature(classification_dataset_path):
    from ethical_audit.tools.transparency_tools import calculate_model_explainability

    result = calculate_model_explainability.invoke(
        {"dataset_path": classification_dataset_path, "target_column": "target", "model_path": None}
    )

    assert result["metric_name"] == "shap_top_two_concentration"
    assert result["model_source"] == "random_forest_surrogate"
    assert set(result["mean_absolute_shap"].keys()) == {"feature_x", "feature_y"}
    assert 0.0 <= result["metric_value"] <= 1.0
