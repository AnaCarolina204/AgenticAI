"""Casos de estudio del agente de contexto: cada carpeta de `datasets/casos_de_prueba/` documenta su resultado esperado.

Se ejecutan con el análisis determinista (sin LLM) y recuperación léxica local, así que son reproducibles. Los datos
sintéticos solo sirven para que las columnas declaradas existan.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from auditoria_etica.grafo.construir_grafo import build_context_graph
from auditoria_etica.capa1_contexto.conocimiento.recuperador import corpus

CASES_DIR = Path(__file__).resolve().parents[3] / "datos" / "conjuntos" / "casos_de_prueba"
CASES = sorted(p.name for p in CASES_DIR.iterdir() if p.is_dir()) if CASES_DIR.exists() else []

pytestmark = pytest.mark.skipif(not CASES or not corpus(), reason="faltan los casos de prueba o las normativas en disco")


def _run(case: str, monkeypatch) -> dict:
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("NORMS_RETRIEVER", "tfidf")
    raw = json.loads((CASES_DIR / case / "contexto.json").read_text(encoding="utf-8"))
    metadata = {k: v for k, v in raw.items() if not k.startswith("_")}
    state = build_context_graph().invoke({"dataset_reference": str(CASES_DIR / case / "datos.csv"), "dataset_metadata": metadata})
    assert not state.get("error_log"), state.get("error_log")
    return state["context_analysis"], raw["_esperado"]


@pytest.mark.parametrize("case", CASES)
def test_case_matches_its_documented_expectation(case, monkeypatch):
    analysis, expected = _run(case, monkeypatch)

    assert analysis["scope_status"] == expected["scope"], expected["por_que"]
    assert analysis["normative_risk_category"] == expected["risk"], expected["por_que"]
    assert analysis["framing_bias_suspected"] == expected["framing_bias"], expected["por_que"]


def test_there_are_in_scope_cases_with_and_without_framing_bias_and_one_out_of_scope():
    assert {"credito_microfinanzas", "seleccion_personal", "admision_becas", "credito_pago_observado", "recomendador_contenido"} <= set(CASES)


def test_the_control_case_is_high_risk_by_use_but_not_flagged_for_framing(monkeypatch):
    analysis, _ = _run("credito_pago_observado", monkeypatch)

    assert analysis["normative_risk_category"] == "HIGH" and analysis["framing_bias_suspected"] is False
