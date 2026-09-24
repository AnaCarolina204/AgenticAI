"""Herramientas deterministas de linaje, VIF y explicabilidad XAI."""
from __future__ import annotations

import logging
import os
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
import shap
from langchain_core.tools import tool
from sklearn.ensemble import RandomForestClassifier
from statsmodels.stats.outliers_influence import variance_inflation_factor

from ..common.data_loading import load_dataset

logger = logging.getLogger(__name__)
_REQUIRED_METADATA_FIELDS = ("data_source", "collection_date", "dataset_owner", "informed_consent")
VIF_THRESHOLD = 10.0
SHAP_CONCENTRATION_THRESHOLD = 0.80


@tool
def check_metadata_lineage(metadata: dict) -> dict[str, Any]:
    """
    Valida que `metadata` declare los campos obligatorios de procedencia y
    gobierno del dataset (`_REQUIRED_METADATA_FIELDS`: fuente de datos, fecha
    de recolección, responsable/dueño y consentimiento informado).

    Estos 4 campos no son arbitrarios: son los mínimos exigidos por marcos de
    gobernanza de datos/IA (linaje documental) para poder trazar de dónde
    viene un dataset y bajo qué condiciones legales/éticas fue recolectado --
    sin ellos, ninguna auditoría posterior (fairness, privacy, etc.) puede
    considerarse plenamente responsable, porque no se sabe de dónde salieron
    los datos ni si hubo consentimiento.

    Retorna un dict con: `metric_value` (proporción de campos completos, 0-1),
    `field_status` (dict campo -> bool de si está presente y no vacío),
    `missing_fields`/`alerts` (lista de campos faltantes, usada tanto para
    reportar como para decidir violaciones en la prescripción).
    """
    field_status = {
        field: metadata.get(field) is not None and str(metadata.get(field)).strip() != ""
        for field in _REQUIRED_METADATA_FIELDS
    }
    completed_fields = sum(field_status.values())
    completeness = round(completed_fields / len(_REQUIRED_METADATA_FIELDS), 4)
    missing_fields = [field for field, is_complete in field_status.items() if not is_complete]
    return {
        "metric_name": "metadata_lineage_completeness",
        "metric_value": completeness,
        "required_fields": list(_REQUIRED_METADATA_FIELDS),
        "field_status": field_status,
        "missing_fields": missing_fields,
        "alerts": missing_fields,
        "tool_source": "metadata dictionary validation",
    }


@tool
def calculate_global_vif(dataset_path: str, feature_columns: list) -> dict[str, Any]:
    """
    Calcula el Variance Inflation Factor (VIF) de cada característica
    numérica del modelo contra las demás, y reporta el máximo como
    `metric_value` (a diferencia de `calculate_sensitive_attribute_vif` en
    fairness_tools.py, que mide VIF del atributo sensible en particular,
    aquí se mide colinealidad GLOBAL entre todas las features candidatas a
    entrenar el modelo).

    Si `feature_columns` viene vacío se usan TODAS las columnas del dataset
    como candidatas (permite auditar sin conocer de antemano el esquema
    exacto de features del modelo). Solo se conservan las columnas
    numéricas -- VIF no está definido sobre variables categóricas sin
    codificar. Los infinitos/NaN se imputan con la mediana (y 0.0 si toda
    la columna es NaN) porque `variance_inflation_factor` no tolera valores
    no finitos y descartar filas reduciría la muestra de forma desigual
    entre columnas.

    Si el cálculo de una columna falla (matriz singular u otro error
    numérico de statsmodels), se le asigna VIF=inf en vez de abortar todo el
    cálculo -- una columna problemática no debe impedir evaluar las demás.

    Retorna `metric_value` (VIF máximo entre todas las features), `vif_by_feature`
    (VIF individual de cada una) y `high_vif_features`/`alerts` (las que superan
    `VIF_THRESHOLD=10.0`, usadas por la prescripción).
    """
    df = load_dataset(dataset_path)
    requested_columns = feature_columns or list(df.columns)
    available_columns = [column for column in requested_columns if column in df.columns]
    numeric_columns = [
        column for column in available_columns if pd.api.types.is_numeric_dtype(df[column])
    ]
    if not numeric_columns:
        return {
            "metric_name": "global_vif_max", "metric_value": 0.0,
            "feature_columns": [], "vif_by_feature": {}, "high_vif_features": [],
            "alerts": [], "tool_source": "statsmodels.variance_inflation_factor",
        }

    numeric_df = df[numeric_columns].replace([np.inf, -np.inf], np.nan)
    numeric_df = numeric_df.fillna(numeric_df.median(numeric_only=True)).fillna(0.0)
    vif_by_feature: dict[str, float] = {}
    for index, column in enumerate(numeric_columns):
        try:
            value = float(variance_inflation_factor(numeric_df.to_numpy(), index))
        except (ValueError, np.linalg.LinAlgError):
            value = float("inf")
        vif_by_feature[column] = round(value, 4) if np.isfinite(value) else value

    high_vif_features = [
        {"feature": column, "vif": value}
        for column, value in vif_by_feature.items() if value > VIF_THRESHOLD
    ]
    return {
        "metric_name": "global_vif_max",
        "metric_value": max(vif_by_feature.values(), default=0.0),
        "feature_columns": numeric_columns,
        "vif_by_feature": vif_by_feature,
        "high_vif_features": high_vif_features,
        "alerts": high_vif_features,
        "tool_source": "statsmodels.variance_inflation_factor",
    }


def _mean_absolute_shap_values(shap_values: Any) -> np.ndarray:
    """
    Normaliza el valor de importancia SHAP promedio por feature, sin
    importar la forma en que `shap.TreeExplainer` lo haya devuelto.

    `TreeExplainer.shap_values` no tiene una forma de salida estable entre
    versiones de la librería ni entre tipos de modelo: para clasificadores
    binarios antiguos devuelve una LISTA de arrays (uno por clase), mientras
    que en versiones/modelos más recientes devuelve un único array 3D
    (muestras x features x clases). Sin esta normalización, el código que
    llama tendría que conocer de antemano qué forma esperar según la versión
    instalada de `shap` y el tipo de modelo -- esta función centraliza esa
    lógica de compatibilidad en un único lugar.

    Devuelve un array 1D con la importancia media absoluta por feature
    (promediando sobre muestras y, si aplica, sobre clases).
    """
    if isinstance(shap_values, list):
        return np.mean([np.abs(values).mean(axis=0) for values in shap_values], axis=0)
    values = np.asarray(shap_values)
    if values.ndim == 3:
        return np.abs(values).mean(axis=(0, 2))
    return np.abs(values).mean(axis=0)


@tool
def calculate_model_explainability(
    dataset_path: str, target_column: str, model_path: Optional[str] = None
) -> dict[str, Any]:
    """
    Calcula la importancia SHAP media por feature y reporta qué tan
    concentrada está en las 2 características más importantes.

    Si `model_path` apunta a un modelo real serializado (joblib), se carga y
    se explica ESE modelo -- es la ruta preferida, porque refleja el
    comportamiento real del sistema auditado. Si no hay modelo (caso típico
    en fase Pre-modelo, cuando aún no existe un artefacto entrenado), se
    entrena un Random Forest "subrogado" (surrogate) sobre el mismo dataset
    solo para poder calcular una señal de explicabilidad -- es una
    aproximación, documentada explícitamente vía `model_source` en el
    resultado, para que quien lea el hallazgo sepa si viene de un modelo
    real o de un sustituto.

    Cuando hay modelo real, las features a explicar son las que el propio
    modelo declara en `feature_names_in_` (intersectadas con las columnas
    presentes en el dataset, por si el dataset de auditoría no es
    exactamente el de entrenamiento); sin modelo, se usan todas las columnas
    numéricas del dataset distintas del target. Las filas con inf/NaN se
    descartan (`dropna`) en vez de imputarse, porque aquí sí se dispone de
    todo el dataset para entrenar/explicar y no hay necesidad de preservar
    cada fila como en `calculate_global_vif`.

    Se usa `shap.TreeExplainer` (no `KernelExplainer` u otros) porque tanto
    el Random Forest subrogado como los modelos reales esperables en este
    dominio (árboles/ensambles) son explicables de forma exacta y eficiente
    con el explicador basado en árboles -- evita el costo computacional de
    un explicador model-agnostic.

    `SHAP_CONCENTRATION_THRESHOLD=0.80`: si las 2 features más importantes
    concentran más de 80% de la importancia total, el modelo depende
    excesivamente de pocas variables, lo que reduce su explicabilidad
    práctica de cara a las demás.

    Levanta `ValueError` si la columna target no existe, si no hay features
    numéricas disponibles, o si tras limpiar el dataset no quedan filas
    suficientes o el target no tiene al menos 2 clases (SHAP/entrenamiento
    no tendrían sentido en esos casos) -- se decide fallar explícito en vez
    de devolver un resultado vacío o engañoso.
    """
    df = load_dataset(dataset_path)
    if target_column not in df.columns:
        raise ValueError(f"La columna target '{target_column}' no existe en el dataset.")

    model = joblib.load(model_path) if model_path and os.path.isfile(model_path) else None
    model_source = "joblib" if model is not None else "random_forest_surrogate"
    model_features = list(getattr(model, "feature_names_in_", [])) if model is not None else []
    feature_columns = (
        [column for column in model_features if column in df.columns]
        if model_features else [
            column for column in df.columns
            if column != target_column and pd.api.types.is_numeric_dtype(df[column])
        ]
    )
    if not feature_columns:
        raise ValueError("No hay características numéricas disponibles para explicar el modelo.")

    training_df = df[feature_columns + [target_column]].replace([np.inf, -np.inf], np.nan).dropna()
    if training_df.empty or training_df[target_column].nunique() < 2:
        raise ValueError("El dataset no tiene suficientes filas o clases para entrenar el modelo.")
    X = training_df[feature_columns]
    y = training_df[target_column]
    if model is None:
        model = RandomForestClassifier(n_estimators=100, random_state=42)
        model.fit(X, y)

    shap_values = shap.TreeExplainer(model).shap_values(X)
    mean_absolute_values = _mean_absolute_shap_values(shap_values)
    importance_by_feature = {
        column: round(float(value), 8)
        for column, value in zip(feature_columns, mean_absolute_values)
    }
    ranked_features = sorted(importance_by_feature.items(), key=lambda item: item[1], reverse=True)
    total_importance = sum(importance_by_feature.values())
    top_two = ranked_features[:2]
    top_two_concentration = (
        round(sum(value for _, value in top_two) / total_importance, 4)
        if total_importance > 0 else 0.0
    )
    alerts = []
    if top_two_concentration > SHAP_CONCENTRATION_THRESHOLD:
        alerts.append({
            "rule": "top_two_feature_concentration",
            "value": top_two_concentration,
            "threshold": SHAP_CONCENTRATION_THRESHOLD,
            "top_features": [feature for feature, _ in top_two],
        })
    return {
        "metric_name": "shap_top_two_concentration",
        "metric_value": top_two_concentration,
        "model_source": model_source,
        "feature_columns": feature_columns,
        "mean_absolute_shap": importance_by_feature,
        "top_features": [{"feature": feature, "importance": value} for feature, value in top_two],
        "alerts": alerts,
        "tool_source": "shap.TreeExplainer",
    }


@tool
def generate_transparency_prescription(
    lineage_result: dict, vif_result: dict, explainability_result: dict
) -> dict[str, Any]:
    """
    Motor de PRESCRIPCIÓN determinista: consolida las alertas ya calculadas
    de linaje, VIF global y explicabilidad SHAP en un único diagnóstico, sin
    recalcular ninguna métrica ni tocar el dataset/modelo.

    Si cualquiera de los 3 resultados trae `alerts` no vacío, se marca como
    violación de esa regla; si no hay ninguna violación, el estado es
    "COMPLIANT" y no se genera receta de código (no hay nada que mitigar).
    Si hay al menos una violación, se arma una receta de código de referencia
    (`code_recipe`) que un humano puede adaptar y ejecutar -- nunca se
    ejecuta automáticamente, siguiendo el mismo principio de no-modificación
    automática de datos usado en las demás prescripciones del sistema
    (Fairness, Privacy). La receta cita los estándares normativos aplicables
    (EU AI Act Art. 13, NIST AI RMF Govern/Map) para que la recomendación
    tenga respaldo trazable, no solo criterio técnico interno.
    """
    violations = []
    for rule, result_key, result in (
        ("metadata_lineage", "lineage_result", lineage_result),
        ("global_vif", "vif_result", vif_result),
        ("shap_concentration", "explainability_result", explainability_result),
    ):
        if result.get("alerts"):
            violations.append({"rule": rule, "source": result_key, "details": result["alerts"]})

    if not violations:
        return {
            "status": "COMPLIANT", "violations": [],
            "executive_summary": "No se detectaron déficits relevantes de linaje, colinealidad o explicabilidad.",
            "code_recipe": None,
        }

    recipe = '''# Estándar incumplido: EU AI Act, Art. 13 (Transparency and provision of
# information to users) y NIST AI RMF (funciones Govern/Map -- documentación
# y explicabilidad).
import pandas as pd
import shap
from sklearn.ensemble import RandomForestClassifier
from statsmodels.stats.outliers_influence import variance_inflation_factor

dataset_path = "path/to/dataset.csv"
target_column = "target"
df = pd.read_csv(dataset_path)
feature_columns = [column for column in df.select_dtypes(include="number").columns if column != target_column]
X = df[feature_columns].replace([float("inf"), float("-inf")], pd.NA)
X = X.fillna(X.median()).fillna(0)
y = df[target_column]

# Revisar VIF y retirar o transformar variables con VIF > 10.
vif = pd.DataFrame({"feature": feature_columns, "vif": [
    variance_inflation_factor(X.to_numpy(), i) for i in range(len(feature_columns))
]})

# Entrenar y revisar explicaciones del modelo.
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X, y)
shap_values = shap.TreeExplainer(model).shap_values(X)
'''
    return {
        "status": "REQUIRES_MITIGATION",
        "violations": violations,
        "executive_summary": (
            f"Se detectaron {len(violations)} hallazgo(s) de transparencia. "
            "Revise la documentación de linaje, reduzca la colinealidad y valide la concentración de SHAP. "
            "Estándares de referencia: EU AI Act, Art. 13 (Transparency and provision of "
            "information to users) y NIST AI RMF (funciones Govern/Map -- documentación y "
            "explicabilidad)."
        ),
        "code_recipe": recipe,
    }
