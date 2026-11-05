"""El texto de privacidad muestra el conteo de registros únicos y no redondea a 0 % cuando k = 1."""
import pandas as pd

from backend.capa3_dictamen.formato import _registros_unicos


def test_conteo_y_proporcion():
    assert _registros_unicos(90 / 7214, 90) == "90 registros únicos (1.2%)"


def test_proporcion_minima_no_se_muestra_como_cero():
    assert _registros_unicos(3 / 7214, 3) == "3 registros únicos (menos del 0.1%)"
    assert _registros_unicos(3 / 7214, 3, 2) == "3 registros únicos (0.04%)"


def test_sin_registros_unicos_es_cero():
    assert _registros_unicos(0.0, 0) == "0 registros únicos (0.0%)"


def test_sin_conteo_conserva_el_formato_anterior():
    assert _registros_unicos(0.01) == "1.0% de registros únicos"
