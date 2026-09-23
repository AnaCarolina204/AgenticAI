"""Puente entre la UI de Streamlit (`app.py`) y el grafo de auditoría existente.

Se aísla en un módulo aparte (en vez de inline en `app.py`) para que `app.py`
se mantenga legible como orquestación de widgets -- este módulo no importa
`streamlit`, así que también es reutilizable/testeable fuera de una sesión
de Streamlit.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from config.audit_config import DEFAULT_CONFIG  # noqa: E402
from ethical_audit.graph.build_graph import build_audit_graph  # noqa: E402


def run_audit(dataset_reference: str, dataset_metadata: dict) -> dict:
    """
    Ejecuta el grafo completo (`build_audit_graph().invoke(...)`) sobre
    `dataset_reference` (ruta a un CSV en disco) y devuelve `final_report`.

    No captura excepciones: es responsabilidad del caller (`app.py`)
    envolver esta llamada en un `try/except` para mostrar un error legible
    en la UI en vez de una traza cruda -- este módulo se mantiene delgado y
    fiel al contrato del grafo.
    """
    app = build_audit_graph()
    final_state = app.invoke(
        {
            "dataset_reference": dataset_reference,
            "dataset_metadata": dataset_metadata,
        }
    )
    return final_state["final_report"]


def default_metadata() -> dict:
    """Metadatos de la auditoría de demo, para prellenar el formulario de mapeo de columnas."""
    return DEFAULT_CONFIG.to_dataset_metadata()


def default_dataset_path() -> str:
    return str(REPO_ROOT / DEFAULT_CONFIG.dataset_path)
