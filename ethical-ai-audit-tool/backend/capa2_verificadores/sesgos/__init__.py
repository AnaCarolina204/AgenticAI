"""Verificadores de la dimensión de sesgos: disparidad, disparidad condicionada, valores faltantes y disparidad de errores, y su orquestador. Cálculo determinista, sin modelo de lenguaje.

Cada subcarpeta es un agente: `agente.py` (nodo del grafo) y `verificador.py` (la comprobación). Interfaz pública: cada `check_*` recibe el DataFrame y las columnas declaradas por la persona auditora y devuelve un `Finding`."""
from .condicionada.verificador import check_conditional_disparity
from .disparidad_tasas.verificador import check_disparity
from .disparidad_errores.verificador import check_error_disparity
from .faltantes.verificador import check_missingness

__all__ = ["check_conditional_disparity", "check_disparity", "check_error_disparity", "check_missingness"]
