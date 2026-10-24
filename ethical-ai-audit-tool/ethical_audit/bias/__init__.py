"""Verificadores de la dimensión de sesgos: disparidad, disparidad condicionada, valores faltantes y disparidad de errores. Cálculo determinista, sin modelo de lenguaje.

Interfaz pública: cada `check_*` recibe el DataFrame y las columnas declaradas por la persona auditora y devuelve un `Finding` (SUPPORTED, NOT_SUPPORTED o INCONCLUSIVE)."""
from .conditional import check_conditional_disparity
from .disparity import check_disparity
from .errors import check_error_disparity
from .missingness import check_missingness

__all__ = ["check_conditional_disparity", "check_disparity", "check_error_disparity", "check_missingness"]
