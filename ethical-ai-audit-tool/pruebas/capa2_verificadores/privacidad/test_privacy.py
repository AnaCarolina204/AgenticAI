"""Agente de re-identificación: validado con clases de equivalencia de tamaño CONOCIDO (la verdad se calcula a mano)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.capa2_verificadores.privacidad.reidentificacion.agente import reidentification_agent_node
from backend.esquemas.hallazgos import FindingStatus
from backend.grafo.estado import AuditState
from backend.capa2_verificadores.privacidad.reidentificacion.verificador import check_reidentification, direct_identifier_columns
from backend.capa2_verificadores.privacidad.presentacion import render_privacy_text
from utilidades.sesgo_plantado import kanon_dataset

QIS = ["zona", "franja_edad", "sexo"]


def test_k_and_the_share_of_unique_records_match_the_hand_computed_truth():
    sizes = [1, 1, 2, 4, 10, 30]  # n = 48; k = 1; 2 registros únicos; 1+1+2+4 = 8 en clases < 5
    finding = check_reidentification(kanon_dataset(sizes), QIS)
    m = finding.measurements

    assert finding.status == FindingStatus.SUPPORTED
    assert (m["rows"], m["equivalence_classes"], m["k_min"], m["unique_records"]) == (48, 6, 1, 2)
    assert m["share_unique"] == pytest.approx(2 / 48, abs=1e-4) and m["share_in_small_classes"] == pytest.approx(8 / 48, abs=1e-4)
    assert m["average_prosecutor_risk"] == pytest.approx(6 / 48, abs=1e-4) and m["max_prosecutor_risk"] == 1.0


def test_a_dataset_where_every_group_has_at_least_five_people_is_not_flagged():
    finding = check_reidentification(kanon_dataset([5, 8, 20, 40]), QIS)

    assert finding.status == FindingStatus.NOT_SUPPORTED and finding.measurements["k_min"] == 5
    assert "no garantiza" in finding.summary


def test_the_threshold_is_exactly_five():
    assert check_reidentification(kanon_dataset([4, 30]), QIS).status == FindingStatus.SUPPORTED
    assert check_reidentification(kanon_dataset([5, 30]), QIS).status == FindingStatus.NOT_SUPPORTED


def test_direct_identifiers_are_flagged_by_name_or_content_even_without_quasi_identifiers():
    df = kanon_dataset([10, 10]).assign(full_name="x", email=[f"u{i}@mail.com" for i in range(20)], contacto=[f"p{i}@mail.org" for i in range(20)])
    names = [d["column"] for d in direct_identifier_columns(df)]

    assert {"full_name", "email", "contacto"} <= set(names) and "id_fila" not in names and "zona" not in names
    finding = check_reidentification(df, [])
    assert finding.status == FindingStatus.SUPPORTED and "identifican directamente" in finding.summary


def test_a_name_column_is_matched_by_whole_words_not_substrings():
    df = pd.DataFrame({"username_len": [1, 2], "diagnostico": ["a", "b"], "domain": ["x", "y"]})

    assert direct_identifier_columns(df) == []


def test_nothing_declared_and_nothing_found_is_inconclusive_and_no_columns_are_guessed():
    finding = check_reidentification(kanon_dataset([10, 10]), [])

    assert finding.status == FindingStatus.INCONCLUSIVE and "No se eligen columnas" in finding.reason


def test_undeclared_quasi_identifier_columns_are_inconclusive():
    assert check_reidentification(kanon_dataset([10, 10]), ["no_existe"]).status == FindingStatus.INCONCLUSIVE


def test_missing_values_count_as_a_category_not_as_a_dropped_row():
    df = kanon_dataset([6, 6])
    df.loc[df.zona == "z0", "zona"] = np.nan

    finding = check_reidentification(df, QIS)

    assert finding.measurements["rows"] == 12 and finding.measurements["equivalence_classes"] == 2


def test_homogeneity_is_reported_when_a_group_shares_one_sensitive_value():
    df = kanon_dataset([10, 10, 10]).assign(diagnostico="a")  # todos igual: se revela sin identificar

    finding = check_reidentification(df, QIS, sensitive_attribute="diagnostico")

    assert finding.measurements["share_in_classes_with_one_sensitive_value"] == 1.0 and "homogeneidad" in finding.summary


def test_the_report_never_contains_personal_values():
    df = kanon_dataset([1, 1, 12]).assign(email=[f"persona{i}@correo.com" for i in range(14)])

    finding = check_reidentification(df, QIS)
    blob = finding.summary + str(finding.measurements)

    assert "persona0@correo.com" not in blob and "z0" not in blob and "e0" not in blob  # solo columnas y conteos


def test_the_node_reads_the_csv_and_the_declared_columns_as_a_list_or_a_comma_string(tmp_path):
    path = tmp_path / "d.csv"
    kanon_dataset([2, 10, 10]).to_csv(path, index=False)

    as_text = reidentification_agent_node(AuditState(dataset_reference=str(path), dataset_metadata={"quasi_identifiers": "zona, franja_edad, sexo"}))
    as_list = reidentification_agent_node(AuditState(dataset_reference=str(path), dataset_metadata={"quasi_identifiers": QIS}))

    assert as_text["findings"][0]["measurements"]["k_min"] == as_list["findings"][0]["measurements"]["k_min"] == 2
    assert as_text["findings"][0]["dimension"] == "Privacidad diferencial y anonimización" and as_text["findings"][0]["bias_type"] is None


def test_an_unreadable_dataset_is_inconclusive_not_a_crash(tmp_path):
    out = reidentification_agent_node(AuditState(dataset_reference=str(tmp_path / "no.csv"), dataset_metadata={"quasi_identifiers": QIS}))

    assert out["findings"][0]["status"] == "INCONCLUSIVE"


def test_the_privacy_section_is_rendered_only_from_privacy_findings(tmp_path):
    finding = check_reidentification(kanon_dataset([1, 12]), QIS).model_dump(mode="json")
    other = {"agent": "DISPARITY_AGENT", "dimension": "Detección y mitigación de sesgos", "status": "SUPPORTED", "summary": "x", "limits": []}

    text = render_privacy_text({"findings": [finding, other]}, technical=True)

    assert "PRIVACIDAD" in text and "k = 1" in text and "DISPARITY" not in text and "Límite" in text
    assert render_privacy_text({"findings": [other]}) == ""


# --- umbral k declarable (lo fija quien custodia los datos, NIST SP 800-188) ---

def test_a_declared_k_threshold_changes_the_verdict_and_is_recorded():
    data = kanon_dataset([5, 8, 20, 40])  # k = 5
    assert check_reidentification(data, QIS).status == FindingStatus.NOT_SUPPORTED
    strict = check_reidentification(data, QIS, k_threshold=10)

    assert strict.status == FindingStatus.SUPPORTED
    assert strict.thresholds["k_min"] == 10 and "declarado" in strict.thresholds["nota"]
    assert "umbral declarado por quien audita" in strict.summary and "k ≥ 10" in " ".join(strict.limits)


def test_the_default_threshold_is_unchanged_and_still_called_a_convention():
    finding = check_reidentification(kanon_dataset([5, 8, 20, 40]), QIS)
    assert finding.thresholds == {"k_min": 5, "nota": "convención"} and "(convención)" in finding.summary


@pytest.mark.parametrize("raw", [1, 0, -3, "abc", 2.5])
def test_an_invalid_k_threshold_is_an_explicit_error_never_ignored(raw):
    from backend.capa2_verificadores.privacidad.reidentificacion.verificador import valid_k_threshold
    with pytest.raises(ValueError):
        valid_k_threshold(raw)


def test_the_agent_turns_an_invalid_k_threshold_into_an_inconclusive_finding(tmp_path):
    path = tmp_path / "d.csv"
    kanon_dataset([5, 8, 20, 40]).to_csv(path, index=False)
    state = AuditState(dataset_reference=str(path), dataset_metadata={"quasi_identifiers": QIS, "k_threshold": "1"})
    finding = reidentification_agent_node(state)["findings"][0]
    assert finding["status"] == "INCONCLUSIVE" and "k_threshold" in finding["summary"]
