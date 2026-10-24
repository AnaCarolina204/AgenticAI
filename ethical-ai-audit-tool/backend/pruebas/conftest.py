"""Los tests son herméticos: ninguno debe llegar a Gemini ni a la red por tener una clave en el `.env` local.

`auditoria_etica.nucleo.llm.cliente` carga `.env` al importarse, así que la clave del desarrollador estaría disponible en
todos los tests. Los que necesitan "hay clave" la fijan con `monkeypatch.setenv` (y un cliente simulado).
"""
import pytest


@pytest.fixture(autouse=True)
def _sin_clave_de_gemini(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
