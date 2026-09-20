"""Punto de entrada de demostración: ejecuta una auditoría end-to-end sobre un dataset de prueba."""
from __future__ import annotations

import json
import logging

try:
    from .graph.build_graph import build_audit_graph
except ImportError:
    from ethical_audit.graph.build_graph import build_audit_graph

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

DATASET_REFERENCE = "datasets/credit_scoring_sample_v1.csv"

DATASET_METADATA = {
    "data_source": "credit_scoring_sample_v1.csv",
    "collection_date": "2026-01-15",
    "dataset_owner": "Ethical AI Audit Team",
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


def run_demo_audit() -> dict:
    """
    Ejecuta el grafo completo sobre el CSV real: Supervisor, cuatro agentes
    especialistas en paralelo y Consolidador.

    El input es un dict plano y NO una instancia de `AuditState`: es
    LangGraph, apoyado en el esquema Pydantic del grafo, quien valida y
    completa los campos por defecto (audit_id, status, timestamps, ...) --
    así el punto de entrada no duplica lógica de validación que ya vive en
    la ontología.
    """
    app = build_audit_graph()

    initial_input = {
        "dataset_reference": DATASET_REFERENCE,
        "dataset_metadata": DATASET_METADATA,
    }

    final_state = app.invoke(initial_input)

    return final_state["final_report"]


if __name__ == "__main__":
    report = run_demo_audit()
    print(json.dumps(report, indent=2, ensure_ascii=False))
