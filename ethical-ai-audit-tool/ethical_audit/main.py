"""Punto de entrada de demostración: ejecuta una auditoría end-to-end sobre un dataset de prueba."""
from __future__ import annotations

import json
import logging

try:
    from .graph.build_graph import build_audit_graph
except ImportError:
    from ethical_audit.graph.build_graph import build_audit_graph

try:
    from config.audit_config import DEFAULT_CONFIG
except ImportError:  # pragma: no cover - fallback si el paquete config no está en sys.path
    import os
    import sys

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from config.audit_config import DEFAULT_CONFIG

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

# Rutas y metadatos de la auditoría de demo -- ahora derivados de la única
# fuente de verdad en `config/audit_config.py` (antes se escribían a mano en
# este diccionario).
DATASET_REFERENCE = DEFAULT_CONFIG.dataset_path
DATASET_METADATA = DEFAULT_CONFIG.to_dataset_metadata()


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
