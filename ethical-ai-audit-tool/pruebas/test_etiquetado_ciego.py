"""Etiquetado ciego: la hoja no filtra las etiquetas existentes, las respuestas incompletas se rechazan y el acuerdo se calcula bien."""
from __future__ import annotations

import copy

import pytest

from utilidades import etiquetado_ciego as ec


@pytest.fixture(scope="module")
def cases():
    return ec._load_cases()


def test_the_sheet_does_not_leak_the_existing_labels_or_their_justification(cases):
    sheet = ec.render_sheet(cases)
    for case in cases:
        label = case["etiqueta_humana"]
        assert label["justificacion"] not in sheet
        assert case.get("estado_de_revision", "§§") not in sheet
    for leak in ("FRAMING=true", "HISTORICAL=true", "SELECTION=true", "=null:", "etiqueta_humana\":", "Lo único mío"):
        assert leak not in sheet


def test_the_sheet_shows_only_the_literal_quotes_of_the_auditors(cases):
    sheet = ec.render_sheet(cases)
    for case in cases:
        for quote in ec.quotes_of(case):
            assert f"> {quote}" in sheet


def test_blank_answers_are_rejected_with_every_missing_field_named(cases):
    clean, errors = ec.validate(ec.blank_answers(cases), cases)
    assert len(errors) == len(cases) * 4 and all("debe ser" in e for e in errors)


def _answers_like(cases, change=None):
    answers = {"casos": {}}
    for case in cases:
        label = case["etiqueta_humana"]
        answers["casos"][case["id"]] = {"alcance": label["alcance"], **{b: ("null" if v is None else str(v).lower()) for b, v in label["sesgos"].items()}}
    if change:
        change(answers)
    return answers


def test_identical_answers_agree_completely(cases):
    clean, errors = ec.validate(_answers_like(cases), cases)
    result = ec.agreement(cases, clean)
    assert errors == [] and result["desacuerdos"] == []
    assert all(result[k]["acuerdo"] == 1.0 for k in ("alcance", *ec.BIASES))


def test_a_changed_label_shows_up_as_one_disagreement_and_lowers_the_agreement(cases):
    cid = cases[0]["id"]

    def flip(answers):
        row = answers["casos"][cid]
        row["HISTORICAL"] = "true" if row["HISTORICAL"] != "true" else "null"

    clean, errors = ec.validate(_answers_like(cases, flip), cases)
    result = ec.agreement(cases, clean)
    assert errors == [] and result["HISTORICAL"]["acuerdo"] == 0.8
    assert result["desacuerdos"] == [{"caso": cid, "tipo": "HISTORICAL", "primera_persona": cases[0]["etiqueta_humana"]["sesgos"]["HISTORICAL"], "segunda_persona": clean[cid]["HISTORICAL"]}]


def test_an_invalid_value_or_unknown_case_is_rejected(cases):
    answers = _answers_like(cases)
    answers["casos"][cases[0]["id"]]["FRAMING"] = "tal vez"
    answers["casos"]["inventado"] = {}
    _, errors = ec.validate(answers, cases)
    assert any("FRAMING" in e for e in errors) and any("desconocidos" in e for e in errors)


def test_the_existing_labels_are_never_modified(cases):
    before = copy.deepcopy(cases)
    ec.agreement(cases, ec.validate(_answers_like(cases), cases)[0])
    assert cases == before
