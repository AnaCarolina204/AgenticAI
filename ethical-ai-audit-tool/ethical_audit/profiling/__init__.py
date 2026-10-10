"""Perfilado de datasets: propone las variables de entrada del agente de contexto a partir del CSV."""
from .profiler import is_id_column, propose_context

__all__ = ["is_id_column", "propose_context"]
