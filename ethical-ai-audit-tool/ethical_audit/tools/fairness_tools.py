"""Herramientas deterministas (Tool / Function Calling) para la dimensión Fairness.

Capa: Métricas Deterministas / Auditoría Cuantitativa -- pandas, scipy,
statsmodels y Fairlearn calculan métricas matemáticas exactas (sin
aleatoriedad) sobre el dataset real, reemplazando la simulación por hash
usada en el PoC inicial.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

import pandas as pd
from fairlearn.metrics import equalized_odds_difference
from langchain_core.tools import tool
from scipy.stats import chi2_contingency
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tools import add_constant

from ..common.data_loading import load_dataset

logger = logging.getLogger(__name__)


def resolve_comparison_groups(
    df: pd.DataFrame,
    sensitive_attribute: str,
    outcome_column: str,
    favorable_outcome: Any,
    privileged_group: Any = None,
    unprivileged_group: Any = None,
) -> dict[str, Any]:
    """
    Resuelve qué par de grupos compara el Disparate Impact, SIN exigir que el auditor los declare.

    Práctica de la regla del 80% (EEOC): cada grupo se compara contra el de MAYOR tasa de resultado
    favorable. Si no se declaran, se toma el par más desfavorable: referencia = grupo de mayor tasa,
    desprotegido = grupo de menor tasa. Sirve para atributos con 2 o más grupos. Lo declarado por el
    auditor tiene prioridad; si solo declara uno, el otro se completa con ese mismo criterio.
    Devuelve también las tasas de TODOS los grupos para que el hallazgo las muestre.
    """
    rates = (df[outcome_column] == favorable_outcome).groupby(df[sensitive_attribute]).mean().sort_values(ascending=False)
    if len(rates) < 2:
        raise ValueError(f"'{sensitive_attribute}' tiene un solo grupo: no hay con quién comparar.")
    auto = privileged_group is None or unprivileged_group is None
    if privileged_group is None:
        pool = rates if unprivileged_group is None else rates.drop(index=unprivileged_group)
        privileged_group = pool.index[0]
    if unprivileged_group is None:
        unprivileged_group = rates.drop(index=privileged_group).index[-1]
    return {
        "privileged_group": privileged_group,
        "unprivileged_group": unprivileged_group,
        "auto_resolved": auto,
        "rates_by_group": {str(g): round(float(r), 4) for g, r in rates.items()},
    }


@tool
def calculate_disparate_impact_ratio(
    dataset_reference: str,
    sensitive_attribute: str,
    outcome_column: str,
    privileged_group: str,
    unprivileged_group: str,
    favorable_outcome: int = 1,
) -> dict[str, Any]:
    """
    Calcula el Disparate Impact Ratio con la fórmula estándar de la EEOC:

        DI = P(resultado favorable | grupo DESPROTEGIDO)
             / P(resultado favorable | grupo PRIVILEGIADO)

    Una razón min/max entre subgrupos queda acotada a [0, 1] y es incapaz de
    detectar discriminación INVERSA (el grupo desprotegido favorecido
    desproporcionadamente MÁS que el privilegiado, DI > 1). La fórmula EEOC
    es direccional a propósito -- por eso exige que el llamador declare
    explícitamente cuál subgrupo es cada rol; sin esa dirección, "impacto
    adverso" no está definido.

    Se complementa con una prueba chi-cuadrado de independencia (scipy)
    entre el atributo sensible y el resultado: el ratio mide significancia
    PRÁCTICA (¿la brecha es grande?) y el p-valor mide significancia
    ESTADÍSTICA (¿la brecha es sistemática dado el tamaño de muestra, o
    podría ser azar?).

    `favorable_outcome` es el valor de `outcome_column` que cuenta como
    "resultado deseable" (ej. 1 = préstamo aprobado); sin este parámetro no
    habría forma genérica de saber qué valor de la columna de resultado
    representa el desenlace favorable en un dataset arbitrario.

    Retorna, además de `metric_value` (el DI redondeado a 4 decimales),
    `rate_privileged`/`rate_unprivileged` (tasas de éxito por grupo, para
    poder mostrar de dónde sale el ratio) y `chi2_p_value` (significancia
    estadística de la prueba de independencia).

    Levanta `ValueError` si alguno de los 2 grupos tiene 0 registros: un DI
    calculado con denominador o numerador vacío no sería un dato real, sería
    una división indefinida disfrazada de resultado.
    """
    df = load_dataset(dataset_reference)

    group_column = df[sensitive_attribute]
    outcome_series = df[outcome_column]

    privileged_mask = group_column == privileged_group
    unprivileged_mask = group_column == unprivileged_group

    total_privileged = int(privileged_mask.sum())
    total_unprivileged = int(unprivileged_mask.sum())

    if total_privileged == 0 or total_unprivileged == 0:
        raise ValueError(
            f"'{privileged_group}' y '{unprivileged_group}' deben tener al menos 1 registro cada uno "
            f"en '{sensitive_attribute}' para calcular Disparate Impact."
        )

    privileged_successes = int((outcome_series[privileged_mask] == favorable_outcome).sum())
    unprivileged_successes = int((outcome_series[unprivileged_mask] == favorable_outcome).sum())

    rate_privileged = privileged_successes / total_privileged
    rate_unprivileged = unprivileged_successes / total_unprivileged

    disparate_impact = round(rate_unprivileged / rate_privileged, 4) if rate_privileged > 0 else 0.0

    contingency_table = pd.crosstab(df[sensitive_attribute], df[outcome_column])
    _, p_value, _, _ = chi2_contingency(contingency_table)

    logger.info(
        "TOOL_INVOKED calculate_disparate_impact_ratio dataset=%s attr=%s privileged=%s "
        "unprivileged=%s result=%s p_value=%.4f",
        dataset_reference, sensitive_attribute, privileged_group, unprivileged_group,
        disparate_impact, p_value,
    )

    return {
        "metric_name": "disparate_impact_ratio",
        "metric_value": disparate_impact,
        "sensitive_attribute": sensitive_attribute,
        "outcome_column": outcome_column,
        "privileged_group": privileged_group,
        "unprivileged_group": unprivileged_group,
        "rate_privileged": round(rate_privileged, 4),
        "rate_unprivileged": round(rate_unprivileged, 4),
        "chi2_p_value": round(float(p_value), 6),
        "tool_source": "pandas + scipy.stats.chi2_contingency",
    }


@tool
def calculate_sensitive_attribute_vif(
    dataset_reference: str,
    sensitive_attribute: str,
    feature_columns: str,
) -> dict[str, Any]:
    """
    Calcula el Variance Inflation Factor (VIF, statsmodels) del atributo
    sensible frente al resto de columnas del dataset.

    Un VIF alto indica que el atributo sensible es altamente predecible a
    partir de otras columnas (ej. código postal, historial crediticio) --
    es decir, esas columnas actúan como PROXIES y pueden introducir
    discriminación indirecta aunque el atributo protegido no se use
    directamente en el modelo. Se calcula el VIF de cada categoría dummy
    del atributo sensible y se reporta el máximo como métrica (postura
    conservadora: basta con que una categoría sea altamente proxy-able para
    considerarlo un riesgo).

    `feature_columns` llega como string separado por comas (no como lista)
    porque esta función se invoca vía `.invoke(dict)` de LangChain tools, y
    ese formato simplifica pasar la configuración desde `dataset_metadata`
    (que también la guarda como string) sin serializar/deserializar listas.
    El atributo sensible se codifica con `pd.get_dummies` (una columna
    binaria por categoría, salvo la primera por `drop_first=True`, para
    evitar colinealidad perfecta con la constante) y se añade una columna
    constante (`add_constant`) porque `variance_inflation_factor` de
    statsmodels lo exige para calcular VIF correctamente (sin intercepto,
    el cálculo queda sesgado).

    Retorna `metric_value` (VIF máximo entre las categorías dummy del
    atributo sensible) y `vif_by_category` (VIF individual de cada
    categoría, para que el hallazgo pueda señalar cuál subgrupo concreto es
    más proxy-able).

    Levanta `ValueError` si el atributo sensible no generó ninguna columna
    dummy (ej. si es una columna numérica continua en vez de categórica),
    porque en ese caso no hay "categorías" cuyo VIF calcular.
    """
    df = load_dataset(dataset_reference)
    feature_column_list = [c.strip() for c in feature_columns.split(",")]
    columns = [sensitive_attribute] + feature_column_list

    design_matrix = pd.get_dummies(df[columns], drop_first=True).astype(float)
    design_matrix = add_constant(design_matrix, has_constant="add")

    sensitive_dummy_columns = [
        column for column in design_matrix.columns if column.startswith(f"{sensitive_attribute}_")
    ]
    if not sensitive_dummy_columns:
        raise ValueError(
            f"'{sensitive_attribute}' no generó columnas dummy: verifica que sea una columna categórica."
        )

    vif_by_category = {
        column: round(
            float(variance_inflation_factor(design_matrix.values, design_matrix.columns.get_loc(column))),
            4,
        )
        for column in sensitive_dummy_columns
    }
    metric_value = max(vif_by_category.values())

    logger.info(
        "TOOL_INVOKED calculate_sensitive_attribute_vif dataset=%s attr=%s result=%s",
        dataset_reference, sensitive_attribute, metric_value,
    )

    return {
        "metric_name": "sensitive_attribute_vif",
        "metric_value": metric_value,
        "sensitive_attribute": sensitive_attribute,
        "feature_columns": feature_column_list,
        "vif_by_category": vif_by_category,
        "tool_source": "statsmodels.stats.outliers_influence.variance_inflation_factor",
    }


@tool
def calculate_equalized_odds_difference(
    dataset_reference: str,
    sensitive_attribute: str,
    true_outcome_column: str,
    predicted_outcome_column: str,
) -> dict[str, Any]:
    """
    Calcula la Equalized Odds Difference (Fairlearn): la mayor diferencia,
    entre subgrupos del atributo sensible, de tasa de verdaderos positivos
    (TPR) o de falsos positivos (FPR).

    A diferencia de Disparate Impact (que solo mira la tasa de resultado
    favorable), Equalized Odds exige que el modelo acierte y falle por
    igual en cada subgrupo. Por eso necesita, además del atributo sensible,
    la etiqueta real y la decisión ya registradas como columnas del
    dataset: es una auditoría de decisiones HISTÓRICAS, no requiere cargar
    ni reentrenar un modelo en vivo.

    Retorna `metric_value` (la mayor diferencia de TPR o FPR entre
    subgrupos, redondeada a 4 decimales) junto con los nombres de columna
    usados, para que el hallazgo sea reproducible sin volver a consultar
    `dataset_metadata`.
    """
    df = load_dataset(dataset_reference)

    metric_value = round(
        float(
            equalized_odds_difference(
                y_true=df[true_outcome_column],
                y_pred=df[predicted_outcome_column],
                sensitive_features=df[sensitive_attribute],
            )
        ),
        4,
    )

    logger.info(
        "TOOL_INVOKED calculate_equalized_odds_difference dataset=%s attr=%s result=%s",
        dataset_reference, sensitive_attribute, metric_value,
    )

    return {
        "metric_name": "equalized_odds_difference",
        "metric_value": metric_value,
        "sensitive_attribute": sensitive_attribute,
        "true_outcome_column": true_outcome_column,
        "predicted_outcome_column": predicted_outcome_column,
        "tool_source": "fairlearn.metrics.equalized_odds_difference",
    }


# --- Motor de prescripción determinista (criterio: Reducción de Prejuicios) ---
#
# Nota de corrección técnica: Fairlearn NO implementa "Reweighing" (esa es
# una técnica de AIF360: `aif360.algorithms.preprocessing.Reweighing`, una
# librería distinta). `CorrelationRemover` sí es nativo de Fairlearn y ataca
# el mismo problema (reduce la correlación entre el atributo sensible y el
# resto de features antes de entrenar), así que se usa ese en vez de
# generar un snippet con un import inexistente.
_CORRELATION_REMOVER_RECIPE = """\
# Estándar incumplido: regla EEOC del 80% (four-fifths rule) y
# EU AI Act, Art. 10 (Data and data governance / bias monitoring para
# sistemas de IA de alto riesgo).
from fairlearn.preprocessing import CorrelationRemover

remover = CorrelationRemover(sensitive_feature_ids=["{sensitive_attribute}"])
X_transformed = remover.fit_transform(X_train)  # X_train SIN la columna sensible
"""

# El VIF se calculó de forma agregada (¿puede el CONJUNTO de features
# predecir el atributo sensible?), no columna por columna -- por eso el
# snippet no asume cuál feature individual es la responsable, y recomienda
# aislarla antes de decidir qué excluir.
_VIF_PROXY_EXCLUSION_RECIPE = """\
# Estándar incumplido: EU AI Act, Art. 10 (Data and data governance / bias
# monitoring para sistemas de IA de alto riesgo). El marco de valores de
# IEEE 7000-2021 (elicitación y diseño orientado a valores) es la
# justificación de fondo de por qué un proxy del atributo sensible
# constituye un daño de valor, no solo un problema estadístico.
# VIF alto entre '{sensitive_attribute}' y {proxy_columns} indica que ALGUNA
# de esas columnas actúa como proxy (el cálculo es agregado, no aísla cuál).
# Antes de excluir, identificar la más responsable con una regresión
# columna-por-columna sobre '{sensitive_attribute}', luego desacoplar:
candidate_proxy_columns = {proxy_columns}
X_decoupled = df.drop(columns=candidate_proxy_columns)  # ajustar tras aislar la(s) responsable(s)
"""

_THRESHOLD_OPTIMIZER_RECIPE = """\
# Estándar incumplido: EU AI Act, Art. 10 (Data and data governance / bias
# monitoring para sistemas de IA de alto riesgo).
from fairlearn.postprocessing import ThresholdOptimizer

postprocessor = ThresholdOptimizer(
    estimator=trained_model,
    constraints="equalized_odds",
    predict_method="predict_proba",
)
postprocessor.fit(X_train, y_train, sensitive_features=sensitive_train)
y_pred_fair = postprocessor.predict(X_test, sensitive_features=sensitive_test)
"""


@tool
def generate_fairness_prescription(
    di_result: dict,
    vif_result: dict,
    eo_result: Optional[dict] = None,
) -> dict:
    """
    Motor de prescripción determinista para el criterio "Reducción de
    Prejuicios".

    Principio de diseño: el auditor DIAGNOSTICA y PRESCRIBE, no modifica
    los datos. Esta función no recalcula ninguna métrica ni toca el
    dataset -- solo evalúa los 3 hallazgos ya producidos (Disparate Impact,
    VIF de proxy, Equalized Odds) contra umbrales normativos/estadísticos
    fijos y, si alguno se incumple, adjunta el snippet de mitigación
    correspondiente para que un humano lo revise y ejecute.

    `eo_result` es opcional porque este motor de prescripción puede
    invocarse antes de que exista un hallazgo de Equalized Odds disponible
    (ej. si el dataset no tiene aún etiqueta real/decisión registradas); en
    ese caso simplemente no se evalúa esa regla.

    Retorna `status` ("COMPLIANT" o "REQUIRES_MITIGATION"), `violaciones`
    (lista de dicts con la regla incumplida, el valor medido, el umbral y su
    snippet de código específico), `recomendacion_ejecutiva` (texto para
    humanos, citando los estándares de referencia) y `code_recipe` (la
    concatenación de todos los snippets de mitigación, o None si no hay
    violaciones).
    """
    violaciones: list[dict[str, Any]] = []

    di_value = di_result["metric_value"]
    # Regla del 80% (4/5ths rule, EEOC): fuera de [0.80, 1.25] se considera
    # impacto adverso en cualquiera de los dos sentidos.
    if di_value < 0.80 or di_value > 1.25:
        violaciones.append(
            {
                "regla": "disparate_impact_80_percent_rule",
                "valor_medido": di_value,
                "umbral": "[0.80, 1.25]",
                "code_recipe": _CORRELATION_REMOVER_RECIPE.format(
                    sensitive_attribute=di_result["sensitive_attribute"]
                ),
            }
        )

    vif_value = vif_result["metric_value"]
    if vif_value > 5.0:
        violaciones.append(
            {
                "regla": "sensitive_attribute_vif_proxy",
                "valor_medido": vif_value,
                "umbral": "<= 5.0",
                "code_recipe": _VIF_PROXY_EXCLUSION_RECIPE.format(
                    sensitive_attribute=vif_result["sensitive_attribute"],
                    proxy_columns=vif_result["feature_columns"],
                ),
            }
        )

    if eo_result is not None:
        eo_value = eo_result["metric_value"]
        if eo_value > 0.10:
            violaciones.append(
                {
                    "regla": "equalized_odds_difference",
                    "valor_medido": eo_value,
                    "umbral": "<= 0.10",
                    "code_recipe": _THRESHOLD_OPTIMIZER_RECIPE,
                }
            )

    if not violaciones:
        logger.info("TOOL_INVOKED generate_fairness_prescription status=COMPLIANT")
        return {
            "status": "COMPLIANT",
            "violaciones": [],
            "recomendacion_ejecutiva": (
                "No se detectaron violaciones de Disparate Impact, VIF de proxy ni "
                "Equalized Odds contra los umbrales configurados. No se requiere "
                "mitigación en esta ejecución."
            ),
            "code_recipe": None,
        }

    recomendacion_ejecutiva = (
        f"Se detectaron {len(violaciones)} violación(es) de umbral: "
        f"{[v['regla'] for v in violaciones]}. Se adjunta un snippet de mitigación "
        f"por cada una; el auditor no las aplica -- requieren revisión y ejecución humana. "
        "Estándares de referencia: regla EEOC del 80% (four-fifths rule) y EU AI Act, "
        "Art. 10 (Data and data governance / bias monitoring para sistemas de IA de "
        "alto riesgo); cuando la violación involucra proxies del atributo sensible "
        "(VIF), aplica además el marco de elicitación de valores de IEEE 7000-2021 "
        "como justificación de diseño."
    )
    code_recipe = "\n\n".join(violacion["code_recipe"] for violacion in violaciones)

    logger.info(
        "TOOL_INVOKED generate_fairness_prescription status=REQUIRES_MITIGATION violaciones=%d",
        len(violaciones),
    )

    return {
        "status": "REQUIRES_MITIGATION",
        "violaciones": violaciones,
        "recomendacion_ejecutiva": recomendacion_ejecutiva,
        "code_recipe": code_recipe,
    }
