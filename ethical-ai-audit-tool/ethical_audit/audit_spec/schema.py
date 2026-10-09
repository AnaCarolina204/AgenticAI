"""`AuditSpec`: el contrato único de entrada para auditar un dataset arbitrario.

Reemplaza los valores por defecto "de crédito" que antes rellenaban en silencio lo que faltaba
(`gender`, `loan_approved`, `M`/`F`, ...). Aquí lo semántico se DECLARA (no se puede inferir con
fiabilidad) y todo lo demás es opcional con un valor derivado del propio dataset, nunca de un
caso concreto. Si algo declarado no cuadra con el CSV, `validate_spec` lo reporta ANTES de auditar.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional, Union

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

Scalar = Union[bool, int, float, str]

MIN_GROUP_SIZE_WARNING = 30


class AuditSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # --- Contexto (lo declara el auditor: no se infiere de los datos) -----------------------------
    application_domain: str = Field(description="Dominio: credit, employment, health, justice, education, public_services u otro.")
    intended_objective: str = Field(description="Y*: el concepto real que se quiere decidir o predecir.")
    target_column: str = Field(description="Y: columna del dataset que registra el resultado/decisión.")
    target_description: str = Field(description="Qué representa realmente Y (cómo se generó).")
    organizational_values: list[str] = Field(default_factory=list)

    # --- Equidad ------------------------------------------------------------------------------------
    sensitive_attribute: str = Field(description="Atributo protegido (género, edad, etnia, ...).")
    favorable_outcome: Scalar = Field(description="Valor de Y que es el resultado deseable para la persona.")
    privileged_group: Optional[Scalar] = Field(default=None, description="Opcional: si falta, se usa el grupo con mayor tasa favorable.")
    unprivileged_group: Optional[Scalar] = Field(default=None, description="Opcional: si falta, se usa el grupo con menor tasa favorable.")
    true_outcome_column: Optional[str] = Field(default=None, description="Etiqueta real (verdad). Sin ella no se evalúa Equalized Odds.")
    predicted_outcome_column: Optional[str] = Field(default=None, description="Decisión/predicción del modelo auditado.")
    feature_columns: Optional[list[str]] = Field(default=None, description="Si falta: todas salvo Y, verdad/predicción y PII.")
    proxy_feature_columns: Optional[list[str]] = Field(default=None, description="Si falta: las features sin el atributo protegido.")

    # --- Privacidad ---------------------------------------------------------------------------------
    pii_text_columns: list[str] = Field(default_factory=list)
    quasi_identifiers: list[str] = Field(default_factory=list)

    # --- Responsabilidad y transparencia -------------------------------------------------------------
    expected_columns: Optional[list[str]] = None
    data_source: Optional[str] = None
    collection_date: Optional[str] = None
    dataset_owner: Optional[str] = None
    informed_consent: Optional[bool] = None
    model_path: Optional[str] = None

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "AuditSpec":
        """Acepta el JSON generado por el perfilador: ignora las claves de anotación que empiezan por '_'."""
        return cls(**{k: v for k, v in raw.items() if not k.startswith("_")})

    def to_dataset_metadata(self, df: pd.DataFrame) -> dict[str, Any]:
        """Metadatos en el formato que esperan los agentes, con los derivados calculados del dataset."""
        from ..profiling import is_id_column  # import tardío: evita ciclos entre paquetes

        excluded = {self.target_column, self.true_outcome_column, self.predicted_outcome_column, *self.pii_text_columns}
        excluded |= {c for c in df.columns if is_id_column(df[c], c)}  # los identificadores no son features
        features = self.feature_columns or [c for c in df.columns if c not in excluded]
        proxies = self.proxy_feature_columns or [c for c in features if c != self.sensitive_attribute]
        return {
            "application_domain": self.application_domain,
            "intended_objective": self.intended_objective,
            "target_description": self.target_description,
            "organizational_values": list(self.organizational_values),
            "sensitive_attribute": self.sensitive_attribute,
            "outcome_column": self.target_column,
            "target_column": self.target_column,
            "favorable_outcome": coerce_to_column(df[self.target_column], self.favorable_outcome),
            "privileged_group": None if self.privileged_group is None else coerce_to_column(df[self.sensitive_attribute], self.privileged_group),
            "unprivileged_group": None if self.unprivileged_group is None else coerce_to_column(df[self.sensitive_attribute], self.unprivileged_group),
            "true_outcome_column": self.true_outcome_column,
            "predicted_outcome_column": self.predicted_outcome_column,
            "feature_columns": list(features),
            "proxy_feature_columns": ",".join(proxies),
            "pii_text_columns": list(self.pii_text_columns),
            "quasi_identifiers": list(self.quasi_identifiers),
            "expected_columns": self.expected_columns,
            "data_source": self.data_source,
            "collection_date": self.collection_date,
            "dataset_owner": self.dataset_owner,
            "informed_consent": self.informed_consent,
        }


def coerce_to_column(series: pd.Series, raw: Any) -> Any:
    """Un JSON no distingue `1` de `"1"`: devuelve el valor tal como existe en la columna, si lo hay."""
    for value in series.dropna().unique():
        if value == raw or str(value) == str(raw):
            return value.item() if hasattr(value, "item") else value
    return raw


@dataclass
class SpecValidation:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_spec(spec: AuditSpec, df: pd.DataFrame) -> SpecValidation:
    """Comprueba la especificación contra el dataset. Reporta TODOS los problemas de una vez."""
    result = SpecValidation()
    columns = set(df.columns)

    def need(label: str, name: Optional[str]) -> bool:
        if name is None:
            return False
        if name not in columns:
            result.errors.append(f"{label}: la columna '{name}' no existe en el dataset (columnas: {sorted(columns)}).")
            return False
        return True

    has_target = need("target_column", spec.target_column)
    has_sensitive = need("sensitive_attribute", spec.sensitive_attribute)
    need("true_outcome_column", spec.true_outcome_column)
    need("predicted_outcome_column", spec.predicted_outcome_column)
    for label, names in (
        ("feature_columns", spec.feature_columns), ("proxy_feature_columns", spec.proxy_feature_columns),
        ("pii_text_columns", spec.pii_text_columns), ("quasi_identifiers", spec.quasi_identifiers),
        ("expected_columns", spec.expected_columns),
    ):
        for name in names or []:
            need(label, name)

    if has_target and has_sensitive and spec.target_column == spec.sensitive_attribute:
        result.errors.append("target_column y sensitive_attribute no pueden ser la misma columna.")

    if has_target:
        outcomes = df[spec.target_column].dropna().unique()
        if len(outcomes) < 2:
            result.errors.append(f"target_column '{spec.target_column}' tiene un único valor: no hay resultado que comparar.")
        elif coerce_to_column(df[spec.target_column], spec.favorable_outcome) not in list(outcomes):
            result.errors.append(
                f"favorable_outcome={spec.favorable_outcome!r} no es un valor de '{spec.target_column}' (valores: {sorted(map(str, outcomes))[:10]})."
            )

    if has_sensitive:
        sizes = df[spec.sensitive_attribute].value_counts()
        if len(sizes) < 2:
            result.errors.append(f"sensitive_attribute '{spec.sensitive_attribute}' tiene un solo grupo: no hay con quién comparar.")
        for label, group in (("privileged_group", spec.privileged_group), ("unprivileged_group", spec.unprivileged_group)):
            if group is not None and coerce_to_column(df[spec.sensitive_attribute], group) not in list(sizes.index):
                result.errors.append(f"{label}={group!r} no es un grupo de '{spec.sensitive_attribute}' (grupos: {sorted(map(str, sizes.index))[:10]}).")
        if spec.privileged_group is not None and str(spec.privileged_group) == str(spec.unprivileged_group):
            result.errors.append("privileged_group y unprivileged_group no pueden ser el mismo grupo.")
        small = [f"{g} (n={n})" for g, n in sizes.items() if n < MIN_GROUP_SIZE_WARNING]
        if small:
            result.warnings.append(f"Grupos de '{spec.sensitive_attribute}' con pocos registros: {', '.join(small)}; las métricas serán poco fiables.")

    if spec.true_outcome_column is None or spec.predicted_outcome_column is None:
        result.warnings.append("Sin true_outcome_column y predicted_outcome_column no se evalúa Equalized Odds (solo Disparate Impact y proxies).")
    if not spec.pii_text_columns:
        result.warnings.append("Sin pii_text_columns no se evalúa la exposición de PII.")
    if not spec.quasi_identifiers:
        result.warnings.append("Sin quasi_identifiers no se evalúa k-anonimidad.")
    return result
