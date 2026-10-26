"""Cronómetro de nodos: mide sin alterar lo que devuelve el nodo, y separa el tiempo del modelo del determinista."""
from __future__ import annotations

import time

from backend.grafo.cronometro import LLM_NODES, merge_timings, summarize, timed


def test_it_adds_the_timing_and_keeps_what_the_node_returned():
    def node(state):
        time.sleep(0.02)
        return {"findings": [1]}

    out = timed("n", node)(None)
    assert out["findings"] == [1] and out["node_timings"]["n"] >= 0.02


def test_a_node_that_returns_nothing_is_still_timed():
    assert set(timed("vacio", lambda s: None)(None)) == {"node_timings"}


def test_timings_from_parallel_nodes_are_merged_not_overwritten():
    assert merge_timings({"a": 1.0}, {"b": 2.0}) == {"a": 1.0, "b": 2.0}


def test_summary_splits_model_time_from_deterministic_time_and_warns_it_is_not_wall_clock():
    s = summarize({"context_agent": 10.0, "disparity_agent": 0.5, "reidentification_agent": 0.25})
    assert s["model_seconds"] == 10.0 and s["deterministic_seconds"] == 0.75 and s["model_nodes"] == ["context_agent"]
    assert list(s["per_node"])[0] == "context_agent" and "paralelo" in s["note"]
    assert "context_agent" in LLM_NODES


def test_the_whole_graph_records_a_timing_for_every_node(tmp_path, monkeypatch):
    import pandas as pd
    from backend.grafo.construir_grafo import build_audit_graph
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    path = tmp_path / "d.csv"
    pd.DataFrame({"y": [1, 0] * 60, "g": ["a", "b"] * 60}).to_csv(path, index=False)
    state = build_audit_graph().invoke({"dataset_reference": str(path), "dataset_metadata": {}})
    assert {"start_clock", "context_agent", "bias_planner", "reidentification_agent", "root_orchestrator", "governance_reporter"} <= set(state["node_timings"])
    assert all(isinstance(t, float) and t >= 0 for t in state["node_timings"].values())
