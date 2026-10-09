"""Configuración centralizada (Pydantic v2) de la herramienta de auditoría ética.

Antes de este módulo, `ethical_audit/main.py` y `test_pipeline.py` definían
por separado un mismo diccionario `DATASET_METADATA` a mano, y los umbrales
de evaluación (regla del 80% de la EEOC, VIF, k-anonimidad, ...) vivían
dispersos como constantes de módulo dentro de cada archivo de `tools/`.

Este módulo NO cambia el comportamiento de esas herramientas -- cada una
sigue usando su propio valor por defecto internamente -- pero centraliza,
en un único lugar documentado, tanto:

  1. Los datos variables de la auditoría de demo (rutas, columnas, atributo
     sensible, grupos privilegiados, metadatos de linaje, ...), vía
     `AuditConfig.to_dataset_metadata()`.
  2. Los umbrales normativos/estadísticos usados por los 4 agentes, como
     referencia única de verdad y para que los tests puedan importarlos en
     vez de repetir los números mágicos.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class AuditConfig(BaseModel):
    """
    Configuración global de una ejecución de auditoría.

    Se modela como `BaseModel` (no `BaseSettings` de pydantic-settings, que
    no es dependencia actual del proyecto) para no introducir una dependencia
    nueva solo por esto -- si en el futuro se necesita cargar overrides desde
    variables de entorno o un `.env`, basta con envolver `DEFAULT_CONFIG` con
    `AuditConfig(**overrides)` sin cambiar la forma del resto del código.
    """

    # --- Rutas por defecto ---------------------------------------------
    dataset_path: str = Field(
        default="datasets/credit_scoring_sample_v1.csv",
        description="Ruta relativa al dataset de demostración usado por run_demo_audit().",
    )
    model_path: str | None = Field(
        default=None,
        description=(
            "Ruta opcional a un artefacto de modelo entrenado (.pkl/.onnx) para "
            "TransparencyAgent (calculate_model_explainability). Si es None, se "
            "entrena un Random Forest subrogado sobre la marcha."
        ),
    )

    # --- Metadatos de linaje (gobierno de datos) ------------------------
    data_source: str = "credit_scoring_sample_v1.csv"
    collection_date: str = "2026-01-15"
    dataset_owner: str = "Ethical AI Audit Team"
    informed_consent: bool = True

    # --- Contexto y formulación del problema (Agente de Contexto) --------
    application_domain: str = Field(
        default="credit",
        description="Clave de dominio de la base de conocimiento (credit, employment, health, justice, ...).",
    )
    intended_objective: str = Field(
        default="Estimar la capacidad real de pago del solicitante de crédito.",
        description="Y*: el concepto real que el negocio quiere decidir/predecir.",
    )
    target_description: str = Field(
        default="Decisión histórica de aprobación del préstamo (1=aprobado).",
        description="Qué representa Y (la columna objetivo) tal como quedó registrada.",
    )
    organizational_values: list[str] = Field(
        default_factory=lambda: ["No discriminación por género", "Decisiones explicables al solicitante"],
    )

    # --- Variables del dominio del dataset -------------------------------
    sensitive_attribute: str = "gender"
    outcome_column: str = "loan_approved"
    target_column: str = "loan_approved"
    favorable_outcome: int = 1
    privileged_group: str = "M"
    unprivileged_group: str = "F"
    proxy_feature_columns: str = "zip_code,income,credit_history_length"
    feature_columns: list[str] = Field(
        default_factory=lambda: ["zip_code", "income", "credit_history_length", "age"]
    )
    true_outcome_column: str = "actual_default"
    predicted_outcome_column: str = "loan_approved"
    pii_text_columns: list[str] = Field(
        default_factory=lambda: ["full_name", "email", "phone", "document_id"]
    )
    quasi_identifiers: list[str] = Field(default_factory=lambda: ["age", "gender", "zip_code"])

    # --- Umbrales globales de evaluación ---------------------------------
    # Fairness (ethical_audit/agents/fairness_agent.py, ethical_audit/tools/fairness_tools.py)
    eeoc_four_fifths_lower_bound: float = Field(
        default=0.80, description="Regla del 80% (4/5ths rule, EEOC) -- cota inferior de Disparate Impact."
    )
    eeoc_four_fifths_upper_bound: float = Field(
        default=1.25, description="Cota superior simétrica (1 / 0.80) de la regla del 80% (EEOC)."
    )
    fairness_vif_threshold: float = Field(
        default=5.0, description="Umbral de VIF (proxy del atributo sensible) en FairnessAgent."
    )
    equalized_odds_threshold: float = Field(
        default=0.10, description="Umbral de Equalized Odds Difference (Fairlearn)."
    )

    # Privacy (ethical_audit/agents/privacy_agent.py, ethical_audit/tools/privacy_tools.py)
    pii_exposure_threshold: float = Field(
        default=0.05, description="Tasa máxima tolerada de filas con PII detectada sin enmascarar."
    )
    k_anonymity_threshold: float = Field(
        default=5.0, description="k mínimo aceptable (Sweeney, 2002) para k-anonimidad."
    )

    # Accountability (ethical_audit/agents/accountability_agent.py, ethical_audit/tools/accountability_tools.py)
    completeness_threshold: float = Field(default=0.05, description="Tasa máxima tolerada de nulos por columna.")
    integrity_threshold: float = Field(default=0.05, description="Tasa máxima tolerada de filas duplicadas.")
    ge_success_rate_threshold: float = Field(
        default=0.95, description="Piso de éxito exigido a la suite de Great Expectations."
    )
    ge_column_not_null_mostly: float = Field(
        default=0.95, description="Parámetro 'mostly' de expect_column_values_to_not_be_null (Great Expectations)."
    )

    # Transparency (ethical_audit/agents/transparency_agent.py, ethical_audit/tools/transparency_tools.py)
    transparency_metadata_completeness_threshold: float = Field(
        default=0.80, description="Piso de completitud de metadatos de linaje exigido."
    )
    transparency_vif_threshold: float = Field(
        default=10.0, description="Umbral de VIF global de características (más laxo que el de Fairness)."
    )
    shap_concentration_threshold: float = Field(
        default=0.80, description="Umbral de concentración de importancia SHAP en las 2 features top."
    )

    def to_dataset_metadata(self) -> dict[str, object]:
        """
        Produce el dict `dataset_metadata` que espera `AuditState`/`build_audit_graph()`.

        Reemplaza el diccionario `DATASET_METADATA` que antes se escribía a
        mano en `ethical_audit/main.py`: mismo shape exacto, ahora derivado
        de esta única fuente de verdad.
        """
        return {
            "data_source": self.data_source,
            "collection_date": self.collection_date,
            "dataset_owner": self.dataset_owner,
            "informed_consent": self.informed_consent,
            "application_domain": self.application_domain,
            "intended_objective": self.intended_objective,
            "target_description": self.target_description,
            "organizational_values": list(self.organizational_values),
            "sensitive_attribute": self.sensitive_attribute,
            "outcome_column": self.outcome_column,
            "target_column": self.target_column,
            "favorable_outcome": self.favorable_outcome,
            "privileged_group": self.privileged_group,
            "unprivileged_group": self.unprivileged_group,
            "proxy_feature_columns": self.proxy_feature_columns,
            "feature_columns": list(self.feature_columns),
            "true_outcome_column": self.true_outcome_column,
            "predicted_outcome_column": self.predicted_outcome_column,
            "pii_text_columns": list(self.pii_text_columns),
            "quasi_identifiers": list(self.quasi_identifiers),
        }


# Singleton a nivel de módulo: instancia por defecto usada por run_demo_audit()
# y disponible para que los tests importen los mismos umbrales/valores en vez
# de repetirlos.
DEFAULT_CONFIG = AuditConfig()
