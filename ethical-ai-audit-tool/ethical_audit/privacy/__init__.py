"""Verificadores de la dimensión de privacidad: riesgo de reidentificación (k-anonimato) y minimización de datos.

Interfaz pública: cada `check_*` recibe el DataFrame y las columnas declaradas por la persona auditora y devuelve un `Finding`."""
from .minimization import check_minimization
from .reidentification import check_reidentification, direct_identifier_columns

__all__ = ["check_minimization", "check_reidentification", "direct_identifier_columns"]
