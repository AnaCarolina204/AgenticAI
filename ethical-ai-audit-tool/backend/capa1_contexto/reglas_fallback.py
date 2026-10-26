"""Reglas deterministas que sustituyen al modelo cuando la API falla o no hay clave. No contiene lógica propia: reexporta lo que ya existe.

Es el «piso» del análisis: detección de frases de riesgo en lo declarado, hipótesis de sesgo derivadas de ellas, clasificación del uso por
dominio, y el análisis de base que se entrega cuando el modelo no responde. Nunca decide menos de lo que ese piso encuentra: el modelo solo
puede añadir, no quitar.
"""
from __future__ import annotations

from .analizador import _rule_hypotheses as hipotesis_por_reglas
from .analizador import _rule_matches as coincidencias_por_reglas
from .analizador import build_baseline_analysis as analisis_base
from .analizador import max_risk as riesgo_maximo
from .fundamentacion import build_grounding as fundamentar_con_normas

__all__ = ["hipotesis_por_reglas", "coincidencias_por_reglas", "analisis_base", "riesgo_maximo", "fundamentar_con_normas"]
