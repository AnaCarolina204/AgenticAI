"""Punto de entrada de demostración: ejecuta una auditoría end-to-end sobre un dataset de prueba."""
from __future__ import annotations

import json
import logging

from .graph.build_graph import build_audit_graph

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def run_demo_audit() -> dict:
    """
    Ejecuta el grafo completo (Supervisor -> 4 Workers en paralelo ->
    Consolidador) sobre un dataset de referencia simbólica (sin I/O real a
    disco todavía; eso se incorpora en el bloque de Ingesta de Datos).

    El input es un dict plano y NO una instancia de `AuditState`: es
    LangGraph, apoyado en el esquema Pydantic del grafo, quien valida y
    completa los campos por defecto (audit_id, status, timestamps, ...) --
    así el punto de entrada no duplica lógica de validación que ya vive en
    la ontología.
    """
    app = build_audit_graph()

    initial_input = {
        "dataset_reference": "datasets/credit_scoring_sample_v1.csv",
        "dataset_metadata": {
            "sensitive_attribute": "gender",
            # Usados por FairnessAgent (Capa: Métricas Deterministas):
            "outcome_column": "loan_approved",
            "favorable_outcome": 1,
            # Requeridos por la fórmula EEOC de Disparate Impact: en el CSV
            # sintético 'M' tiene mayor tasa de aprobación que 'F'.
            "privileged_group": "M",
            "unprivileged_group": "F",
            "proxy_feature_columns": "zip_code,income,credit_history_length",
            "true_outcome_column": "actual_default",
            "predicted_outcome_column": "loan_approved",
            # Usados por PrivacyAgent (Capa: Métricas Deterministas):
            "pii_text_columns": ["full_name", "email", "phone", "document_id"],
            "quasi_identifiers": ["age", "gender", "zip_code"],
            "rows": 120,
            "columns": 12,
        },
    }

    final_state = app.invoke(initial_input)

    return final_state["final_report"]


if __name__ == "__main__":
    report = run_demo_audit()
    print(json.dumps(report, indent=2, ensure_ascii=False))
