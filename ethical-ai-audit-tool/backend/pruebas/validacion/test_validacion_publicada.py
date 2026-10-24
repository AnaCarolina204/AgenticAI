"""Los verificadores reproducen lo publicado (ver evaluacion/validacion_publicada/criterios.md). Se omite si no se descargaron los datos."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend" / "herramientas"))
pytestmark = pytest.mark.skipif(not (ROOT / "evaluacion/fuentes/compas").exists(), reason="datos públicos no descargados")


def _fallos(caso):
    return [c["criterio"] for c in caso["criterios"] if not c["cumple"] and not c.get("criterio_original")]


def test_compas_reproduce_propublica():
    import validar_publicadas as v
    for caso in v.casos_compas():
        assert _fallos(caso) == []


def test_berkeley_reproduce_publicado():
    import validar_publicadas as v
    assert _fallos(v.caso_berkeley()) == []


def test_berkeley_resumen_no_se_contradice():
    import validar_publicadas as v
    texto = v.caso_berkeley()["conditional_disparity"]["summary"]
    assert "se invierte" in texto and "NO se reduce" not in texto
