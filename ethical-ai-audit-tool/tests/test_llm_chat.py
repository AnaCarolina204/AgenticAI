"""Tests del agente conversacional sobre el reporte. No llaman a la API real de Anthropic."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import AIMessage

from ethical_audit.llm.chat import ReportChatAgent


@pytest.fixture
def sample_final_report() -> dict:
    return {
        "audit_id": "abc-123",
        "dataset_reference": "datasets/credit_scoring_sample_v1.csv",
        "dimensions_evaluated": ["FAIRNESS", "PRIVACY"],
        "overall_risk_level": "HIGH",
        "risk_by_dimension": {"FAIRNESS": "HIGH", "PRIVACY": "LOW"},
        "findings": [
            {
                "ethical_dimension": "FAIRNESS",
                "metric_name": "disparate_impact_ratio",
                "metric_value": 0.5,
                "reference_threshold": 0.8,
                "risk_level": "HIGH",
                "description": "Disparidad flagrante entre grupos.",
                "remediation_recipe": None,
            }
        ],
        "errors": [],
    }


def test_ask_raises_when_llm_unavailable(monkeypatch, sample_final_report):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    agent = ReportChatAgent(sample_final_report)

    with pytest.raises(RuntimeError):
        agent.ask("¿Cuál es el riesgo global?")


def test_ask_returns_mocked_answer_and_grows_history(monkeypatch, sample_final_report):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-fake-key")

    mock_llm = MagicMock()
    mock_llm.invoke.side_effect = [
        AIMessage(content="El riesgo global es HIGH."),
        AIMessage(content="La dimensión Fairness tiene riesgo HIGH."),
    ]

    with patch("ethical_audit.llm.chat.get_llm", return_value=mock_llm):
        agent = ReportChatAgent(sample_final_report)

        answer1 = agent.ask("¿Cuál es el riesgo global?")
        assert answer1 == "El riesgo global es HIGH."
        assert len(agent._history) == 2

        answer2 = agent.ask("¿Y el de Fairness?")
        assert answer2 == "La dimensión Fairness tiene riesgo HIGH."
        assert len(agent._history) == 4

    assert mock_llm.invoke.call_count == 2
