"""Especificación de auditoría: lo que el auditor declara sobre CUALQUIER dataset, validado contra el CSV."""
from .schema import AuditSpec, SpecValidation, validate_spec

__all__ = ["AuditSpec", "SpecValidation", "validate_spec"]
