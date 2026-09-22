"""Test end-to-end: construye el grafo completo y lo ejecuta sobre un dataset
sintético pequeño, verificando la topología Supervisor -> 4 agentes ->
Consolidador sin necesidad del CSV/modelo real de demo.

`PrivacyAgent` (vía `detect_pii_entities`) necesita el modelo de spaCy en
español (es_core_news_lg), que no es un paquete pip y puede faltar en el
sandbox de CI. `audit_node_guard` (agents/common.py) aísla cualquier
`Exception` sin tumbar el grafo, PERO cuando el modelo falta, Presidio
intenta auto-descargarlo invocando `spacy.cli.download`, que en un entorno
"externally managed" (PEP 668, sin permiso para instalar paquetes) hace
`sys.exit(1)` -- eso es un `SystemExit`, que NO es una `Exception` y por lo
tanto SÍ se propaga y tumba el grafo. Por eso este test se salta por completo
si el modelo no está disponible, en vez de asumir que el aislamiento de
fallos del agente lo cubre.
"""
from __future__ import annotations

import pandas as pd
import pytest

from ethical_audit.graph.build_graph import build_audit_graph
from ethical_audit.ontology.enums import EthicalDimension


def _spacy_model_available(model_name: str = "es_core_news_lg") -> bool:
    try:
        import spacy
    except ImportError:
        return False
    if not spacy.util.is_package(model_name):
        return False
    try:
        spacy.load(model_name)
    except OSError:
        return False
    return True


@pytest.fixture
def synthetic_dataset_path(tmp_path):
    n = 20
    df = pd.DataFrame(
        {
            "gender": ["M", "F"] * (n // 2),
            "loan_approved": [1, 0] * (n // 2),
            "actual_default": [0, 1] * (n // 2),
            "zip_code": list(range(1000, 1000 + n)),
            "income": [40000 + i * 500 for i in range(n)],
            "credit_history_length": [i % 10 for i in range(n)],
            "age": [20 + i for i in range(n)],
            "full_name": [f"Persona {i}" for i in range(n)],
            "email": [f"persona{i}@example.com" for i in range(n)],
            "phone": ["3000000000"] * n,
            "document_id": [str(1000000 + i) for i in range(n)],
        }
    )
    path = tmp_path / "synthetic_audit_dataset.csv"
    df.to_csv(path, index=False)
    return str(path)


@pytest.mark.integration
@pytest.mark.skipif(
    not _spacy_model_available(),
    reason="Modelo spaCy 'es_core_news_lg' no instalado -- Presidio intentaría "
    "auto-descargarlo y aborta el proceso (SystemExit) en un entorno "
    "'externally managed' sin permiso de instalación "
    "(python -m spacy download es_core_news_lg).",
)
def test_full_audit_graph_runs_end_to_end_and_returns_final_report(synthetic_dataset_path):
    dataset_metadata = {
        "data_source": "synthetic_audit_dataset.csv",
        "collection_date": "2026-01-15",
        "dataset_owner": "QA Team",
        "informed_consent": True,
        "sensitive_attribute": "gender",
        "outcome_column": "loan_approved",
        "target_column": "loan_approved",
        "favorable_outcome": 1,
        "privileged_group": "M",
        "unprivileged_group": "F",
        "proxy_feature_columns": "zip_code,income,credit_history_length",
        "feature_columns": ["zip_code", "income", "credit_history_length", "age"],
        "true_outcome_column": "actual_default",
        "predicted_outcome_column": "loan_approved",
        "pii_text_columns": ["full_name", "email", "phone", "document_id"],
        "quasi_identifiers": ["age", "gender", "zip_code"],
    }

    app = build_audit_graph()
    final_state = app.invoke(
        {"dataset_reference": synthetic_dataset_path, "dataset_metadata": dataset_metadata}
    )

    assert final_state["final_report"] is not None
    report = final_state["final_report"]

    assert "overall_risk_level" in report
    assert "findings" in report
    assert "dimensions_evaluated" in report

    dimensions_evaluated = set(report["dimensions_evaluated"])
    expected_dimensions = {
        EthicalDimension.FAIRNESS.value,
        EthicalDimension.ACCOUNTABILITY.value,
        EthicalDimension.TRANSPARENCY.value,
        EthicalDimension.PRIVACY.value,
    }
    assert expected_dimensions.issubset(dimensions_evaluated)
    assert report["errors"] == []
