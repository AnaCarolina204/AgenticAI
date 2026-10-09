"""Perfilado de datasets: propone el mapeo de columnas de una auditoría a partir del propio CSV."""
from .profiler import is_id_column, propose_spec

__all__ = ["is_id_column", "propose_spec"]
