"""Agente de faltantes: validado con mecanismos de faltantes SEMBRADOS (verdad conocida), sin LLM ni red."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from auditoria_etica.capa2_verificacion.sesgos.faltantes.agente import missingness_agent_node
from auditoria_etica.capa2_verificacion.sesgos.faltantes.verificador import ALPHA, check_missingness
from auditoria_etica.nucleo.hallazgos import FindingStatus
from auditoria_etica.nucleo.ontologia.estado import AuditState
from herramientas.sesgo_plantado import missingness_dataset


def _check(kind, seed=0, n=3000, sensitive="grupo", **kw):
    return check_missingness(missingness_dataset(n=n, kind=kind, seed=seed, **kw), "resultado", sensitive)


def test_random_missingness_is_not_flagged_and_false_alarms_stay_low():
    runs = 60
    flagged = sum(_check("mcar", seed=s, n=1200).status == FindingStatus.SUPPORTED for s in range(runs))

    assert flagged / runs <= ALPHA + 0.03
    assert _check("mcar", seed=0).status == FindingStatus.NOT_SUPPORTED


def test_missingness_that_depends_on_an_observed_variable_is_found_and_the_variable_is_named():
    runs = 20
    results = [_check("mar", seed=s, n=1500) for s in range(runs)]

    assert sum(r.status == FindingStatus.SUPPORTED for r in results) / runs >= 0.95
    assert results[0].measurements["top_covariate_differences"]["numeric"][0]["variable"] == "x1"
    assert results[0].measurements["signals"]["predictable_from_observed"] is True


def test_missingness_that_differs_between_groups_is_found_with_its_ratio():
    finding = _check("group", seed=1)
    group = finding.measurements["group_differential"]

    assert finding.status == FindingStatus.SUPPORTED and group["flagged"] is True
    assert (group["group_highest_missing"], group["group_lowest_missing"]) == ("B", "A")
    assert group["ratio_highest_over_lowest"] == pytest.approx(0.40 / 0.15, rel=0.15)


def test_mnar_cannot_be_detected_and_the_finding_says_so():
    """Faltan más los resultados favorables, pero eso no se ve en lo observado: el agente NO lo detecta y lo declara."""
    finding = _check("mnar", seed=2)

    assert finding.status == FindingStatus.NOT_SUPPORTED
    assert any("MNAR" in limit for limit in finding.limits) and "NO descarta" in finding.summary


def test_a_dataset_without_missing_y_is_inconclusive_because_prior_filtering_is_invisible():
    finding = _check("none")

    assert finding.status == FindingStatus.INCONCLUSIVE and "no contiene filas sin Y" in finding.reason


def test_too_few_missing_rows_is_inconclusive():
    df = missingness_dataset(n=500, kind="none")
    df.loc[:19, "resultado"] = np.nan

    finding = check_missingness(df, "resultado", "grupo")

    assert finding.status == FindingStatus.INCONCLUSIVE and "muy pocas filas" in finding.reason


def test_blank_strings_count_as_missing():
    df = missingness_dataset(n=2000, kind="mcar", seed=3)
    df["resultado"] = df.resultado.map({1.0: "1", 0.0: "0"}).fillna("  ")

    finding = check_missingness(df, "resultado", "grupo")

    assert finding.measurements["target_missing"] == int((missingness_dataset(n=2000, kind="mcar", seed=3).resultado.isna()).sum())


def test_it_works_without_a_declared_sensitive_attribute_and_says_what_it_skipped():
    finding = _check("mar", seed=4, sensitive="")

    assert finding.status == FindingStatus.SUPPORTED and finding.measurements["group_differential"] is None
    assert any("atributo protegido" in limit for limit in finding.limits)


def test_a_row_identifier_is_not_used_as_a_predictor():
    """Si faltan las primeras filas, el id las delataría; las columnas identificadoras se excluyen."""
    df = missingness_dataset(n=2000, kind="none", seed=5)
    df.loc[df.id_persona < 600, "resultado"] = np.nan

    finding = check_missingness(df, "resultado", "")

    assert finding.status == FindingStatus.NOT_SUPPORTED


def test_the_declared_target_must_exist():
    assert check_missingness(missingness_dataset(n=200), "otra", "grupo").status == FindingStatus.INCONCLUSIVE


def test_the_node_does_not_guess_and_a_missing_declaration_is_inconclusive(tmp_path):
    path = tmp_path / "d.csv"
    missingness_dataset(n=500, kind="mar").to_csv(path, index=False)

    out = missingness_agent_node(AuditState(dataset_reference=str(path), dataset_metadata={}))

    assert out["findings"][0]["status"] == "INCONCLUSIVE" and "target_column" in out["findings"][0]["reason"]


def test_the_node_reads_a_csv_end_to_end(tmp_path):
    path = tmp_path / "d.csv"
    missingness_dataset(n=3000, kind="group", seed=6).to_csv(path, index=False)

    out = missingness_agent_node(AuditState(
        dataset_reference=str(path), dataset_metadata={"target_column": "resultado", "sensitive_attribute": "grupo"}
    ))

    assert out["findings"][0]["status"] == "SUPPORTED" and out["findings"][0]["bias_type"] == "SELECTION"
