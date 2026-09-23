"""Capa Base / Nivel 1: diagnóstico estadístico de calidad de datos (Human-in-the-Loop).

Precede a la auditoría ética de Nivel 2 (fairness, privacidad, accountability,
transparencia): diagnostica y SUGIERE tratamientos de limpieza, pero nunca
ejecuta ni muta el dataset -- la decisión y ejecución quedan siempre en manos
del analista de dominio.
"""
from __future__ import annotations

from .data_cleaning_advisor import ColumnHealthReport, DataCleaningAdvisor

__all__ = ["DataCleaningAdvisor", "ColumnHealthReport"]
