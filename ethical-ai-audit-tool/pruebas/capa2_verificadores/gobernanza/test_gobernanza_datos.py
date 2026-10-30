"""Gobernanza de los datos (Reglamento (UE) 2024/1689, art. 10(2), letras a a h): evidencia presente en la auditoría, con cita textual. Herméticos."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from backend.capa2_verificadores.gobernanza.verificador import check_governance, data_governance_evidence
from backend.nucleo import rutas
from backend.nucleo.art10_2 import ART_10_2


def _f(agent, status="SUPPORTED"):
    return {"agent": agent, "dimension": "Detección y mitigación de sesgos", "status": status, "summary": agent, "limits": []}


def _nivel(practicas):
    return {p["letter"]: p["evidence"] for p in practicas}


def test_las_ocho_practicas_traen_su_cita_textual_del_reglamento():
    corpus = Path(rutas.RAIZ) / "datos" / "normas" / "normativas" / "texto_limpio" / "ReglamentoIAUE.md"
    if not corpus.exists():
        pytest.skip("el texto del Reglamento no está instalado")
    texto = re.sub(r"\s+", " ", corpus.read_text(encoding="utf-8"))
    assert list(ART_10_2) == list("abcdefgh")
    for letra, info in ART_10_2.items():
        assert re.sub(r"\s+", " ", info["quote"]) in texto, f"la cita de la letra {letra}) no está en el Reglamento"


def test_sin_nada_declarado_ni_verificadores_no_hay_evidencia():
    nivel = _nivel(data_governance_evidence({}, [], None))
    assert set(nivel.values()) == {"sin evidencia"} and list(nivel) == list("abcdefgh")


def test_la_evidencia_sale_de_lo_declarado_y_de_los_verificadores_que_corrieron():
    metadata = {"intended_objective": "decidir", "target_description": "aprobación histórica", "data_origin": "registros", "dataset_original_purpose": "admisiones",
                "cleaning_applied": "se eliminaron filas", "known_limitations": "solo seis departamentos"}
    hallazgos = [_f("DISPARITY_AGENT"), _f("MISSINGNESS_AGENT"), _f("ERROR_DISPARITY_AGENT", "INCONCLUSIVE")]
    nivel = _nivel(data_governance_evidence(metadata, hallazgos, {"bias_hypotheses": [{"bias_type": "FRAMING"}]}))
    assert nivel == {"a": "presente", "b": "presente", "c": "presente", "d": "presente", "e": "parcial", "f": "presente", "g": "parcial", "h": "presente"}


def test_un_verificador_inconcluyente_no_cuenta_como_evidencia():
    nivel = _nivel(data_governance_evidence({}, [_f("DISPARITY_AGENT", "INCONCLUSIVE")], None))
    assert nivel["f"] == "sin evidencia" and nivel["e"] == "sin evidencia" and nivel["g"] == "sin evidencia"


def test_el_hallazgo_la_muestra_sin_cambiar_su_estado():
    base = check_governance({}, [], None)
    f = check_governance({"data_origin": "registros"}, [_f("DISPARITY_AGENT")], {"bias_hypotheses": []})
    assert f.status == base.status
    assert [p["letter"] for p in f.measurements["data_governance"]] == list("abcdefgh")
    assert "art. 10(2)" in f.summary and "no cumplimiento" in f.summary
    assert "evidencia PRESENTE" in " ".join(f.limits)
