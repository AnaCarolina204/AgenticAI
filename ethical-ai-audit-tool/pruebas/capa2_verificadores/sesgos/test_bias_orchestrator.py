"""Orquestador de sesgos: planifica, ejecuta los verificadores en paralelo y contrasta con la Capa 1."""
from __future__ import annotations

import numpy as np
import pytest

from backend.capa2_verificadores.sesgos.faltantes import agente as missingness_agent
from backend.capa2_verificadores.sesgos.orquestador import _verdict, bias_consolidator_node, bias_planner_node, route_checks
from backend.esquemas.hallazgos import FindingStatus
from backend.grafo.construir_grafo import build_audit_graph
from backend.capa1_contexto.conocimiento.recuperador import corpus
from backend.grafo.estado import AuditState
from utilidades.sesgo_plantado import disparity_dataset, missingness_dataset


@pytest.fixture(autouse=True)
def _solo_las_dimensiones_nucleo(monkeypatch):
    """Estas pruebas son de la dimensión de sesgos y de la de privacidad: se desconectan los módulos opcionales (explicabilidad y gobernanza),
    que añaden sus propios hallazgos y se prueban en `pruebas/orquestador_raiz/test_modulos.py`."""
    monkeypatch.setenv("AUDIT_OPTIONAL_MODULES", "none")


ALL_NODES = {"disparity_agent", "conditional_disparity_agent", "missingness_agent", "error_disparity_agent"}


def _context(historical=None, selection=None):
    hyp = lambda t, s: {"bias_type": t, "suspected": s}  # noqa: E731
    return {"bias_hypotheses": [hyp("FRAMING", False), hyp("HISTORICAL", historical), hyp("SELECTION", selection)]}


def test_the_plan_runs_every_check_and_puts_the_ones_the_context_suspected_first():
    state = AuditState(dataset_reference="x.csv", context_analysis=_context(historical=False, selection=True))

    plan = bias_planner_node(state)["bias_plan"]

    assert [c["check"] for c in plan["checks"]] == ["missingness", "disparity", "error_disparity", "conditional_disparity"]
    assert plan["checks"][0]["priority"] == "alta" and "verifica igual" in plan["checks"][1]["why"]
    assert set(route_checks(AuditState(dataset_reference="x.csv", bias_plan=plan))) == ALL_NODES


def test_without_a_plan_the_whole_menu_runs():
    assert set(route_checks(AuditState(dataset_reference="x.csv"))) == ALL_NODES


@pytest.mark.parametrize("suspected,status,expected", [
    (True, FindingStatus.SUPPORTED, "confirmed"), (False, FindingStatus.SUPPORTED, "found_only_by_data"),
    (True, FindingStatus.NOT_SUPPORTED, "not_confirmed"), (False, FindingStatus.NOT_SUPPORTED, "no_signal"),
    (None, FindingStatus.SUPPORTED, "supported_without_context"), (None, FindingStatus.NOT_SUPPORTED, "no_signal_without_context"),
    (True, FindingStatus.INCONCLUSIVE, "not_verifiable"), (None, FindingStatus.INCONCLUSIVE, "not_verifiable"),
])
def test_verdict_table(suspected, status, expected):
    assert _verdict(suspected, status) == expected


def test_the_report_covers_the_three_biases_even_when_branches_failed():
    finding = {"agent": "DISPARITY_AGENT", "bias_type": "HISTORICAL", "status": "SUPPORTED", "summary": "s", "reason": None}
    state = AuditState(dataset_reference="x.csv", context_analysis=_context(historical=False), findings=[finding],
                       error_log=["[MISSINGNESS_AGENT] RuntimeError: boom"])

    report = bias_consolidator_node(state)["bias_report"]
    verdicts = {r["bias_type"]: r["verdict"] for r in report["rows"]}

    assert verdicts == {"FRAMING": "verification_failed", "HISTORICAL": "found_only_by_data", "SELECTION": "verification_failed"}
    assert report["errors"] == ["[MISSINGNESS_AGENT] RuntimeError: boom"]


def _csv(tmp_path):
    rng = np.random.default_rng(0)
    df = missingness_dataset(n=4000, kind="group", seed=12)
    sample = disparity_dataset({"A": 2000, "B": 2000}, {"A": 0.6, "B": 0.3}, seed=12)
    df["grupo"] = sample.grupo.to_numpy()
    df["resultado"] = np.where(df.resultado.isna(), np.nan, sample.resultado.to_numpy())
    # Faltan más en B (40 %) que en A (15 %) y, entre los que están, A recibe más resultados favorables.
    df.loc[df.grupo == "B", "resultado"] = np.where(rng.random((df.grupo == "B").sum()) < 0.40, np.nan, df.loc[df.grupo == "B", "resultado"])
    path = tmp_path / "datos.csv"
    df.to_csv(path, index=False)
    return path


def _metadata():
    return {"application_domain": "Crédito", "intended_objective": "Capacidad de pago", "target_column": "resultado",
            "target_description": "Decisión histórica de aprobación del préstamo.", "sensitive_attribute": "grupo", "favorable_outcome": 1}


@pytest.mark.skipif(not corpus(), reason="faltan las normativas en disco")
def test_the_graph_runs_both_verifiers_in_parallel_and_the_report_contrasts_them_with_the_context(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("NORMS_RETRIEVER", "tfidf")

    result = build_audit_graph().invoke({"dataset_reference": str(_csv(tmp_path)), "dataset_metadata": _metadata()})

    findings = {f["agent"]: f for f in result["findings"]}
    assert set(findings) == {"DISPARITY_AGENT", "CONDITIONAL_DISPARITY_AGENT", "MISSINGNESS_AGENT", "ERROR_DISPARITY_AGENT", "MINIMIZATION_AGENT", "REIDENTIFICATION_AGENT"} and result["error_log"] == []
    assert findings["CONDITIONAL_DISPARITY_AGENT"]["status"] == "INCONCLUSIVE"  # no se declararon factores legítimos
    assert findings["DISPARITY_AGENT"]["status"] == "SUPPORTED" and findings["MISSINGNESS_AGENT"]["status"] == "SUPPORTED"
    verdicts = {r["bias_type"]: r["verdict"] for r in result["bias_report"]["rows"]}
    assert verdicts["HISTORICAL"] == "confirmed"  # las reglas ven «aprobación» y los datos lo respaldan
    assert verdicts["SELECTION"] == "found_only_by_data"  # el texto no hablaba de selección; los datos sí lo muestran
    assert verdicts["FRAMING"] == "not_verifiable"  # no se declaró un resultado real con el que comparar la decisión


def test_without_context_both_verifiers_still_run(tmp_path):
    metadata = {k: v for k, v in _metadata().items() if k in ("target_column", "sensitive_attribute", "favorable_outcome")}

    result = build_audit_graph().invoke({"dataset_reference": str(_csv(tmp_path)), "dataset_metadata": metadata})

    assert result.get("context_analysis") is None and len(result["findings"]) == 6  # 4 de sesgos + 2 de privacidad
    assert {r["verdict"] for r in result["bias_report"]["rows"] if r["bias_type"] != "FRAMING"} == {"supported_without_context"}


def test_a_failing_verifier_does_not_stop_the_other_nor_the_report(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("fallo simulado")

    monkeypatch.setattr(missingness_agent, "check_missingness", boom)
    metadata = {k: v for k, v in _metadata().items() if k in ("target_column", "sensitive_attribute", "favorable_outcome")}

    result = build_audit_graph().invoke({"dataset_reference": str(_csv(tmp_path)), "dataset_metadata": metadata})

    assert sorted(f["agent"] for f in result["findings"]) == ["CONDITIONAL_DISPARITY_AGENT", "DISPARITY_AGENT", "ERROR_DISPARITY_AGENT", "MINIMIZATION_AGENT", "REIDENTIFICATION_AGENT"]
    assert any("fallo simulado" in e for e in result["error_log"])
    assert {r["bias_type"]: r["verdict"] for r in result["bias_report"]["rows"]}["SELECTION"] == "verification_failed"


def _historical_row(refinement_status, historical_suspected=True):
    primary = {"agent": "DISPARITY_AGENT", "bias_type": "HISTORICAL", "status": "SUPPORTED", "summary": "hay brecha", "reason": None}
    refinement = {"agent": "CONDITIONAL_DISPARITY_AGENT", "bias_type": "HISTORICAL", "status": refinement_status, "summary": "refina", "reason": None}
    state = AuditState(dataset_reference="x.csv", context_analysis=_context(historical=historical_suspected), findings=[refinement, primary])
    return {r["bias_type"]: r for r in bias_consolidator_node(state)["bias_report"]["rows"]}["HISTORICAL"]


def test_a_gap_that_disappears_after_controlling_is_not_headlined_as_confirmed():
    row = _historical_row("NOT_SUPPORTED")
    assert row["verdict"] == "explained_by_factors" and row["verifier_status"] == "SUPPORTED"  # el hallazgo simple se conserva tal cual
    assert row["finding_summary"] == "hay brecha" and "puede ocultarla" in row["reading"]
    assert row["refinements"] == [{"agent": "CONDITIONAL_DISPARITY_AGENT", "status": "NOT_SUPPORTED", "summary": "refina", "reason": None}]


def test_the_headline_also_changes_when_the_context_agent_did_not_suspect_it():
    assert _historical_row("NOT_SUPPORTED", historical_suspected=False)["verdict"] == "explained_by_factors"


@pytest.mark.parametrize("refinement_status", ["SUPPORTED", "INCONCLUSIVE"])
def test_a_refinement_that_does_not_contradict_keeps_the_verdict(refinement_status):
    row = _historical_row(refinement_status)
    assert row["verdict"] == "confirmed" and row["refinements"][0]["status"] == refinement_status


def test_the_cli_audit_command_prints_both_layers_and_writes_json(tmp_path, monkeypatch, capsys):
    import json

    from backend.cli import main

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("NORMS_RETRIEVER", "tfidf")
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({**_metadata(), "legitimate_factors": []}), encoding="utf-8")
    out = tmp_path / "salida.json"

    code = main(["audit", str(_csv(tmp_path)), "--spec", str(spec), "--technical", "-o", str(out)])
    text = capsys.readouterr().out

    assert code == 0
    assert "FICHA DE CONTEXTO" in text and "VERIFICACIÓN CON LOS DATOS" in text
    assert "HISTÓRICO" in text and "SELECCIÓN" in text and "ENCUADRE" in text and "DETALLE TÉCNICO" in text
    assert json.loads(out.read_text(encoding="utf-8"))["bias_report"]["rows"]


def test_profile_proposes_the_layer2_declarations_without_choosing_the_favorable_value(tmp_path):
    from backend.interfaz.perfilado import propose_context

    proposal = propose_context(missingness_dataset(n=400, kind="none", seed=1).assign(resultado=lambda d: d.resultado.astype(int)))

    assert proposal["favorable_outcome"] is None and proposal["legitimate_factors"] == []
    assert proposal["_proposals"]["favorable_outcome"]["value"] is None
    assert any("favorable_outcome" in item for item in proposal["_needs_human_layer2"])
