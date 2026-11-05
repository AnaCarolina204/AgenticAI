"""Cronómetro de nodos: cuánto tarda cada nodo del grafo, para separar el tiempo del modelo de lenguaje del de los verificadores deterministas.

Se aplica al construir el grafo (no dentro de cada agente), de modo que los agentes siguen sin saber que se les mide y las pruebas que los llaman
directamente no cambian. Los nodos corren en paralelo, así que la SUMA de los tiempos no es el tiempo total de la auditoría (ese es la latencia del dictamen).
"""
from __future__ import annotations

import functools
import time
from typing import Any, Callable

# Nodos cuyo tiempo incluye llamadas al modelo de lenguaje. El resto es cálculo determinista.
LLM_NODES = frozenset({"context_agent"})


def merge_timings(left: dict[str, float], right: dict[str, float]) -> dict[str, float]:
    return {**left, **right}


def timed(name: str, node_fn: Callable[[Any], dict]) -> Callable[[Any], dict]:
    @functools.wraps(node_fn)
    def wrapper(state: Any) -> dict:
        started = time.perf_counter()
        update = node_fn(state) or {}
        return {**update, "node_timings": {name: round(time.perf_counter() - started, 4)}}

    return wrapper


def summarize(timings: dict[str, float]) -> dict[str, Any]:
    """Tiempo por nodo y reparto entre modelo y cálculo determinista (suma de nodos; los nodos corren en paralelo)."""
    model = sum(t for n, t in timings.items() if n in LLM_NODES)
    deterministic = sum(t for n, t in timings.items() if n not in LLM_NODES)
    return {
        "per_node": dict(sorted(timings.items(), key=lambda kv: -kv[1])),
        "model_nodes": sorted(n for n in timings if n in LLM_NODES),
        "model_seconds": round(model, 3), "deterministic_seconds": round(deterministic, 3),
        "note": "Suma de los tiempos de cada nodo. Los nodos corren en paralelo, así que esta suma no es la duración total de la auditoría (esa es la latencia del dictamen). "
                "El tiempo del modelo es el del nodo de la Capa 1, que cae a reglas si el modelo no responde.",
    }
