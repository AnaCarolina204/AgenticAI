"""Perfilador y CLI del agente de contexto: deben funcionar con datasets que NO son el de crédito de demo."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from auditoria_etica.cli import main as cli_main
from auditoria_etica.interfaz.perfilado import propose_context


@pytest.fixture
def hiring_df() -> pd.DataFrame:
    rng = np.random.default_rng(1)
    n = 600
    df = pd.DataFrame(
        {
            "candidate_id": range(n),
            "sexo": rng.choice(["F", "M", "X"], n, p=[0.45, 0.45, 0.1]),
            "edad": rng.integers(20, 60, n),
            "ciudad": rng.choice(["Bogota", "Cali", "Medellin"], n),
            "anos_experiencia": rng.integers(0, 20, n),
        }
    )
    df["contratado"] = ((df.anos_experiencia + (df.sexo == "M") * 4 + rng.normal(0, 3, n)) > 9).astype(int)
    return df


def test_profiler_proposes_the_context_inputs_for_a_non_credit_dataset(hiring_df):
    proposal = propose_context(hiring_df)

    assert proposal["target_column"] == "contratado"
    assert proposal["sensitive_attribute"] == "sexo"  # 3 grupos, nombre en español
    assert "candidate_id" not in proposal["quasi_identifiers"] and "sexo" in proposal["quasi_identifiers"]
    # Lo semántico nunca se inventa: queda para una persona.
    assert proposal["application_domain"] is None and proposal["intended_objective"] is None
    assert {"application_domain", "intended_objective", "target_description"} <= set(proposal["_needs_human"])
    json.dumps(proposal)  # serializable (sin tipos numpy)


def test_profiler_warns_about_continuous_protected_attribute(hiring_df):
    assert any("'edad'" in w and "discretizada" in w for w in propose_context(hiring_df)["_warnings"])


def test_profiler_flags_a_proxy_of_the_protected_attribute():
    rng = np.random.default_rng(0)
    group = rng.choice(["a", "b"], 500)
    barrio = np.where(group == "a", rng.choice(["norte", "centro"], 500), "sur")
    df = pd.DataFrame({"genero": group, "barrio": barrio, "ruido": rng.integers(0, 5, 500), "aprobado": rng.integers(0, 2, 500)})

    proposal = propose_context(df)

    assert proposal["target_column"] == "aprobado" and proposal["sensitive_attribute"] == "genero"
    assert "barrio" in proposal["proxy_feature_columns"] and "ruido" not in proposal["proxy_feature_columns"]


def test_a_binary_protected_attribute_is_not_mistaken_for_the_target():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"sexo": rng.choice(["F", "M"], 200), "edad_grupo": rng.choice(["a", "b", "c"], 200), "contratado": rng.integers(0, 2, 200)})

    proposal = propose_context(df)

    assert proposal["target_column"] == "contratado" and proposal["sensitive_attribute"] == "sexo"


def _write_spec(tmp_path, **overrides):
    spec = {
        "application_domain": "employment", "intended_objective": "Seleccionar a los candidatos más aptos.",
        "target_column": "contratado", "target_description": "Decisión histórica de contratación.",
        "sensitive_attribute": "sexo", "quasi_identifiers": ["edad", "ciudad"],
    }
    spec.update(overrides)
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


def test_cli_profile_then_context_stops_until_semantic_fields_are_declared(tmp_path, hiring_df, capsys):
    csv, spec = tmp_path / "h.csv", tmp_path / "spec.json"
    hiring_df.to_csv(csv, index=False)

    assert cli_main(["profile", str(csv), "-o", str(spec)]) == 0
    assert cli_main(["context", str(csv), "--spec", str(spec)]) == 2
    err = capsys.readouterr().err
    assert "application_domain" in err and "intended_objective" in err and "target_description" in err


def test_cli_context_refuses_columns_that_do_not_exist(tmp_path, hiring_df, capsys):
    csv = tmp_path / "h.csv"
    hiring_df.to_csv(csv, index=False)

    assert cli_main(["context", str(csv), "--spec", str(_write_spec(tmp_path, sensitive_attribute="genero"))]) == 2
    assert "'genero' declarada en sensitive_attribute" in capsys.readouterr().err


def test_cli_context_runs_on_a_non_credit_dataset_and_writes_markdown(tmp_path, hiring_df, monkeypatch, capsys):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("NORMS_RETRIEVER", "tfidf")
    csv, md = tmp_path / "h.csv", tmp_path / "contexto.md"
    hiring_df.to_csv(csv, index=False)

    code = cli_main(["context", str(csv), "--spec", str(_write_spec(tmp_path)), "--markdown", str(md), "--technical"])

    out = capsys.readouterr().out
    assert code == 0
    assert "FICHA DE CONTEXTO" in out and "Lo que se quiere decidir" in out and "recursos humanos" in out
    assert "INSTRUCCIONES PARA EL SIGUIENTE AGENTE" in out
    assert md.read_text(encoding="utf-8").startswith("# Ficha de contexto de la auditoría")
