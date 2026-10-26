"""Preguntas frecuentes de respuesta fija: cada una dice dónde está documentada y esos archivos existen."""
from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from backend.nucleo import rutas
from backend.interfaz.api.app import create_app
from backend.interfaz.preguntas_frecuentes import BY_ID, FAQ, answer
from backend.capa2_verificadores.privacidad.reidentificacion.verificador import K_THRESHOLD
from backend.capa2_verificadores.sesgos.disparidad_tasas.verificador import RATIO_THRESHOLD


def test_every_entry_has_a_question_an_answer_and_a_unique_id():
    assert len(BY_ID) == len(FAQ)
    for item in FAQ:
        assert item["pregunta"].strip().endswith("?") and len(item["respuesta"]) > 40 and item["donde"].strip()


@pytest.mark.parametrize("item", FAQ, ids=lambda i: i["id"])
def test_the_files_each_answer_points_to_exist(item):
    paths = re.findall(r"(?:[\w./-]+/)?[\w-]+\.(?:md|pdf|py)", item["donde"])
    assert paths
    for path in paths:
        assert (rutas.RAIZ / path).exists(), f"{item['id']}: {path} no existe"


def test_the_threshold_numbers_in_the_answer_come_from_the_code():
    text = BY_ID["umbrales"]["respuesta"]
    assert f"{RATIO_THRESHOLD:.1f}" in text and f"k = {K_THRESHOLD}" in text


def test_an_unknown_topic_lists_the_available_ones_instead_of_guessing():
    result = answer("receta de cocina")
    assert result["ok"] is False and {i["id"] for i in result["available"]} == set(BY_ID)


def test_the_topic_is_matched_ignoring_case_and_spaces():
    assert answer("  Que_Hace ")["ok"] is True


def test_the_api_serves_the_faq():
    client = TestClient(create_app())
    body = client.get("/api/faq").json()
    assert [i["id"] for i in body["faq"]] == [i["id"] for i in FAQ]
