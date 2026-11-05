"""Análisis de sensibilidad de los umbrales de la Capa 2 que son criterio del autor o convención sin fuente.

El plan (qué umbrales, qué banda, qué se reporta) está en `evaluacion/sensibilidad_umbrales/plan.md` y se fijó ANTES de ejecutar.
No les da fuente: muestra de qué umbrales dependen las conclusiones. Los datos reales son los de las validaciones con auditorías
publicadas; los sintéticos, de `utilidades/sesgo_plantado.py` (verdad sembrada, no independientes).

Uso:  python utilidades/sensibilidad_umbrales.py     # escribe evaluacion/sensibilidad_umbrales/resultados.json
"""
from __future__ import annotations

import contextlib
import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "utilidades"))
from sesgo_plantado import conditional_dataset, missingness_dataset  # noqa: E402
from validar_lequy import cargar_bank, cargar_communities, cargar_credit_card, cargar_dutch, cargar_ricci  # noqa: E402
from validar_publicadas import preparar_berkeley, preparar_compas  # noqa: E402

T = importlib.import_module("backend.capa2_verificadores.sesgos.disparidad_tasas.verificador")
C = importlib.import_module("backend.capa2_verificadores.sesgos.condicionada.verificador")
E = importlib.import_module("backend.capa2_verificadores.sesgos.disparidad_errores.verificador")
F = importlib.import_module("backend.capa2_verificadores.sesgos.faltantes.verificador")

SALIDA = ROOT / "evaluacion" / "sensibilidad_umbrales"
LETRA = {"SUPPORTED": "S", "NOT_SUPPORTED": "N", "INCONCLUSIVE": "I"}
RAZONES = [0.6, 0.7, 0.75, 0.8, 0.85, 0.9]
MINIMOS = [10, 30, 100, 300]
FILAS_PARAM = [5, 10, 20]


@contextlib.contextmanager
def parches(*pares):
    antes = [(m, n, getattr(m, n)) for m, n, _ in pares]
    for m, n, v in pares:
        setattr(m, n, v)
    try:
        yield
    finally:
        for m, n, v in antes:
            setattr(m, n, v)


# --- los hallazgos de las validaciones con auditorías publicadas (los mismos datos y declaraciones que en criterios.md) -----------
_cache: dict = {}


def datos(clave, cargador):
    if clave not in _cache:
        _cache[clave] = cargador()
    return _cache[clave]


def compas():
    return datos("compas", lambda: preparar_compas(False))


def compas_dos():
    d = compas()
    return d[d["race"].isin(["African-American", "Caucasian"])]


CASOS = [
    ("COMPAS · errores (afroamericanos y blancos)", "errores", lambda: E.check_error_disparity(compas_dos(), "decision", "riesgo_bajo", "reincidio_2_anios", "no", "race")),
    ("COMPAS · disparidad (todas las razas)", "tasas", lambda: T.check_disparity(compas(), "decision", "race", "riesgo_bajo")),
    ("Berkeley · disparidad", "tasas", lambda: T.check_disparity(datos("berk", preparar_berkeley), "Admit", "Gender", "Admitted")),
    ("Berkeley · condicionada por departamento", "cond", lambda: C.check_conditional_disparity(datos("berk", preparar_berkeley), "Admit", "Gender", "Admitted", ["Dept"])),
    ("Dutch · disparidad", "tasas", lambda: T.check_disparity(datos("dutch", cargar_dutch), "ocupacion", "sexo", "alto")),
    ("Dutch · condicionada por educación y situación económica", "cond", lambda: C.check_conditional_disparity(datos("dutch", cargar_dutch), "ocupacion", "sexo", "alto", ["edu_level", "economic_status"])),
    ("Credit Card · disparidad por sexo", "tasas", lambda: T.check_disparity(datos("cc", cargar_credit_card), "pago", "sexo", "no_impago")),
    ("Communities · disparidad por raza de la comunidad", "tasas", lambda: T.check_disparity(datos("com", cargar_communities), "crimen", "comunidad", "bajo")),
    ("Ricci · disparidad", "tasas", lambda: T.check_disparity(datos("ric", cargar_ricci), "aprobo", "grupo", "si")),
    ("Bank · condicionada, estado civil", "cond", lambda: C.check_conditional_disparity(datos("bank", cargar_bank), "y", "estado_civil_binario", "yes", ["poutcome", "month", "duracion_cat"])),
    ("Bank · condicionada, edad", "cond", lambda: C.check_conditional_disparity(datos("bank", cargar_bank), "y", "grupo_edad", "yes", ["poutcome", "month", "duracion_cat"])),
]


def observado(kind, f):
    m = f.measurements
    try:
        if kind == "tasas":
            return round(m["ratio_lowest_over_highest"], 3)
        if kind == "cond":
            return round(m["standardized_rates"]["ratio"], 3)
        if kind == "errores":
            return {"oportunidad": round(m["equal_opportunity"]["ratio_lowest_over_highest"], 3), "fpr": round(m["false_positive_comparison"]["ratio_lowest_over_highest"], 3)}
    except (KeyError, TypeError):
        return None
    return None


def barrido(nombre, valores, pares_de):
    """Corre todos los casos con cada valor del umbral. Devuelve {caso: {valor: estado}}."""
    out = {c: {} for c, _, _ in CASOS}
    for v in valores:
        with parches(*pares_de(v)):
            for caso, kind, fn in CASOS:
                out[caso][v] = LETRA[fn().status.value]
    return out


def tabla(res, valores):
    lineas = ["| Hallazgo | " + " | ".join(str(v) for v in valores) + " | ¿Cambia en la banda? |", "|---|" + "---|" * (len(valores) + 1)]
    for caso, estados in res.items():
        cambia = len({estados[v] for v in valores}) > 1
        lineas.append(f"| {caso} | " + " | ".join(estados[v] for v in valores) + f" | {'**sí**' if cambia else 'no'} |")
    return "\n".join(lineas)


def main():
    out = {}
    print("== Valores observados (con los umbrales actuales)")
    obs = {}
    for caso, kind, fn in CASOS:
        f = fn()
        obs[caso] = {"estado": LETRA[f.status.value], "observado": observado(kind, f)}
        print(f"  {caso}: {obs[caso]}")
    out["observados"] = obs

    # A. razón de tasas
    a = barrido("razon", RAZONES, lambda v: [(T, "RATIO_THRESHOLD", v), (C, "RATIO_THRESHOLD", v), (E, "RATIO_THRESHOLD", v)])
    out["razon"] = {c: {str(k): s for k, s in e.items()} for c, e in a.items()}
    print("\n== A. Razón de tasas (S = SUPPORTED, N = NOT_SUPPORTED, I = INCONCLUSIVE)\n" + tabla(a, RAZONES))
    banda = [0.7, 0.75, 0.8, 0.85, 0.9]
    out["razon_fragiles_en_banda_0.7_0.9"] = [c for c, e in a.items() if len({e[v] for v in banda}) > 1]

    # B. mínimo de casos por grupo
    b = barrido("minimo", MINIMOS, lambda v: [(T, "MIN_GROUP_SIZE", v), (C, "MIN_GROUP_SIZE", v), (E, "MIN_GROUP_SIZE", v)])
    out["min_grupo"] = {c: {str(k): s for k, s in e.items()} for c, e in b.items()}
    print("\n== B. Mínimo de casos por grupo\n" + tabla(b, MINIMOS))

    # C. filas por parámetro (solo condicionada)
    CASOS_C = [x for x in CASOS if x[1] == "cond"]
    c_res = {}
    for caso, _, fn in CASOS_C:
        c_res[caso] = {}
        for v in FILAS_PARAM:
            with parches((C, "MIN_ROWS_PER_PARAMETER", v)):
                c_res[caso][v] = LETRA[fn().status.value]
    out["filas_por_parametro"] = {c: {str(k): s for k, s in e.items()} for c, e in c_res.items()}
    print("\n== C. Filas por parámetro (condicionada)\n" + tabla(c_res, FILAS_PARAM))

    # D. avisos de la disparidad de errores
    print("\n== D. Avisos de la disparidad de errores (COMPAS)")
    d_out = {}
    for v in (0.02, 0.05, 0.10):
        with parches((E, "PREVALENCE_GAP_NOTE", v)):
            f = CASOS[0][2]()
            d_out[f"aviso_prevalencias_{v}"] = any("Chouldechova" in x for x in f.limits)
    print("  aviso de prevalencias (brecha real 0,12):", d_out)
    base = compas_dos().copy()
    rng = np.random.default_rng(0)
    d_sel = {}
    for gap in (0.05, 0.15, 0.25, 0.35):
        d = base.copy()
        fav = (d["decision"] == "riesgo_bajo").to_numpy()
        p = np.where(fav, 0.10 + gap, 0.10)
        d.loc[rng.random(len(d)) < p, "reincidio_2_anios"] = np.nan
        fila = {"brecha_real_de_faltantes": None}
        for umbral in (0.10, 0.20, 0.30):
            with parches((E, "MISSING_GAP_SELECTIVE", umbral)):
                f = E.check_error_disparity(d, "decision", "riesgo_bajo", "reincidio_2_anios", "no", "race")
                fila[f"aviso_con_umbral_{umbral}"] = any("trata los resultados con mucha cautela" in x for x in f.limits)
                mm = f.measurements.get("ground_truth_missing_by_decision")
        fila["brecha_real_de_faltantes"] = round(abs(mm["favorable"] - mm["no_favorable"]), 3) if mm else None
        d_sel[str(gap)] = fila
        print(f"  faltantes sembrados +{gap}: {fila}")
    out["avisos_errores"] = {"prevalencias": d_out, "etiquetas_selectivas_sembradas": d_sel}

    # E. faltantes con datos sintéticos
    print("\n== E. Faltantes (sintéticos, 20 semillas): falsas alarmas (none, mcar) y potencia (group, mar)")
    semillas = range(20)
    e_out = []
    for auc in (0.55, 0.60, 0.65):
        for rr in (1.10, 1.25, 1.50):
            for mc in (30, 50, 100):
                with parches((F, "AUC_THRESHOLD", auc), (F, "RATE_RATIO", rr), (F, "MIN_CASES", mc)):
                    tasa = {}
                    for kind in ("mcar", "group", "mar"):
                        hits = sum(F.check_missingness(missingness_dataset(n=3000, kind=kind, seed=s), "resultado", "grupo").status.value == "SUPPORTED" for s in semillas)
                        tasa[kind] = hits / len(list(semillas))
                e_out.append({"AUC": auc, "razon": rr, "minimo": mc, "falsas_alarmas_mcar": tasa["mcar"], "potencia_group": tasa["group"], "potencia_mar": tasa["mar"]})
    out["faltantes"] = e_out
    print("| AUC | razón | mínimo | falsas alarmas (mcar) | potencia (group) | potencia (mar) |\n|---|---|---|---|---|---|")
    for r in e_out:
        mark = " ← actual" if (r["AUC"], r["razon"], r["minimo"]) == (0.60, 1.25, 50) else ""
        print(f"| {r['AUC']} | {r['razon']} | {r['minimo']} | {r['falsas_alarmas_mcar']:.2f} | {r['potencia_group']:.2f} | {r['potencia_mar']:.2f} |{mark}")

    # F. razón estandarizada con efecto condicional sembrado
    print("\n== F. Condicionada con efecto directo sembrado (verdad conocida)")
    f_out = []
    for ge in (-0.1, -0.2, -0.4, -0.6, -0.9):
        df, verdad = conditional_dataset(n_per_group=3000, mechanism="direct", seed=1, group_effect=ge)
        fila = {"efecto_log_odds": ge, "verdad": {k: round(float(v), 3) for k, v in verdad.items()} if isinstance(verdad, dict) else verdad}
        for th in (0.7, 0.8, 0.9):
            with parches((C, "RATIO_THRESHOLD", th)):
                f = C.check_conditional_disparity(df, "resultado", "grupo", 1, ["formacion"])
                fila[f"estado_con_{th}"] = LETRA[f.status.value]
                fila["razon_medida"] = observado("cond", f)
        f_out.append(fila)
        print(" ", fila)
    out["condicionada_sembrada"] = f_out

    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "resultados.json").write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
