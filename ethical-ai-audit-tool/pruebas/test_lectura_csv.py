"""Lectura de CSV tolerante: codificación y separador como los exporta Excel en español."""
import pandas as pd
import pytest

from backend.nucleo.herramientas.lectura_csv import leer_csv

TEXTO = "nombre,género,aprobado\nJosé,F,1\nMaría,M,0\nPeña,F,1\n"


def _escribir(tmp_path, contenido: bytes, nombre="d.csv"):
    p = tmp_path / nombre
    p.write_bytes(contenido)
    return p


@pytest.mark.parametrize("codificacion", ["utf-8", "utf-8-sig", "cp1252", "latin-1"])
def test_lee_las_codificaciones_habituales_de_excel(tmp_path, codificacion):
    df = leer_csv(_escribir(tmp_path, TEXTO.encode(codificacion)))
    assert list(df.columns) == ["nombre", "género", "aprobado"]
    assert df["nombre"].tolist() == ["José", "María", "Peña"]


@pytest.mark.parametrize("separador", [";", "\t", "|"])
def test_detecta_el_separador(tmp_path, separador):
    df = leer_csv(_escribir(tmp_path, TEXTO.replace(",", separador).encode("utf-8")))
    assert list(df.columns) == ["nombre", "género", "aprobado"] and len(df) == 3


def test_una_coma_decimal_no_cambia_el_separador(tmp_path):
    df = leer_csv(_escribir(tmp_path, "a;b\n1,5;2\n3,5;4\n".encode()))
    assert list(df.columns) == ["a", "b"]


def test_acepta_los_parametros_de_pandas(tmp_path):
    assert len(leer_csv(_escribir(tmp_path, TEXTO.encode()), nrows=1)) == 1
    assert list(leer_csv(_escribir(tmp_path, TEXTO.encode()), nrows=0).columns) == ["nombre", "género", "aprobado"]


def test_un_archivo_vacio_sigue_fallando_con_el_error_de_pandas(tmp_path):
    with pytest.raises(pd.errors.EmptyDataError):
        leer_csv(_escribir(tmp_path, b""))


def test_un_archivo_binario_se_rechaza(tmp_path):
    with pytest.raises(ValueError, match="no parece un CSV"):
        leer_csv(_escribir(tmp_path, b"\x89PNG\r\n\x1a\n\x00\x00binario"))
