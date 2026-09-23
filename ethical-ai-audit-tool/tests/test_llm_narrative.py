"""Tests de la narrativa opcional de LLM. No llaman a la API real de Anthropic."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from ethical_audit.llm.client import is_llm_available
from ethical_audit.llm.narrative import NarrativeEnrichment, generate_llm_narrative


def test_is_llm_available_reflects_env_var(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert is_llm_available() is False

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-fake-key")
    assert is_llm_available() is True


def test_generate_llm_narrative_returns_none_when_unavailable(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    result = generate_llm_narrative(
        dimension_label="Fairness",
        metric_name="disparate_impact_ratio",
        metric_value=0.5,
        threshold=0.8,
        risk_level="HIGH",
    )

    assert result is None


def test_generate_llm_narrative_returns_mocked_text(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-fake-key")

    mock_structured_llm = MagicMock()
    mock_structured_llm.invoke.return_value = NarrativeEnrichment(narrative="Explicación mockeada.")

    mock_llm = MagicMock()
    mock_llm.with_structured_output.return_value = mock_structured_llm

    with patch("ethical_audit.llm.narrative.get_llm", return_value=mock_llm):
        result = generate_llm_narrative(
            dimension_label="Fairness",
            metric_name="disparate_impact_ratio",
            metric_value=0.5,
            threshold=0.8,
            risk_level="HIGH",
        )

    assert result == "Explicación mockeada."


def test_generate_llm_narrative_returns_none_on_exception(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-fake-key")

    mock_llm = MagicMock()
    mock_llm.with_structured_output.side_effect = RuntimeError("boom")

    with patch("ethical_audit.llm.narrative.get_llm", return_value=mock_llm):
        result = generate_llm_narrative(
            dimension_label="Fairness",
            metric_name="disparate_impact_ratio",
            metric_value=0.5,
            threshold=0.8,
            risk_level="HIGH",
        )

    assert result is None
