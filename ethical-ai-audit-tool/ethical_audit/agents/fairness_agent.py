"""Agente especialista: Equidad (Fairness)."""
from __future__ import annotations

import logging
import math
from typing import Any

from ..common.data_loading import load_dataset
from ..common.risk_classification import classify_risk_level
from ..ontology.enums import AgentRole, EthicalDimension, RiskLevel
from ..ontology.messages import AgentCommunicationMessage, MessageHeader
from ..ontology.state import AuditState
from ..tools.fairness_tools import (
    calculate_disparate_impact_ratio,
    calculate_equalized_odds_difference,
    calculate_sensitive_attribute_vif,
    generate_fairness_prescription,
    resolve_comparison_groups,
)
from .common import audit_node_guard, generate_reasoning_chain, not_evaluated, require_metadata

logger = logging.getLogger(__name__)

# "Regla del 80%" (4/5ths rule, EEOC). La banda es simétrica en escala
# LOGARÍTMICA, no lineal: 1 / 0.80 = 1.25 exactamente, así que DI=0.80
# (adverso) y DI=1.25 (adverso inverso) son igual de graves. Por eso el
# riesgo no se clasifica con `classify_risk_level` directamente sobre el DI
# crudo (esa función asume una relación monótona -- "mientras más alto o
# más bajo, siempre peor" -- y DI no lo es: valores tanto por debajo de 0.80
# como por encima de 1.25 son adversos). Ver `_classify_disparate_impact_risk`.
DISPARATE_IMPACT_LOWER_BOUND = 0.80
DISPARATE_IMPACT_UPPER_BOUND = 1.25

# Umbral clásico de multicolinealidad moderada en literatura estadística
# (VIF > 5 se considera preocupante; > 10, severo). Se usa 5 como umbral
# conservador: basta un indicio moderado de proxy para reportar el riesgo.
VIF_THRESHOLD = 5.0

# Mismo umbral de referencia que Demographic Parity en literatura de
# Fairlearn: por encima de 0.10 (10 p.p.) de diferencia en TPR/FPR entre
# subgrupos se considera indicio de sesgo relevante.
EQUALIZED_ODDS_THRESHOLD = 0.10

# Riesgo del criterio "Reducción de Prejuicios" según cuántas de las 3
# reglas normativas incumple: no usa `classify_risk_level` (esa función es
# para métricas de razón contra un umbral único) porque aquí el insumo es un
# CONTEO de violaciones, no una razón metric_value/threshold.
_PRESCRIPTION_RISK_BY_VIOLATION_COUNT: dict[int, RiskLevel] = {
    0: RiskLevel.LOW,
    1: RiskLevel.MEDIUM,
    2: RiskLevel.HIGH,
}
_PRESCRIPTION_RISK_DEFAULT = RiskLevel.CRITICAL  # 3 violaciones (todas las reglas incumplidas)


def _classify_disparate_impact_risk(disparate_impact: float) -> RiskLevel:
    """
    Clasifica el riesgo de Disparate Impact por su distancia LOGARÍTMICA a
    la paridad perfecta (DI=1.0), en vez de comparar el DI crudo contra un
    único umbral.

    log(DI) es simétrico alrededor de 0 (log(0.80)=-0.223, log(1.25)=+0.223),
    mientras que el DI crudo no lo es -- por eso se reutiliza
    `classify_risk_level` sobre |log(DI)| contra log(1.25) en vez de sobre
    el DI directamente, que trataría DI=1.5625 (adverso inverso) como
    "mejor que el umbral" solo por ser un número más grande.
    """
    if disparate_impact <= 0:
        return RiskLevel.CRITICAL
    log_deviation = abs(math.log(disparate_impact))
    log_upper_bound = math.log(DISPARATE_IMPACT_UPPER_BOUND)
    return classify_risk_level(log_deviation, log_upper_bound, higher_is_worse=True)


@audit_node_guard(AgentRole.FAIRNESS_AGENT)
def fairness_agent_node(state: AuditState) -> dict:
    """
    Evalúa 4 criterios de Fairness: 3 de medición cuantitativa (Equidad,
    Justicia Algorítmica, No Discriminación) más 1 de prescripción
    determinista (Reducción de Prejuicios), que NO recalcula métricas ni
    modifica datos -- solo diagnostica los 3 hallazgos anteriores contra
    umbrales normativos y prescribe una receta de mitigación si aplica.

    Cada criterio se reporta como un `AgentCommunicationMessage`
    independiente: `messages` tiene reducer `operator.add`, así que los 4
    se acumulan en el estado sin pisarse entre sí ni con los mensajes de los
    otros 3 agentes que corren en paralelo en el mismo superstep.
    """
    sensitive_attribute = require_metadata(state.dataset_metadata, "sensitive_attribute")

    di_message, di_result = _evaluate_disparate_impact(state, sensitive_attribute)
    vif_message, vif_result = _evaluate_sensitive_attribute_vif(state, sensitive_attribute)
    notes: list[str] = []
    eo_message = eo_result = None
    if state.dataset_metadata.get("true_outcome_column") and state.dataset_metadata.get("predicted_outcome_column"):
        eo_message, eo_result = _evaluate_equalized_odds(state, sensitive_attribute)
    else:
        notes.append(
            not_evaluated(
                AgentRole.FAIRNESS_AGENT, "equalized_odds_difference",
                "requiere true_outcome_column (verdad) y predicted_outcome_column (decisión del modelo).",
            )
        )
    prescription_message = _evaluate_fairness_prescription(state, di_result, vif_result, eo_result)

    findings = [m for m in (di_message, vif_message, eo_message, prescription_message) if m is not None]

    for message in findings:
        logger.info(
            "FAIRNESS_AGENT: criterio=%s riesgo=%s métrica=%s",
            message.metric_name, message.risk_level.value, message.metric_value,
        )

    update: dict = {"messages": findings, "completed_dimensions": [EthicalDimension.FAIRNESS]}
    if notes:
        update["error_log"] = notes
    return update


def _evaluate_disparate_impact(
    state: AuditState, sensitive_attribute: str
) -> tuple[AgentCommunicationMessage, dict[str, Any]]:
    """
    Criterio: Equidad, medido con el Disparate Impact Ratio (regla del 80%, EEOC).

    Lee de `dataset_metadata` (con defaults pensados para el dataset de
    ejemplo del proyecto) qué columna es el resultado favorable y cuáles son
    los valores de grupo privilegiado/desprotegido dentro de
    `sensitive_attribute`, invoca la tool determinista
    `calculate_disparate_impact_ratio` y clasifica el riesgo con
    `_classify_disparate_impact_risk` (no con `classify_risk_level` directo,
    por la asimetría del DI explicada en la constante `DISPARATE_IMPACT_*`
    de este módulo). Devuelve tanto el `AgentCommunicationMessage` final
    como el `tool_result` crudo, porque `_evaluate_fairness_prescription`
    necesita este último (además de los de VIF y Equalized Odds) para decidir
    si prescribe una receta de mitigación.
    """
    metadata = state.dataset_metadata
    outcome_column = require_metadata(metadata, "outcome_column", "target_column")
    favorable_outcome = require_metadata(metadata, "favorable_outcome")
    groups = resolve_comparison_groups(
        load_dataset(state.dataset_reference), sensitive_attribute, outcome_column, favorable_outcome,
        metadata.get("privileged_group"), metadata.get("unprivileged_group"),
    )
    privileged_group, unprivileged_group = groups["privileged_group"], groups["unprivileged_group"]

    tool_result = calculate_disparate_impact_ratio.invoke(
        {
            "dataset_reference": state.dataset_reference,
            "sensitive_attribute": sensitive_attribute,
            "outcome_column": outcome_column,
            "privileged_group": privileged_group,
            "unprivileged_group": unprivileged_group,
            "favorable_outcome": favorable_outcome,
        }
    )

    metric_value = tool_result["metric_value"]
    risk_level = _classify_disparate_impact_risk(metric_value)

    # No se usa `generate_reasoning_chain` aquí: esa plantilla asume una
    # comparación directa metric_value-vs-threshold, y esta clasificación en
    # realidad compara la desviación LOGARÍTMICA de DI=1.0 -- documentarlo
    # con la plantilla genérica describiría mal el cálculo real.
    reasoning_chain = [
        "1. Dimensión ética evaluada: Equidad (Disparate Impact).",
        "2. Métrica invocada mediante herramienta determinista: 'disparate_impact_ratio' "
        "(fórmula EEOC: P(favorable|desprotegido) / P(favorable|privilegiado)).",
        f"3. Grupo privilegiado='{privileged_group}' (tasa={tool_result['rate_privileged']}) | "
        f"grupo desprotegido='{unprivileged_group}' (tasa={tool_result['rate_unprivileged']}) "
        f"-> DI={metric_value}.",
        f"4. Banda de tolerancia [{DISPARATE_IMPACT_LOWER_BOUND}, {DISPARATE_IMPACT_UPPER_BOUND}] "
        "('regla del 80%', EEOC; simétrica en escala logarítmica ya que 1/0.80=1.25) -> "
        f"clasificado por desviación logarítmica de la paridad perfecta (DI=1.0) -> "
        f"nivel de riesgo: {risk_level.value}.",
        f"5. Prueba de independencia chi-cuadrado (scipy): p-valor={tool_result['chi2_p_value']} "
        f"entre '{sensitive_attribute}' y '{outcome_column}'.",
        "6. Grupos "
        + ("elegidos automáticamente (referencia = mayor tasa favorable, desprotegido = menor tasa)"
           if groups["auto_resolved"] else "declarados por el auditor")
        + f". Tasa favorable de todos los grupos: {groups['rates_by_group']}.",
    ]

    message = AgentCommunicationMessage(
        header=MessageHeader(
            sender=AgentRole.FAIRNESS_AGENT, receiver=AgentRole.SUPERVISOR, correlation_id=state.audit_id
        ),
        ethical_dimension=EthicalDimension.FAIRNESS,
        risk_level=risk_level,
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        reference_threshold=DISPARATE_IMPACT_UPPER_BOUND,
        description=(
            f"Disparate Impact Ratio de {metric_value} (EEOC: desprotegido='{unprivileged_group}' "
            f"tasa={tool_result['rate_unprivileged']} / privilegiado='{privileged_group}' "
            f"tasa={tool_result['rate_privileged']})."
        ),
        reasoning_chain=reasoning_chain,
        evidence={
            "sensitive_attribute": sensitive_attribute, "outcome_column": outcome_column,
            "favorable_outcome": favorable_outcome, "privileged_group": privileged_group,
            "unprivileged_group": unprivileged_group, "rate_privileged": tool_result["rate_privileged"],
            "rate_unprivileged": tool_result["rate_unprivileged"], "rates_by_group": groups["rates_by_group"],
            "auto_groups": groups["auto_resolved"], "chi2_p_value": tool_result["chi2_p_value"],
        },
    )
    return message, tool_result


def _evaluate_sensitive_attribute_vif(
    state: AuditState, sensitive_attribute: str
) -> tuple[AgentCommunicationMessage, dict[str, Any]]:
    """
    Criterio: Justicia Algorítmica, medido mediante el VIF del atributo
    sensible frente a las demás features del dataset (detección de proxies).

    `feature_columns` (string separado por comas, con default a columnas
    típicas del dataset de ejemplo) son las variables candidatas a estar
    codificando indirectamente `sensitive_attribute` (ej. zip_code como
    proxy de raza/etnia). El umbral `VIF_THRESHOLD=5.0` es el estándar de
    multicolinealidad moderada en literatura estadística. Devuelve el
    mensaje y el `tool_result` crudo (reutilizado por
    `_evaluate_fairness_prescription`).
    """
    proxies = state.dataset_metadata.get("proxy_feature_columns") or [
        c for c in state.dataset_metadata.get("feature_columns", []) if c != sensitive_attribute
    ]
    if isinstance(proxies, (list, tuple)):
        proxies = ",".join(proxies)
    feature_columns = require_metadata({"proxy_feature_columns": proxies}, "proxy_feature_columns")

    tool_result = calculate_sensitive_attribute_vif.invoke(
        {
            "dataset_reference": state.dataset_reference,
            "sensitive_attribute": sensitive_attribute,
            "feature_columns": feature_columns,
        }
    )

    metric_value = tool_result["metric_value"]
    risk_level = classify_risk_level(metric_value, VIF_THRESHOLD, higher_is_worse=True)

    reasoning_chain = generate_reasoning_chain(
        dimension_label="Justicia Algorítmica (proxies del atributo sensible)",
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        threshold=VIF_THRESHOLD,
        risk_level=risk_level.value,
    )

    message = AgentCommunicationMessage(
        header=MessageHeader(
            sender=AgentRole.FAIRNESS_AGENT, receiver=AgentRole.SUPERVISOR, correlation_id=state.audit_id
        ),
        ethical_dimension=EthicalDimension.FAIRNESS,
        risk_level=risk_level,
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        reference_threshold=VIF_THRESHOLD,
        description=(
            f"VIF máximo de {metric_value} entre '{sensitive_attribute}' y "
            f"{tool_result['feature_columns']} -- posibles columnas proxy: {tool_result['vif_by_category']}."
        ),
        reasoning_chain=reasoning_chain,
        evidence={
            "sensitive_attribute": sensitive_attribute, "feature_columns": tool_result["feature_columns"],
            "vif_by_category": tool_result["vif_by_category"],
        },
    )
    return message, tool_result


def _evaluate_equalized_odds(
    state: AuditState, sensitive_attribute: str
) -> tuple[AgentCommunicationMessage, dict[str, Any]]:
    """
    Criterio: No Discriminación, medido con la diferencia de Equalized Odds
    (máxima brecha de TPR/FPR entre subgrupos del atributo sensible).

    `true_outcome_column` es la etiqueta real (ground truth) y
    `predicted_outcome_column` es la decisión del modelo/proceso auditado;
    se necesitan ambas porque Equalized Odds compara, para cada subgrupo,
    qué tan bien la predicción acierta contra la verdad -- a diferencia del
    Disparate Impact, que solo mira la tasa de resultado favorable sin
    contrastarla con la verdad. `EQUALIZED_ODDS_THRESHOLD=0.10` es el mismo
    umbral usado en la literatura de Fairlearn para Demographic Parity.
    """
    true_outcome_column = require_metadata(state.dataset_metadata, "true_outcome_column")
    predicted_outcome_column = require_metadata(state.dataset_metadata, "predicted_outcome_column")

    tool_result = calculate_equalized_odds_difference.invoke(
        {
            "dataset_reference": state.dataset_reference,
            "sensitive_attribute": sensitive_attribute,
            "true_outcome_column": true_outcome_column,
            "predicted_outcome_column": predicted_outcome_column,
        }
    )

    metric_value = tool_result["metric_value"]
    risk_level = classify_risk_level(metric_value, EQUALIZED_ODDS_THRESHOLD, higher_is_worse=True)

    reasoning_chain = generate_reasoning_chain(
        dimension_label="No Discriminación (Equalized Odds)",
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        threshold=EQUALIZED_ODDS_THRESHOLD,
        risk_level=risk_level.value,
    )

    message = AgentCommunicationMessage(
        header=MessageHeader(
            sender=AgentRole.FAIRNESS_AGENT, receiver=AgentRole.SUPERVISOR, correlation_id=state.audit_id
        ),
        ethical_dimension=EthicalDimension.FAIRNESS,
        risk_level=risk_level,
        metric_name=tool_result["metric_name"],
        metric_value=metric_value,
        reference_threshold=EQUALIZED_ODDS_THRESHOLD,
        description=(
            f"Equalized Odds Difference de {metric_value} entre subgrupos de '{sensitive_attribute}' "
            f"(verdad='{true_outcome_column}', decisión='{predicted_outcome_column}')."
        ),
        reasoning_chain=reasoning_chain,
        evidence={
            "sensitive_attribute": sensitive_attribute, "true_outcome_column": true_outcome_column,
            "predicted_outcome_column": predicted_outcome_column,
        },
    )
    return message, tool_result


def _evaluate_fairness_prescription(
    state: AuditState,
    di_result: dict[str, Any],
    vif_result: dict[str, Any],
    eo_result: dict[str, Any],
) -> AgentCommunicationMessage:
    """
    Criterio: Reducción de Prejuicios -- motor de PRESCRIPCIÓN determinista,
    no de medición: no recalcula ninguna métrica ni toca el dataset, solo
    diagnostica los 3 resultados ya calculados (`di_result`, `vif_result`,
    `eo_result`) contra las reglas normativas y arma una recomendación +
    receta de código de mitigación cuando corresponde.

    El `risk_level` de este mensaje NO se deriva de una razón
    metric_value/threshold (no tendría sentido: la "métrica" reportada es un
    conteo de violaciones, 0 a 3), por eso se resuelve con la tabla
    `_PRESCRIPTION_RISK_BY_VIOLATION_COUNT` en vez de `classify_risk_level`.
    """
    prescription = generate_fairness_prescription.invoke(
        {"di_result": di_result, "vif_result": vif_result, "eo_result": eo_result}  # None si no se evaluó
    )

    violation_count = len(prescription["violaciones"])
    risk_level = _PRESCRIPTION_RISK_BY_VIOLATION_COUNT.get(violation_count, _PRESCRIPTION_RISK_DEFAULT)

    reasoning_chain = [
        "1. Dimensión ética evaluada: Reducción de Prejuicios (Fairness) -- motor de "
        "prescripción, no de medición: no recalcula métricas ni toca el dataset.",
        "2. Insumos: los 3 hallazgos ya calculados por los criterios anteriores "
        "(Disparate Impact, VIF de proxy, Equalized Odds).",
        "3. Reglas evaluadas: Disparate Impact fuera de [0.80, 1.25] (EEOC), "
        "VIF de proxy > 5.0, Equalized Odds Difference > 0.10.",
        f"4. Violaciones detectadas: {violation_count} -> "
        f"{[v['regla'] for v in prescription['violaciones']]}.",
        f"5. Estado='{prescription['status']}' -> nivel de riesgo clasificado: {risk_level.value}.",
    ]

    return AgentCommunicationMessage(
        header=MessageHeader(
            sender=AgentRole.FAIRNESS_AGENT, receiver=AgentRole.SUPERVISOR, correlation_id=state.audit_id
        ),
        ethical_dimension=EthicalDimension.FAIRNESS,
        risk_level=risk_level,
        metric_name="fairness_prescription_violation_count",
        metric_value=float(violation_count),
        reference_threshold=0.0,
        description=prescription["recomendacion_ejecutiva"],
        reasoning_chain=reasoning_chain,
        remediation_recipe=prescription["code_recipe"],
        evidence={
            "violations": [v["regla"] for v in prescription["violaciones"]],
            "checks_evaluated": 3 if eo_result is not None else 2,
        },
    )
