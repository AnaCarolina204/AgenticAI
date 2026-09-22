"""Tests deterministas de las herramientas de Privacy.

`calculate_k_anonymity` es pandas puro y no depende de Presidio/spaCy, así
que corre siempre. `detect_pii_entities` sí necesita el motor de Presidio con
el modelo de spaCy en español (es_core_news_lg) -- un modelo pesado que se
descarga aparte (no es un paquete pip) y puede no estar disponible en el
sandbox de CI. Por eso esos tests se saltan explícitamente si el paquete
`presidio_analyzer` no está instalado o si el modelo de spaCy no puede
cargarse, en vez de fallar la suite completa.
"""
from __future__ import annotations

import pandas as pd
import pytest

from ethical_audit.tools.privacy_tools import calculate_k_anonymity

presidio_analyzer = pytest.importorskip("presidio_analyzer")


def _spacy_model_available(model_name: str = "es_core_news_lg") -> bool:
    try:
        import spacy
    except ImportError:
        return False
    if not spacy.util.is_package(model_name):
        return False
    try:
        spacy.load(model_name)
    except OSError:
        return False
    return True


requires_spacy_model = pytest.mark.skipif(
    not _spacy_model_available(),
    reason="Modelo spaCy 'es_core_news_lg' no instalado en este entorno "
    "(python -m spacy download es_core_news_lg).",
)


@pytest.fixture
def quasi_identifier_dataset_path(tmp_path):
    """
    3 registros comparten (age=30, gender=F, zip_code=1000) -> grupo de
    tamaño 3 (< k=5); el resto forma grupos de tamaño 1 -- k_min esperado es 1.
    """
    df = pd.DataFrame(
        {
            "age": [30, 30, 30, 40, 50, 60],
            "gender": ["F", "F", "F", "M", "M", "F"],
            "zip_code": [1000, 1000, 1000, 2000, 3000, 4000],
        }
    )
    path = tmp_path / "quasi_identifiers.csv"
    df.to_csv(path, index=False)
    return str(path)


@pytest.fixture
def k_anonymous_dataset_path(tmp_path):
    """Todos los registros comparten el mismo grupo de equivalencia -> k_min = 6."""
    df = pd.DataFrame(
        {
            "age": [30] * 6,
            "gender": ["F"] * 6,
            "zip_code": [1000] * 6,
        }
    )
    path = tmp_path / "k_anonymous.csv"
    df.to_csv(path, index=False)
    return str(path)


def test_calculate_k_anonymity_detects_small_equivalence_class(quasi_identifier_dataset_path):
    result = calculate_k_anonymity.invoke(
        {
            "dataset_reference": quasi_identifier_dataset_path,
            "quasi_identifiers": ["age", "gender", "zip_code"],
            "k_threshold": 5,
        }
    )

    assert result["metric_value"] == 1.0
    assert result["violating_records"] >= 1


def test_calculate_k_anonymity_reports_compliant_group(k_anonymous_dataset_path):
    result = calculate_k_anonymity.invoke(
        {
            "dataset_reference": k_anonymous_dataset_path,
            "quasi_identifiers": ["age", "gender", "zip_code"],
            "k_threshold": 5,
        }
    )

    assert result["metric_value"] == 6.0
    assert result["violating_records"] == 0


@pytest.fixture
def pii_text_dataset_path(tmp_path):
    df = pd.DataFrame(
        {
            "full_name": ["Maria Fernanda Gomez", "no aplica"],
            "email": ["maria.gomez@example.com", "sin correo"],
        }
    )
    path = tmp_path / "pii.csv"
    df.to_csv(path, index=False)
    return str(path)


@requires_spacy_model
def test_detect_pii_entities_flags_email_and_person(pii_text_dataset_path):
    from ethical_audit.tools.privacy_tools import detect_pii_entities

    result = detect_pii_entities.invoke(
        {"dataset_reference": pii_text_dataset_path, "text_columns": ["full_name", "email"]}
    )

    assert result["metric_name"] == "pii_exposure_rate"
    assert result["rows_with_pii"] >= 1
    assert result["total_entities_detected"] >= 1
