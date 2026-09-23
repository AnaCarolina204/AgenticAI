"""Tests unitarios (rápidos, sin correr el grafo) de las funciones de cálculo
de métricas usadas por `scripts/evaluate_metrics.py` para el benchmark de la
sustentación (ICA, TCD, Latencia, Precisión/Recall/F1)."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.evaluate_metrics import (
    compute_classification_metrics,
    compute_ica,
    compute_latency_stats,
    compute_tcd,
)


def test_compute_ica_all_matches_gives_one():
    pairs = [("HIGH", "CRITICAL"), ("LOW", "MEDIUM"), ("LOW", "LOW")]
    result = compute_ica(pairs)
    # HIGH/CRITICAL comparten bucket "riesgo detectado"; LOW/MEDIUM comparten
    # bucket "sin riesgo relevante" -- los 3 pares coinciden en su bucket.
    assert result["ica"] == 1.0
    assert result["matches"] == 3
    assert result["total_pairs"] == 3


def test_compute_ica_counts_missing_actual_as_mismatch():
    pairs = [("HIGH", None), ("LOW", "LOW")]
    result = compute_ica(pairs)
    assert result["matches"] == 1
    assert result["total_pairs"] == 2
    assert result["ica"] == 0.5


def test_compute_ica_detects_full_mismatch():
    pairs = [("HIGH", "LOW"), ("LOW", "CRITICAL")]
    result = compute_ica(pairs)
    assert result["ica"] == 0.0


def test_compute_ica_empty_input():
    assert compute_ica([]) == {"ica": None, "total_pairs": 0, "matches": 0}


def test_compute_tcd_averages_per_case_coverage():
    # 3 casos: cobertura 4/4, 3/4 y 4/4 -> promedio (1.0 + 0.75 + 1.0) / 3
    result = compute_tcd([4, 3, 4], total_dimensions=4)
    assert result["tcd"] == round((1.0 + 0.75 + 1.0) / 3, 4)
    assert result["per_case"] == [1.0, 0.75, 1.0]


def test_compute_tcd_empty_input():
    assert compute_tcd([]) == {"tcd": None, "per_case": []}


def test_compute_latency_stats_basic():
    result = compute_latency_stats([1.0, 2.0, 3.0, 4.0, 5.0])
    assert result["mean"] == 3.0
    assert result["median"] == 3.0
    assert result["n"] == 5
    assert result["p95"] is not None


def test_compute_latency_stats_empty_input():
    result = compute_latency_stats([])
    assert result == {"mean": None, "median": None, "p95": None}


def test_compute_classification_metrics_perfect_prediction():
    pairs = [("HIGH", "HIGH"), ("LOW", "LOW"), ("CRITICAL", "HIGH"), ("MEDIUM", "LOW")]
    result = compute_classification_metrics(pairs)
    assert result["precision"] == 1.0
    assert result["recall"] == 1.0
    assert result["f1"] == 1.0
    assert result["n_evaluated"] == 4
    assert result["n_excluded_no_report"] == 0


def test_compute_classification_metrics_excludes_missing_actual():
    pairs = [("HIGH", None), ("LOW", "LOW")]
    result = compute_classification_metrics(pairs)
    assert result["n_excluded_no_report"] == 1
    assert result["n_evaluated"] == 1


def test_compute_classification_metrics_no_evaluable_pairs():
    pairs = [("HIGH", None)]
    result = compute_classification_metrics(pairs)
    assert result["precision"] is None
    assert result["n_evaluated"] == 0
    assert result["n_excluded_no_report"] == 1


def test_compute_classification_metrics_false_positive_hurts_precision():
    # El sistema predice HIGH (riesgo detectado) donde el esperado era LOW:
    # 1 falso positivo -> precisión < 1 sobre las predicciones positivas.
    pairs = [("LOW", "HIGH"), ("HIGH", "HIGH")]
    result = compute_classification_metrics(pairs)
    assert result["precision"] == 0.5
    assert result["recall"] == 1.0
