"""Contrato de la entrada de la persona auditora: qué declaraciones existen, de qué tipo es cada una y cómo se normalizan.

Es el vocabulario compartido por la conversación (`interfaz/chat/sesion.py`), la API y el formulario. La validación que necesita los DATOS (¿la columna
existe?, ¿el valor aparece en ella?) y la confirmación por la persona siguen en `ChatSession`: aquí solo está lo que no depende de un dataset.
"""
from __future__ import annotations

from typing import Any, Optional

# Declaraciones que puede registrar la conversación, por tipo de validación.
FREE_TEXT = ("application_domain", "intended_objective", "target_description")  # exigen cita literal de la persona
COLUMN_FIELDS = ("target_column", "sensitive_attribute", "ground_truth_column")
COLUMN_LIST_FIELDS = ("legitimate_factors", "quasi_identifiers", "proxy_feature_columns", "necessary_columns")
OTHER_FIELDS = ("favorable_outcome", "ground_truth_positive", "reference_group", "organizational_values")
# Declaraciones de los módulos opcionales de explicabilidad y gobernanza (ver `nucleo/modulos.py`); todas son opcionales y por chat exigen cita literal.
MODULE_TEXT = ("data_origin", "known_limitations", "accountable_party", "human_oversight")
MODULE_LIST = ("policies", "art10_5_conditions")
MODULE_ENUM = ("audit_scope",)
MODULE_FIELDS = MODULE_TEXT + MODULE_LIST + MODULE_ENUM
# Umbral que fija quien custodia los datos (NIST SP 800-188); si no se declara, rige k = 5.
NUMERIC_FIELDS = ("k_threshold",)
FIELDS = FREE_TEXT + COLUMN_FIELDS + COLUMN_LIST_FIELDS + OTHER_FIELDS + MODULE_FIELDS + NUMERIC_FIELDS
LAYER1_REQUIRED = ("application_domain", "intended_objective", "target_column", "target_description")
MIN_QUOTE_CHARS = 6  # longitud mínima de la cita literal con que la persona respalda una declaración de texto libre
AUDIT_SCOPES = ("interna", "externa")
ART10_5_LETTERS = ("a", "b", "c", "d", "e", "f")


def normalize_text(text: str) -> str:
    """Minúsculas y espacios colapsados: para comprobar que una cita aparece literalmente en lo que la persona escribió."""
    return " ".join(str(text).lower().split())


def as_list(value: Any) -> list[str]:
    """Una lista de textos limpios, venga como lista o como texto separado por comas."""
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    return [v.strip() for v in str(value).split(",") if v.strip()]


def normalize_module_value(field: str, value: Any) -> tuple[Any, Optional[str]]:
    """(valor normalizado, problema). Solo las declaraciones con vocabulario cerrado tienen reglas; el resto pasa tal cual."""
    if field == "audit_scope":
        scope = str(value).strip().lower()
        return (scope, None) if scope in AUDIT_SCOPES else (value, "`audit_scope` debe ser «interna» o «externa».")
    if field == "art10_5_conditions":
        letters = [v.lower().strip(")") for v in value]
        bad = [v for v in letters if v not in ART10_5_LETTERS]
        return (letters, None) if not bad and letters else (value, f"las condiciones del art. 10(5) son a, b, c, d, e y f; no se entiende: {bad or value}.")
    return value, None
