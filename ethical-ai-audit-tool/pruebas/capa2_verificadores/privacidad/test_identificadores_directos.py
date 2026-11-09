"""Detección de identificadores directos: por nombre de columna (sin falsos positivos por palabras sueltas) y por contenido."""
import pandas as pd
import pytest

from backend.nucleo.herramientas.calculo_privacidad import direct_identifier_columns


def _flagged(columns: dict) -> set[str]:
    return {d["column"] for d in direct_identifier_columns(pd.DataFrame(columns))}


@pytest.mark.parametrize("column", ["email", "mail", "user_phone", "telefono_fijo", "cedula_ciudadania", "apellidos", "nombre", "nombre_completo", "full_name", "Name", "numero_documento", "documento", "first"])
def test_nombres_que_si_identifican(column):
    assert _flagged({column: ["a", "b"]}) == {column}


@pytest.mark.parametrize("column", ["country_name", "school_name", "nombre_curso", "tipo_documento", "document_type", "email_verified", "address_type", "phone_calls_count", "last_login", "student_id", "gender"])
def test_nombres_que_no_identifican(column):
    assert _flagged({column: ["a", "b"]}) == set()


def test_deteccion_por_contenido_con_nombre_neutro():
    df = {"c1": ["3001234567", "3109876543"] * 5, "c2": [3001234567, 3109876543] * 5, "c3": ["1.020.345.678", "52.123.456"] * 5, "c4": ["192.168.0.1", "10.0.0.2"] * 5, "c5": ["a@b.co", "c@d.org"] * 5}
    assert _flagged(df) == {"c1", "c2", "c3", "c4", "c5"}


def test_numericas_comunes_no_se_marcan():
    assert _flagged({"edad": [30, 40] * 5, "ingreso": [1200.5, 3000.0] * 5, "codigo": [123456, 654321] * 5}) == set()
