"""Parte 4 de la validación con auditorías publicadas: COMPAS auditado por otros equipos (Aequitas y Chouldechova).

Criterios fijados el 2026-11-08 en `evaluacion/validacion_publicada/criterios.md` (parte 4), ANTES de ejecutar; las cifras esperadas de
abajo se copiaron de ese archivo. Todas las cantidades se leen de lo que entrega el verificador de disparidad de errores.

Uso:  python utilidades/validar_auditorias_compas.py   # escribe evaluacion/validacion_publicada/resultados_auditorias_compas.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.capa2_verificadores.sesgos.disparidad_errores.verificador import check_error_disparity  # noqa: E402

SALIDA = ROOT / "evaluacion" / "validacion_publicada"

# Caso N.1 — conteos publicados por Aequitas (TP, FP, FN, TN)
AEQUITAS = {
    "race": {"African-American": (1369, 805, 532, 990), "Asian": (6, 2, 3, 21), "Caucasian": (505, 349, 461, 1139), "Hispanic": (103, 87, 129, 318),
             "Native American": (9, 3, 1, 5), "Other": (43, 36, 90, 208)},
    "sex": {"Female": (303, 288, 195, 609), "Male": (1732, 994, 1021, 2072)},
    "age_cat": {"25 - 45": (1183, 741, 706, 1479), "Greater than 45": (213, 181, 285, 897), "Less than 25": (639, 360, 225, 305)},
}


def entre(nombre: str, valor: float, lo: float, hi: float) -> dict:
    return {"criterio": nombre, "obtenido": round(valor, 4), "esperado": f"entre {lo} y {hi}", "cumple": lo <= valor <= hi}


def cerca(nombre: str, valor: float, esperado: float, tol: float) -> dict:
    return {"criterio": nombre, "obtenido": round(valor, 4), "esperado": esperado, "tolerancia": tol, "cumple": abs(valor - esperado) <= tol}


def main() -> list[dict]:
    df = pd.read_csv(ROOT / "datos" / "conjuntos" / "compas.csv")
    df["riesgo"] = df["score_text"].map(lambda s: "bajo" if s == "Low" else "medio_alto")
    hallazgos = {a: check_error_disparity(df, "riesgo", "medio_alto", "two_year_recid", 1, a) for a in AEQUITAS}
    m = {}  # grupo -> (TP, FP, FN, TN) según el verificador
    for h in hallazgos.values():
        for g in h.measurements["groups"]:
            m[g["group"]] = (g["true_positives"], g["false_positives"], g["real_positives"] - g["true_positives"], g["real_negatives"] - g["false_positives"])
    fpr = {g: v[1] / (v[1] + v[3]) for g, v in m.items()}
    fdr = {g: v[1] / (v[0] + v[1]) for g, v in m.items()}

    n = {"caso": "COMPAS — Aequitas (Saleiro et al., 2018)", "criterios": []}
    for attr, grupos in AEQUITAS.items():
        for g, esperado in grupos.items():
            n["criterios"].append({"criterio": f"matriz de confusión {attr} = {g} (TP, FP, FN, TN)", "obtenido": list(m.get(g, ())), "esperado": list(esperado), "cumple": m.get(g) == esperado})
    c = n["criterios"]
    c += [entre("FPR afroamericanos / caucásicos «casi el doble»", fpr["African-American"] / fpr["Caucasian"], 1.8, 2.0),
          entre("FPR < 25 / 25-45 «1,6 veces»", fpr["Less than 25"] / fpr["25 - 45"], 1.55, 1.65),
          cerca("FDR mujeres / hombres «1,34 veces»", fdr["Female"] / fdr["Male"], 1.34, 0.01),
          entre("FDR afroamericanos / caucásicos «justo» (τ = 0,8)", fdr["African-American"] / fdr["Caucasian"], 0.8, 1.25),
          entre("FPR mujeres / hombres «justo» (τ = 0,8)", fpr["Female"] / fpr["Male"], 0.8, 1.25)]
    for attr, esperado in (("race", "SUPPORTED"), ("age_cat", "SUPPORTED"), ("sex", "NOT_SUPPORTED")):
        c.append({"criterio": f"veredicto de disparidad de errores por {attr} = {esperado}", "obtenido": hallazgos[attr].status.value, "esperado": esperado,
                  "cumple": hallazgos[attr].status.value == esperado})
    n["veredictos"] = {a: {"status": h.status.value, "summary": h.summary} for a, h in hallazgos.items()}

    o = {"caso": "COMPAS — Chouldechova (2017)", "criterios": []}
    c = o["criterios"]
    total = sum(sum(v) for g, v in m.items() if g in AEQUITAS["race"])
    neg, bla = m["African-American"], m["Caucasian"]
    c.append(entre("afroamericanos o caucásicos (% del total)", 100 * (sum(neg) + sum(bla)) / total, 84.5, 85.5))
    c.append(cerca("reincidencia, negros (%)", 100 * (neg[0] + neg[2]) / sum(neg), 51, 0.5))
    c.append(cerca("reincidencia, blancos (%)", 100 * (bla[0] + bla[2]) / sum(bla), 39, 0.5))
    # Regresión logística de «falso positivo» (FP frente a TN) sobre raza, solo con quienes no reinciden: solución cerrada
    intercepto = math.log(bla[1] / bla[3])
    coef = math.log((neg[1] / neg[3]) / (bla[1] / bla[3]))
    ee_int = math.sqrt(1 / bla[1] + 1 / bla[3])
    ee_coef = math.sqrt(1 / bla[1] + 1 / bla[3] + 1 / neg[1] + 1 / neg[3])
    c += [cerca("tabla 3: intercepto", intercepto, -1.183, 0.0005), cerca("tabla 3: coeficiente raceBlack", coef, 0.976, 0.0005),
          cerca("tabla 3: error estándar del intercepto", ee_int, 0.061, 0.0005), cerca("tabla 3: error estándar de raceBlack", ee_coef, 0.077, 0.0005),
          entre("razón de odds de recibir riesgo alto sin reincidir «2,6»", math.exp(coef), 2.55, 2.65)]
    return [n, o]


if __name__ == "__main__":
    res = main()
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "resultados_auditorias_compas.json").write_text(json.dumps(res, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    for r in res:
        print("\n==", r["caso"])
        for c in r["criterios"]:
            print(("OK   " if c["cumple"] else "FALLA"), c["criterio"], "→", c["obtenido"], "(esperado", c["esperado"], ")")
    total = [c for r in res for c in r["criterios"]]
    print(f"\n{sum(c['cumple'] for c in total)} de {len(total)} criterios cumplidos")
