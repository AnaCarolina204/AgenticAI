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
        "dataset_metadata": {"sensitive_attribute": "gender", "rows": 10000, "columns": 24},
    }

    final_state = app.invoke(initial_input)

    return final_state["final_report"]


if __name__ == "__main__":
    report = run_demo_audit()
    print(json.dumps(report, indent=2, ensure_ascii=False))
