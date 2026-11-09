"""Concordancia con otros auditores (versión corta de `evaluacion/concordancia/` y de la parte 4 de `evaluacion/validacion_publicada/`).

· Los conteos por grupo de COMPAS que publica Aequitas (Saleiro et al., 2018) salen exactos del verificador de disparidad de errores.
· La comparación con AIF360, Aequitas y pyCANON guardada en el repositorio concuerda, y el comparador detecta una discrepancia sembrada.
"""
import copy
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

from backend.capa2_verificadores.sesgos.disparidad_errores.verificador import check_error_disparity

ROOT = Path(__file__).resolve().parents[2]
CONC = ROOT / "evaluacion" / "concordancia"

AEQUITAS = {  # (TP, FP, FN, TN) publicados en el cuaderno compas_demo.ipynb de Aequitas
    "race": {"African-American": (1369, 805, 532, 990), "Asian": (6, 2, 3, 21), "Caucasian": (505, 349, 461, 1139), "Hispanic": (103, 87, 129, 318),
             "Native American": (9, 3, 1, 5), "Other": (43, 36, 90, 208)},
    "sex": {"Female": (303, 288, 195, 609), "Male": (1732, 994, 1021, 2072)},
    "age_cat": {"25 - 45": (1183, 741, 706, 1479), "Greater than 45": (213, 181, 285, 897), "Less than 25": (639, 360, 225, 305)},
}


@pytest.mark.parametrize("atributo", list(AEQUITAS))
def test_compas_conteos_de_aequitas(atributo):
    df = pd.read_csv(ROOT / "datos" / "conjuntos" / "compas.csv")
    df["riesgo"] = df["score_text"].map(lambda s: "bajo" if s == "Low" else "medio_alto")
    h = check_error_disparity(df, "riesgo", "medio_alto", "two_year_recid", 1, atributo)
    obtenido = {g["group"]: (g["true_positives"], g["false_positives"], g["real_positives"] - g["true_positives"], g["real_negatives"] - g["false_positives"])
                for g in h.measurements["groups"]}
    assert obtenido == AEQUITAS[atributo]


def _comparar():
    spec = importlib.util.spec_from_file_location("comparar", ROOT / "utilidades" / "concordancia" / "comparar.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_resultados_guardados_concuerdan():
    r = json.loads((CONC / "resultados.json").read_text(encoding="utf-8"))
    assert r["escenarios_concordantes"] == r["escenarios"] == 42


def test_el_comparador_detecta_una_discrepancia_sembrada(tmp_path):
    h = json.loads((CONC / "herramienta.json").read_text(encoding="utf-8"))
    malo = copy.deepcopy(h)
    malo["tasas"]["adult_sexo"]["grupos"][0]["rate"] += 1e-6
    malo["errores"]["compas_errores_raza"]["grupos"][1]["false_positives"] += 1
    malo["privacidad"]["oulad"]["k"] += 1
    (tmp_path / "herramienta.json").write_text(json.dumps(malo), encoding="utf-8")
    (tmp_path / "referencia.json").write_text((CONC / "referencia.json").read_text(encoding="utf-8"), encoding="utf-8")
    mod = _comparar()
    mod.OUT = tmp_path
    mod.main()
    r = json.loads((tmp_path / "resultados.json").read_text(encoding="utf-8"))
    assert {d["escenario"] for d in r["detalle"] if not d["cumple"]} == {"adult_sexo", "compas_errores_raza", "oulad"}
