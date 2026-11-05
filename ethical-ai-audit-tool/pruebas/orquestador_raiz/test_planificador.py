"""Plan de la auditoría: anticipa qué se puede evaluar con lo declarado, y sus condiciones no se desfasan del código de los agentes."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from backend.esquemas.declaraciones import LAYER1_REQUIRED
from backend.orquestador_raiz.planificador import SPECS, plan_de_auditoria

BASE = {"application_domain": "employment", "intended_objective": "Seleccionar personal", "target_column": "y", "target_description": "contratado"}


def _step(plan, agent):
    return next(s for s in plan["steps"] if s["agent"] == agent)


def test_with_nothing_declared_the_layer1_blocks_and_the_audit_cannot_run():
    plan = plan_de_auditoria({})
    assert plan["can_run"] is False and _step(plan, "context_agent")["status"] == "bloqueada"
    assert set(LAYER1_REQUIRED) <= set(plan["to_unlock"])


def test_each_bias_check_says_exactly_which_declaration_unlocks_it():
    plan = plan_de_auditoria(BASE, llm_available=True)
    assert plan["can_run"] is True
    d = _step(plan, "disparity_agent")
    assert d["status"] == "bloqueada" and d["missing_required"] == ["sensitive_attribute", "favorable_outcome"]
    assert _step(plan, "error_disparity_agent")["missing_required"] == ["sensitive_attribute", "favorable_outcome", "ground_truth_column", "ground_truth_positive"]
    assert _step(plan, "missingness_agent")["status"] == "lista"


def test_declaring_what_is_missing_turns_the_step_ready():
    full = {**BASE, "sensitive_attribute": "g", "favorable_outcome": "1", "legitimate_factors": ["x"], "ground_truth_column": "t", "ground_truth_positive": "1"}
    plan = plan_de_auditoria(full, llm_available=True)
    assert all(_step(plan, a)["status"] == "lista" for a in ("disparity_agent", "conditional_disparity_agent", "error_disparity_agent"))


def test_reidentification_is_limited_not_blocked_without_quasi_identifiers():
    s = _step(plan_de_auditoria(BASE), "reidentification_agent")
    assert s["status"] == "limitada" and "identificadores directos" in s["why"] and s["missing_required"] == []
    assert _step(plan_de_auditoria({**BASE, "quasi_identifiers": ["age"]}), "reidentification_agent")["status"] == "lista"


def test_minimization_needs_the_declared_necessary_columns():
    assert _step(plan_de_auditoria(BASE), "minimization_agent")["status"] == "bloqueada"
    assert _step(plan_de_auditoria({**BASE, "necessary_columns": ["age"]}), "minimization_agent")["status"] == "lista"


def test_without_a_model_the_quantitative_evaluator_and_the_dictamen_depend_on_it():
    assert _step(plan_de_auditoria(BASE, llm_available=False), "quantitative_evaluator")["status"] == "depende_del_modelo"
    assert _step(plan_de_auditoria(BASE, llm_available=True), "quantitative_evaluator")["status"] == "lista"


def test_a_disconnected_module_is_reported_as_such_and_not_as_blocked():
    plan = plan_de_auditoria(BASE, {"explainability": False, "governance": True})
    assert _step(plan, "explainability_agent")["status"] == "desconectada"
    assert _step(plan, "governance_risk_agent")["status"] == "limitada"  # conectado pero sin responsable, políticas ni tipo de auditoría


def test_the_plan_does_not_promise_what_depends_on_the_data():
    plan = plan_de_auditoria(BASE)
    assert "no se saben hasta ejecutar" in plan["note"] and "filas sin Y" in _step(plan, "missingness_agent")["why"]


AGENT_FILES = {
    "disparity_agent": "capa2_verificadores/sesgos/disparidad_tasas/agente.py",
    "conditional_disparity_agent": "capa2_verificadores/sesgos/condicionada/agente.py",
    "error_disparity_agent": "capa2_verificadores/sesgos/disparidad_errores/agente.py",
    "missingness_agent": "capa2_verificadores/sesgos/faltantes/agente.py",
    "reidentification_agent": "capa2_verificadores/privacidad/reidentificacion/agente.py",
    "minimization_agent": "capa2_verificadores/privacidad/minimizacion/agente.py",
}
BACKEND = Path(__file__).resolve().parents[2] / "backend"


@pytest.mark.parametrize("agent,path", AGENT_FILES.items())
def test_the_planner_knows_every_declaration_its_agent_actually_reads(agent, path):
    """Si un agente empieza a leer una declaración nueva y el plan no la conoce, el plan se desfasa: esta prueba lo detecta."""
    read = set(re.findall(r'metadata\.get\("([a-z_]+)"\)', (BACKEND / path).read_text(encoding="utf-8")))
    spec = next(s for s in SPECS if s["agent"] == agent)
    known = set(spec["requires"]) | set(spec["optional"]) | {"outcome_column", "reference_group"}
    assert read <= known, f"{agent} lee {sorted(read - known)} y el plan no lo contempla"


def test_the_graph_leaves_the_plan_in_the_state(tmp_path, monkeypatch):
    import pandas as pd
    from backend.grafo.construir_grafo import build_audit_graph
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    path = tmp_path / "d.csv"
    pd.DataFrame({"y": [1, 0] * 60, "g": ["a", "b"] * 60}).to_csv(path, index=False)
    state = build_audit_graph().invoke({"dataset_reference": str(path), "dataset_metadata": dict(BASE)})
    assert state["audit_plan"]["can_run"] is True and "audit_planner" in state["node_timings"]
