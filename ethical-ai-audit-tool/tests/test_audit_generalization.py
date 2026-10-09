"""Pruebas de generalidad: la auditoría debe funcionar con datasets que NO son el de crédito de demo."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from ethical_audit.agents.common import MissingAuditVariable, require_metadata
from ethical_audit.agents.fairness_agent import fairness_agent_node
from ethical_audit.audit_spec import AuditSpec, validate_spec
from ethical_audit.cli import main as cli_main
from ethical_audit.ontology.state import AuditState
from ethical_audit.profiling import propose_spec
from ethical_audit.tools.fairness_tools import resolve_comparison_groups


@pytest.fixture
def hiring_df() -> pd.DataFrame:
    rng = np.random.default_rng(1)
    n = 600
    df = pd.DataFrame(
        {
            "candidate_id": range(n),
            "applicant_name": [f"Persona {i}" for i in range(n)],
            "contact_email": [f"p{i}@mail.com" for i in range(n)],
            "sexo": rng.choice(["F", "M", "X"], n, p=[0.45, 0.45, 0.1]),
            "edad": rng.integers(20, 60, n),
            "ciudad": rng.choice(["Bogota", "Cali", "Medellin"], n),
            "anos_experiencia": rng.integers(0, 20, n),
        }
    )
    df["contratado"] = ((df.anos_experiencia + (df.sexo == "M") * 4 + rng.normal(0, 3, n)) > 9).astype(int)
    return df


def _spec(**overrides) -> dict:
    base = {
        "application_domain": "employment",
        "intended_objective": "Seleccionar a los candidatos más aptos.",
        "target_column": "contratado",
        "target_description": "Decisión histórica de contratación.",
        "sensitive_attribute": "sexo",
        "favorable_outcome": 1,
    }
    base.update(overrides)
    return base


# --- Perfilador ---------------------------------------------------------------------------------

def test_profiler_infers_mapping_for_a_non_credit_dataset(hiring_df):
    proposal = propose_spec(hiring_df)

    assert proposal["target_column"] == "contratado"
    assert proposal["sensitive_attribute"] == "sexo"  # 3 grupos, nombre en español
    assert proposal["favorable_outcome"] == 1
    assert set(proposal["pii_text_columns"]) == {"applicant_name", "contact_email"}
    assert "candidate_id" not in proposal["quasi_identifiers"]
    assert proposal["_group_preview"]["reference_group_highest_rate"] == "M"
    # Lo semántico nunca se inventa: queda para una persona.
    assert proposal["application_domain"] is None and "intended_objective" in proposal["_needs_human"]
    json.dumps(proposal)  # serializable (sin tipos numpy)


def test_profiler_treats_adverse_event_targets_as_favorable_when_absent():
    df = pd.DataFrame({"default": [0, 1] * 50, "gender": ["a", "b"] * 50})

    assert propose_spec(df)["favorable_outcome"] == 0


def test_profiler_warns_about_continuous_protected_attribute(hiring_df):
    warnings = propose_spec(hiring_df)["_warnings"]

    assert any("'edad'" in w and "discretizada" in w for w in warnings)


# --- Esquema y validación -------------------------------------------------------------------------

def test_validation_reports_all_problems_at_once(hiring_df):
    spec = AuditSpec.from_dict(_spec(target_column="no_existe", sensitive_attribute="tampoco", favorable_outcome=9))

    result = validate_spec(spec, hiring_df)

    assert not result.ok
    assert sum("no existe en el dataset" in e for e in result.errors) == 2


def test_validation_rejects_unknown_favorable_value_and_group(hiring_df):
    spec = AuditSpec.from_dict(_spec(favorable_outcome=7, privileged_group="Z"))

    errors = validate_spec(spec, hiring_df).errors

    assert any("favorable_outcome" in e for e in errors)
    assert any("privileged_group" in e for e in errors)


def test_json_one_matches_column_value_one(hiring_df):
    spec = AuditSpec.from_dict(_spec(favorable_outcome="1"))  # un JSON no distingue "1" de 1

    assert validate_spec(spec, hiring_df).ok
    assert spec.to_dataset_metadata(hiring_df)["favorable_outcome"] == 1


def test_spec_ignores_profiler_annotations_and_forbids_unknown_fields():
    assert AuditSpec.from_dict({**_spec(), "_proposals": {}, "_warnings": []}).sensitive_attribute == "sexo"
    with pytest.raises(Exception):
        AuditSpec(**_spec(), invented_field=1)


def test_derived_defaults_come_from_the_dataset_not_from_a_credit_case(hiring_df):
    spec = AuditSpec.from_dict(_spec(pii_text_columns=["applicant_name", "contact_email"]))

    metadata = spec.to_dataset_metadata(hiring_df)

    assert "candidate_id" not in metadata["feature_columns"]  # un identificador de fila no es una feature
    assert "candidate_id" not in metadata["proxy_feature_columns"].split(",")
    assert "contratado" not in metadata["feature_columns"]
    assert "applicant_name" not in metadata["feature_columns"]
    assert "sexo" not in metadata["proxy_feature_columns"].split(",")
    assert "loan_approved" not in json.dumps(metadata) and "gender" not in json.dumps(metadata)


# --- Agentes sin valores por defecto ----------------------------------------------------------------

def test_missing_variable_fails_loudly_instead_of_defaulting():
    with pytest.raises(MissingAuditVariable, match="sensitive_attribute"):
        require_metadata({}, "sensitive_attribute")


def test_fairness_agent_without_declared_variables_logs_error_not_credit_defaults(tmp_path, hiring_df):
    path = tmp_path / "h.csv"
    hiring_df.to_csv(path, index=False)

    result = fairness_agent_node(AuditState(dataset_reference=str(path), dataset_metadata={}))

    assert "messages" not in result
    assert "sensitive_attribute" in result["error_log"][0]


# --- Fairness con 2+ grupos y sin grupos declarados -------------------------------------------------------

def test_comparison_groups_are_resolved_from_data_for_three_groups(hiring_df):
    groups = resolve_comparison_groups(hiring_df, "sexo", "contratado", 1)

    assert groups["privileged_group"] == "M" and groups["auto_resolved"] is True
    assert groups["unprivileged_group"] in {"F", "X"}
    assert set(groups["rates_by_group"]) == {"F", "M", "X"}


def test_declared_group_takes_priority_and_the_other_is_completed(hiring_df):
    groups = resolve_comparison_groups(hiring_df, "sexo", "contratado", 1, unprivileged_group="F")

    assert groups["unprivileged_group"] == "F" and groups["privileged_group"] == "M"


def test_fairness_agent_runs_on_non_credit_data_without_ground_truth(tmp_path, hiring_df):
    path = tmp_path / "h.csv"
    hiring_df.to_csv(path, index=False)
    spec = AuditSpec.from_dict(_spec(pii_text_columns=["applicant_name", "contact_email"]))

    result = fairness_agent_node(AuditState(dataset_reference=str(path), dataset_metadata=spec.to_dataset_metadata(hiring_df)))

    names = [m.metric_name for m in result["messages"]]
    assert names[0] == "disparate_impact_ratio" and "equalized_odds_difference" not in names
    assert any("NO_EVALUADO equalized_odds_difference" in e for e in result["error_log"])
    di = result["messages"][0]
    assert any("elegidos automáticamente" in step and "'F'" in step for step in di.reasoning_chain)


# --- CLI ---------------------------------------------------------------------------------------------

def test_cli_profile_then_run_stops_until_semantic_fields_are_declared(tmp_path, hiring_df, capsys):
    csv, spec_path = tmp_path / "h.csv", tmp_path / "spec.json"
    hiring_df.to_csv(csv, index=False)

    assert cli_main(["profile", str(csv), "-o", str(spec_path)]) == 0
    assert cli_main(["run", str(csv), "--spec", str(spec_path)]) == 2
    err = capsys.readouterr().err
    assert "application_domain" in err and "intended_objective" in err


def test_cli_run_refuses_a_spec_that_does_not_match_the_dataset(tmp_path, hiring_df, capsys):
    csv, spec_path = tmp_path / "h.csv", tmp_path / "spec.json"
    hiring_df.to_csv(csv, index=False)
    spec_path.write_text(json.dumps(_spec(sensitive_attribute="genero")), encoding="utf-8")

    assert cli_main(["run", str(csv), "--spec", str(spec_path)]) == 2
    assert "genero" in capsys.readouterr().err
