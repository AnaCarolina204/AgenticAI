"""Extensión del análisis de sensibilidad (ver las enmiendas 1 y 2 de `evaluacion/sensibilidad_umbrales/plan.md`).

Parte D corregida: aviso de «etiquetas selectivas» de la disparidad de errores con la brecha de faltantes sembrada.
Parte G (no estaba en el plan; añadida tras ver que la parte E no discriminaba): faltantes con efectos débiles sembrados.
Datos sintéticos: la verdad se conoce por construcción, no son independientes.

Uso:  python utilidades/sensibilidad_umbrales_ext.py     # escribe evaluacion/sensibilidad_umbrales/resultados_ext.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "utilidades"))
from sensibilidad_umbrales import E, F, SALIDA, compas_dos, parches  # noqa: E402


def parte_d():
    base = compas_dos().copy()
    out = {}
    for gap in (0.05, 0.15, 0.25, 0.35):
        rng = np.random.default_rng(0)
        d = base.copy()
        fav = (d["decision"] == "riesgo_bajo").to_numpy()
        d.loc[rng.random(len(d)) < np.where(fav, 0.10 + gap, 0.10), "reincidio_2_anios"] = np.nan
        fila = {}
        for umbral in (0.10, 0.20, 0.30):
            with parches((E, "MISSING_GAP_SELECTIVE", umbral)):
                f = E.check_error_disparity(d, "decision", "riesgo_bajo", "reincidio_2_anios", "no", "race")
                fila[f"aviso_con_umbral_{umbral}"] = any("trata los resultados con mucha cautela" in x for x in f.limits)
                mm = f.measurements["ground_truth_missing_by_decision"]
        fila["brecha_medida"] = round(abs(mm["favorable"] - mm["no_favorable"]), 3)
        out[str(gap)] = fila
        print(f"  D · brecha sembrada +{gap}: {fila}")
    return out


def faltantes_debil(n, p_a, p_b, seed):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"id_persona": range(n), "grupo": rng.choice(["A", "B"], n), "x1": rng.normal(size=n), "x2": rng.choice(["u", "v", "w"], n)})
    y = (rng.random(n) < 0.5).astype(float)
    df["resultado"] = np.where(rng.random(n) < np.where(df.grupo == "B", p_b, p_a), np.nan, y)
    return df


def parte_g():
    filas = []
    print("  G · faltantes con efecto débil (A siempre 20 %); detección en 20 semillas, n = 3000")
    for p_b in (0.20, 0.25, 0.30, 0.35):
        for rr in (1.10, 1.25, 1.50):
            for auc in (0.55, 0.60, 0.65):
                with parches((F, "RATE_RATIO", rr), (F, "AUC_THRESHOLD", auc)):
                    det = np.mean([F.check_missingness(faltantes_debil(3000, 0.20, p_b, s), "resultado", "grupo").status.value == "SUPPORTED" for s in range(20)])
                filas.append({"faltantes_B": p_b, "razon_real": round(p_b / 0.20, 2), "RATE_RATIO": rr, "AUC": auc, "deteccion": float(det)})
    print("| faltantes en B | razón real | RATE_RATIO | AUC | detección |\n|---|---|---|---|---|")
    for r in filas:
        print(f"| {r['faltantes_B']} | {r['razon_real']} | {r['RATE_RATIO']} | {r['AUC']} | {r['deteccion']:.2f} |")
    return filas


if __name__ == "__main__":
    res = {"parte_d_corregida": parte_d(), "parte_g_efectos_debiles": parte_g()}
    (SALIDA / "resultados_ext.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
