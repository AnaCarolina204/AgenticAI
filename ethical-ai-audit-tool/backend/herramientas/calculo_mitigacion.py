"""Cálculo determinista de la reponderación de registros (*reweighing*), sin LLM y sin veredictos.

Es una técnica de PRE-PROCESAMIENTO: no cambia los datos ni entrena un modelo, solo calcula un peso por cada combinación (grupo, resultado)
para usar al entrenar. La describe Bellamy et al. (2018, arXiv:1810.01943, §8.2): «Reweighing (Kamiran & Calders, 2012) generates weights
for the training examples in each (group, label) combination differently to ensure fairness before classification». El artículo original
de Kamiran y Calders no se leyó (ver `nucleo/procedencia.py`).

Peso de la combinación (grupo g, resultado y):  w(g, y) = n_g · n_y / (N · n_gy)
es decir, la frecuencia que habría si grupo y resultado fueran independientes, dividida entre la observada. Con esos pesos, la tasa
ponderada de resultado favorable es la misma en todos los grupos (la global): eso es cierto POR CONSTRUCCIÓN y no dice nada sobre la
equidad del modelo que se entrene después.

Decidir si hace falta mitigar, los textos y el estado del hallazgo lo hace el verificador de `capa2_verificadores/sesgos/mitigacion/`.
"""
from __future__ import annotations

from typing import Any


def reweighing_from_counts(groups: list[dict[str, Any]]) -> dict[str, Any]:
    """Pesos por (grupo, resultado) a partir de los conteos por grupo: cada fila lleva `group`, `n` (registros) y `favorable` (con resultado favorable)."""
    total = sum(int(g["n"]) for g in groups)
    favorable_total = sum(int(g["favorable"]) for g in groups)
    unfavorable_total = total - favorable_total
    rows: list[dict[str, Any]] = []
    sum_w = sum_w2 = 0.0
    equalizable = True
    for g in groups:
        n, n_fav = int(g["n"]), int(g["favorable"])
        n_unf = n - n_fav
        w_fav = n * favorable_total / (total * n_fav) if n_fav else None
        w_unf = n * unfavorable_total / (total * n_unf) if n_unf else None
        for w, cell in ((w_fav, n_fav), (w_unf, n_unf)):
            if w is not None:
                sum_w += w * cell
                sum_w2 += w * w * cell
        achievable = w_fav is not None and w_unf is not None
        equalizable &= achievable
        weighted_rate = (w_fav * n_fav) / (w_fav * n_fav + w_unf * n_unf) if achievable else None
        rows.append({
            "group": g["group"], "n": n, "favorable": n_fav, "rate": n_fav / n if n else 0.0,
            "weight_favorable": w_fav, "weight_unfavorable": w_unf, "weighted_rate": weighted_rate, "usable": bool(g.get("usable", True)),
        })
    weights = [w for r in rows for w in (r["weight_favorable"], r["weight_unfavorable"]) if w is not None]
    effective_n = (sum_w * sum_w) / sum_w2 if sum_w2 else 0.0  # tamaño efectivo de muestra de Kish: qué tanta información conserva la muestra ponderada
    return {
        "n": total, "overall_rate": favorable_total / total if total else 0.0, "groups": rows,
        "min_weight": min(weights) if weights else None, "max_weight": max(weights) if weights else None,
        "effective_n": effective_n, "effective_n_share": effective_n / total if total else 0.0, "equalizable": equalizable,
    }
