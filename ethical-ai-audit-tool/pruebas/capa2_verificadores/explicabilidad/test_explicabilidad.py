"""Módulo opcional de explicabilidad: documentación del dataset y huella de la auditoría. Herméticos (sin Gemini ni red)."""
from __future__ import annotations

import hashlib
import subprocess
from unittest.mock import patch

import pandas as pd

from backend.capa2_verificadores.explicabilidad import verificador
from backend.capa2_verificadores.explicabilidad.agente import explainability_agent_node
from backend.capa2_verificadores.explicabilidad.verificador import check_explainability, code_version
from backend.esquemas.contexto import DIM_XAI
from backend.grafo.estado import AuditState

DOCUMENTADO = {"intended_objective": "decidir admisiones", "data_origin": "registros de la oficina de admisiones, 1973", "known_limitations": "solo seis departamentos",
               "dataset_creator": "Oficina de admisiones", "dataset_funder": "Universidad", "dataset_source_reference": "Bickel et al., 1975",
               "collection_consent": "no aplica, datos administrativos", "collection_ethics_review": "no hubo", "dataset_unsuitable_uses": "decisiones individuales"}


def _csv(tmp_path):
    path = tmp_path / "d.csv"
    pd.DataFrame({"a": [1, 2, 3, 4], "b": ["x", "y", "x", "y"]}).to_csv(path, index=False)
    return path


def test_con_todas_las_secciones_no_se_observa_brecha(tmp_path):
    path = _csv(tmp_path)

    f = check_explainability(pd.read_csv(path), DOCUMENTADO, str(path))

    assert f.status.value == "NOT_SUPPORTED" and f.dimension == DIM_XAI
    assert next(c for c in f.measurements["criteria"] if c["key"] == "transparency")["status"] == "completa"


def test_si_faltan_secciones_las_nombra_y_no_las_inventa(tmp_path):
    path = _csv(tmp_path)

    f = check_explainability(pd.read_csv(path), {"intended_objective": "decidir"}, str(path))

    assert f.status.value == "SUPPORTED"
    assert "origen y recolección" in f.summary and "limitaciones conocidas" in f.summary
    assert next(c for c in f.measurements["criteria"] if c["key"] == "transparency")["status"] == "incompleta"


def test_la_composicion_se_saca_del_csv_aunque_no_se_declare_nada(tmp_path):
    path = _csv(tmp_path)

    f = check_explainability(pd.read_csv(path), {}, str(path))

    secciones = {s["section"]: s["filled"] for s in f.measurements["documentation_sections"]}
    assert secciones["composición"] is True and secciones["motivación"] is False


def test_la_huella_es_el_sha256_del_archivo_con_sus_filas_y_columnas(tmp_path):
    path = _csv(tmp_path)

    record = check_explainability(pd.read_csv(path), DOCUMENTADO, str(path)).measurements["audit_record"]

    assert record["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert (record["rows"], record["columns"], record["bytes"]) == (4, 2, path.stat().st_size)


def test_el_registro_guarda_los_umbrales_y_cuantos_son_criterio_del_autor(tmp_path):
    path = _csv(tmp_path)

    snapshot = check_explainability(pd.read_csv(path), DOCUMENTADO, str(path)).measurements["audit_record"]["thresholds"]

    assert snapshot["values"]["razon_de_tasas"] == 0.8 and snapshot["values"]["k_anonimato"] == 5
    assert snapshot["provenance_counts"]["criterio_autor"] >= 1


def test_confianza_del_usuario_y_explicabilidad_propia_salen_no_evaluables_con_el_motivo(tmp_path):
    path = _csv(tmp_path)

    criterios = {c["key"]: c for c in check_explainability(pd.read_csv(path), DOCUMENTADO, str(path)).measurements["criteria"]}

    assert criterios["user_trust"]["status"] == criterios["own_explainability"]["status"] == "no_evaluable"
    assert "modelo entrenado" in criterios["own_explainability"]["detail"]


def test_sin_git_la_version_del_codigo_es_none_y_no_se_inventa():
    with patch.object(verificador.subprocess, "run", side_effect=FileNotFoundError):
        assert code_version() is None
    with patch.object(verificador.subprocess, "run", side_effect=subprocess.TimeoutExpired("git", 3)):
        assert code_version() is None


def test_el_nodo_omite_si_el_modulo_esta_desconectado(tmp_path):
    state = AuditState(dataset_reference=str(_csv(tmp_path)), dataset_metadata=DOCUMENTADO, optional_modules={"explainability": False, "governance": True})

    assert explainability_agent_node(state) == {}


def test_el_nodo_entrega_un_hallazgo_json_estricto_si_esta_conectado(tmp_path):
    import json

    state = AuditState(dataset_reference=str(_csv(tmp_path)), dataset_metadata=DOCUMENTADO, optional_modules={"explainability": True, "governance": False})

    finding = explainability_agent_node(state)["findings"][0]

    json.dumps(finding, allow_nan=False)
    assert finding["agent"] == "EXPLAINABILITY_AGENT"


def test_un_csv_ilegible_es_inconcluyente_y_lo_dice(tmp_path):
    state = AuditState(dataset_reference=str(tmp_path / "no_existe.csv"), dataset_metadata=DOCUMENTADO, optional_modules={"explainability": True, "governance": False})

    finding = explainability_agent_node(state)["findings"][0]

    assert finding["status"] == "INCONCLUSIVE" and finding["reason"]
