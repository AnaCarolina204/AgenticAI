"""Tests deterministas de las herramientas y el nodo del agente de Fairness."""
from __future__ import annotations

import pandas as pd
import pytest

from ethical_audit.agents.fairness_agent import fairness_agent_node
from ethical_audit.ontology.enums import EthicalDimension
from ethical_audit.ontology.messages import AgentCommunicationMessage
from ethical_audit.ontology.state import AuditState
from ethical_audit.tools.fairness_tools import (
    calculate_disparate_impact_ratio,
    calculate_equalized_odds_difference,
    generate_fairness_prescription,
)


@pytest.fixture
def biased_dataset_path(tmp_path):
    """
    Dataset sintético con disparidad flagrante en la tasa de aprobación entre
    'M' (90% aprobados) y 'F' (10% aprobados) -- muy por fuera de la banda
    [0.80, 1.25] de la regla del 80% (EEOC).
    """
    df = pd.DataFrame(
        {
            "gender": ["M"] * 10 + ["F"] * 10,
            "loan_approved": [1] * 9 + [0] + [0] * 9 + [1],
            "actual_default": [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0],
            "zip_code": list(range(1000, 1020)),
            "income": [50000 + i * 1000 for i in range(20)],
            "credit_history_length": [i % 10 for i in range(20)],
            "age": [25 + i for i in range(20)],
        }
    )
    path = tmp_path / "biased.csv"
    df.to_csv(path, index=False)
    return str(path)


@pytest.fixture
def fair_dataset_path(tmp_path):
    """Dataset sintético sin disparidad relevante entre subgrupos (DI ~= 1.0)."""
    df = pd.DataFrame(
        {
            "gender": ["M", "F"] * 10,
            "loan_approved": [1, 0] * 5 + [0, 1] * 5,
            "actual_default": [0, 1] * 10,
            "zip_code": list(range(1000, 1020)),
            "income": [50000 + i * 1000 for i in range(20)],
            "credit_history_length": [i % 10 for i in range(20)],
            "age": [25 + i for i in range(20)],
        }
    )
    path = tmp_path / "fair.csv"
    df.to_csv(path, index=False)
    return str(path)


def test_disparate_impact_ratio_detects_adverse_impact(biased_dataset_path):
    result = calculate_disparate_impact_ratio.invoke(
        {
            "dataset_reference": biased_dataset_path,
            "sensitive_attribute": "gender",
            "outcome_column": "loan_approved",
            "privileged_group": "M",
            "unprivileged_group": "F",
            "favorable_outcome": 1,
        }
    )

    # DI = tasa(F) / tasa(M) = 0.1 / 0.9 = 0.111... << 0.80 -> impacto adverso.
    assert result["metric_value"] < 0.80
    assert result["rate_privileged"] > result["rate_unprivileged"]


def test_disparate_impact_ratio_within_tolerance_band_for_fair_dataset(fair_dataset_path):
    result = calculate_disparate_impact_ratio.invoke(
        {
            "dataset_reference": fair_dataset_path,
            "sensitive_attribute": "gender",
            "outcome_column": "loan_approved",
            "privileged_group": "M",
            "unprivileged_group": "F",
            "favorable_outcome": 1,
        }
    )

    assert 0.80 <= result["metric_value"] <= 1.25


def test_equalized_odds_difference_runs_on_biased_dataset(biased_dataset_path):
    result = calculate_equalized_odds_difference.invoke(
        {
            "dataset_reference": biased_dataset_path,
            "sensitive_attribute": "gender",
            "true_outcome_column": "actual_default",
            "predicted_outcome_column": "loan_approved",
        }
    )

    assert result["metric_name"] == "equalized_odds_difference"
    assert result["metric_value"] >= 0.0


def test_generate_fairness_prescription_flags_disparate_impact_violation():
    di_result = {"metric_value": 0.5, "sensitive_attribute": "gender"}
    vif_result = {"metric_value": 1.2, "sensitive_attribute": "gender", "feature_columns": ["income"]}
    eo_result = {"metric_value": 0.02}

    prescription = generate_fairness_prescription.invoke(
        {"di_result": di_result, "vif_result": vif_result, "eo_result": eo_result}
    )

    assert prescription["status"] == "REQUIRES_MITIGATION"
    rules = {violation["regla"] for violation in prescription["violaciones"]}
    assert "disparate_impact_80_percent_rule" in rules
    assert prescription["code_recipe"] is not None


def test_generate_fairness_prescription_compliant_when_no_violations():
    di_result = {"metric_value": 1.0, "sensitive_attribute": "gender"}
    vif_result = {"metric_value": 1.5, "sensitive_attribute": "gender", "feature_columns": ["income"]}
    eo_result = {"metric_value": 0.01}

    prescription = generate_fairness_prescription.invoke(
        {"di_result": di_result, "vif_result": vif_result, "eo_result": eo_result}
    )

    assert prescription["status"] == "COMPLIANT"
    assert prescription["violaciones"] == []
    assert prescription["code_recipe"] is None


def test_fairness_agent_node_produces_communication_messages_without_raising(biased_dataset_path):
    state = AuditState(
        dataset_reference=biased_dataset_path,
        dataset_metadata={
            "sensitive_attribute": "gender",
            "outcome_column": "loan_approved",
            "favorable_outcome": 1,
            "privileged_group": "M",
            "unprivileged_group": "F",
            "proxy_feature_columns": "zip_code,income,credit_history_length",
            "true_outcome_column": "actual_default",
            "predicted_outcome_column": "loan_approved",
        },
    )

    result = fairness_agent_node(state)

    assert "error_log" not in result
    assert result["completed_dimensions"] == [EthicalDimension.FAIRNESS]

    messages = result["messages"]
    assert len(messages) == 4
    assert all(isinstance(message, AgentCommunicationMessage) for message in messages)
    assert all(message.ethical_dimension == EthicalDimension.FAIRNESS for message in messages)

    prescription_message = messages[-1]
    assert prescription_message.remediation_recipe is not None
