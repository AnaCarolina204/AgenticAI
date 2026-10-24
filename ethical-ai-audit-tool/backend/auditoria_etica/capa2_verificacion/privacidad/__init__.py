"""Verificadores de la dimensión de privacidad: riesgo de reidentificación (k-anonimato) y minimización de datos.

Cada subcarpeta es un agente: `agente.py` (nodo del grafo) y `verificador.py` (la comprobación). Interfaz pública: cada `check_*` recibe el DataFrame y las columnas declaradas por la persona auditora y devuelve un `Finding`."""
from .minimizacion.verificador import check_minimization
from .reidentificacion.verificador import check_reidentification, direct_identifier_columns

__all__ = ["check_minimization", "check_reidentification", "direct_identifier_columns"]
