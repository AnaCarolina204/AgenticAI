"""Perfilado de datasets: propone las variables de entrada del agente de contexto y describe la estructura del CSV."""
from .perfilador import is_id_column, propose_context
from .resumen import quick_profile

__all__ = ["is_id_column", "propose_context", "quick_profile"]
