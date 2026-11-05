"""Métricas de la evaluación: alcance, sesgo de encuadre, riesgo, consistencia y acuerdo entre personas."""
from __future__ import annotations

from collections import Counter
from typing import Any, Optional


def majority(values: list[Any]) -> tuple[Any, float]:
    """Valor más frecuente y fracción de repeticiones que coinciden con él. Un empate devuelve (None, fracción)."""
    if not values:
        return None, 0.0
    counts = Counter(values).most_common()
    top, n = counts[0]
    if len(counts) > 1 and counts[1][1] == n:
        return None, n / len(values)
    return top, n / len(values)


def binary_report(pairs: list[tuple[bool, Optional[bool]]]) -> dict[str, Any]:
    """`pairs` = (etiqueta humana, predicción). La clase positiva es «hay sesgo de encuadre».
    Una predicción None es «sin respuesta»: no se cuenta como acierto ni como la otra clase."""
    tp = sum(1 for y, p in pairs if y and p is True)
    fn = sum(1 for y, p in pairs if y and p is False)
    tn = sum(1 for y, p in pairs if not y and p is False)
    fp = sum(1 for y, p in pairs if not y and p is True)
    none = sum(1 for _, p in pairs if p is None)
    n = len(pairs)
    div = lambda a, b: round(a / b, 3) if b else None  # noqa: E731
    precision, recall = div(tp, tp + fp), div(tp, tp + fn)
    f1 = round(2 * precision * recall / (precision + recall), 3) if precision and recall else None
    return {
        "n": n, "tp": tp, "fp": fp, "tn": tn, "fn": fn, "sin_respuesta": none,
        "accuracy": div(tp + tn, n), "precision": precision, "recall": recall, "f1": f1,
    }


def cohen_kappa(a: list[Any], b: list[Any]) -> Optional[float]:
    """Acuerdo entre dos personas corregido por azar (kappa de Cohen) para etiquetas categóricas."""
    n = len(a)
    if n == 0 or n != len(b):
        return None
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    if expected == 1:
        return 1.0 if observed == 1 else None
    return round((observed - expected) / (1 - expected), 3)
