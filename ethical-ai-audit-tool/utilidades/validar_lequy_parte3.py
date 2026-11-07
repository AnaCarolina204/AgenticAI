"""Parte 3 de la validación con auditorías publicadas: seis conjuntos más de Le Quy et al. (2022).

Criterios fijados el 2026-11-06 en `evaluacion/validacion_publicada/criterios.md` (parte 3), ANTES de ejecutar; las cifras
esperadas de abajo se copiaron de ese archivo. Datos: versiones limpias publicadas por los autores
(github.com/tailequy/fairness_dataset, carpeta experiments/data), en `evaluacion/fuentes/lequy/` (ignorada por git).

Uso:  python utilidades/validar_lequy_parte3.py   # escribe evaluacion/validacion_publicada/resultados_lequy_parte3.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "utilidades"))
from backend.capa2_verificadores.sesgos.disparidad_tasas.verificador import check_disparity  # noqa: E402
from validar_lequy import check, estado, exacto, resumen, tasa_favorable  # noqa: E402

FUENTES = ROOT / "evaluacion" / "fuentes" / "lequy"
SALIDA = ROOT / "evaluacion" / "validacion_publicada"


def par(nombre: str, conteos: dict, esperado: tuple[int, int]) -> dict:
    """Valida un par de tamaños sin fijar cuál grupo es cuál (cuando la fuente es ambigua)."""
    obtenido = sorted(conteos.values(), reverse=True)
    return {"criterio": nombre, "obtenido": obtenido, "esperado": sorted(esperado, reverse=True), "cumple": obtenido == sorted(esperado, reverse=True)}


def razon(h) -> float:
    return float(h.measurements["ratio_lowest_over_highest"])


# ---------------------------------------------------------------- H. German credit
def german() -> dict:
    df = pd.read_csv(FUENTES / "german" / "german_data_credit.csv")
    df["edad_grupo"] = df["age"].map(lambda a: "<=25" if a <= 25 else ">25")
    df["clase"] = df["class-label"].map({1: "bueno", 0: "malo"})
    out = {"caso": "German credit (Le Quy §3.1.3)", "criterios": []}
    c = out["criterios"]
    c += [exacto("filas", len(df), 1000), exacto("hombres", (df.sex == "male").sum(), 690), exacto("mujeres", (df.sex == "female").sum(), 310),
          exacto("<= 25 años", (df.edad_grupo == "<=25").sum(), 190), exacto("> 25 años", (df.edad_grupo == ">25").sum(), 810),
          exacto("bueno", (df.clase == "bueno").sum(), 700)]
    hs = check_disparity(df, "clase", "sex", "bueno", "male")
    he = check_disparity(df, "clase", "edad_grupo", "bueno", ">25")
    c += [check("malo, mujeres (%)", 100 - tasa_favorable(hs, "female"), 35.2, 0.1, "%"), check("malo, hombres (%)", 100 - tasa_favorable(hs, "male"), 27.7, 0.1, "%"),
          check("malo, <= 25 (%)", 100 - tasa_favorable(he, "<=25"), 42.1, 0.1, "%"), check("malo, > 25 (%)", 100 - tasa_favorable(he, ">25"), 27.2, 0.1, "%"),
          estado("disparidad por sexo = NOT_SUPPORTED", hs, "NOT_SUPPORTED"), estado("disparidad por edad = SUPPORTED", he, "SUPPORTED", "razón publicada ≈ 0,795, a 0,005 del umbral")]
    out["disparidad_sexo"] = {**resumen(hs), "razon": razon(hs)}
    out["disparidad_edad"] = {**resumen(he), "razon": razon(he)}
    return out


# ---------------------------------------------------------------- I. Law school
def law() -> dict:
    df = pd.read_csv(FUENTES / "law_school" / "law_school_clean.csv")
    df["aprueba"] = df["pass_bar"].map({1.0: "si", 0.0: "no"})
    out = {"caso": "Law school (Le Quy)", "criterios": []}
    c = out["criterios"]
    c += [exacto("filas", len(df), 20798), exacto("hombres (male = 1)", (df.male == 1).sum(), 11675), exacto("mujeres (male = 0)", (df.male == 0).sum(), 9123),
          exacto("blancos", (df.race == "White").sum(), 17491), exacto("no blancos", (df.race == "Non-White").sum(), 3307),
          exacto("blancos que aprueban", ((df.race == "White") & (df.aprueba == "si")).sum(), 16114)]
    h = check_disparity(df, "aprueba", "race", "si", "White")
    c += [check("aprobación, blancos (%)", tasa_favorable(h, "White"), 92.1, 0.1, "%"), check("aprobación, no blancos (%)", tasa_favorable(h, "Non-White"), 72.3, 0.1, "%"),
          check("razón de disparidad", razon(h), 0.785, 0.005), estado("disparidad por raza = SUPPORTED", h, "SUPPORTED"),
          check("razón aprueba : no aprueba", (df.aprueba == "si").sum() / (df.aprueba == "no").sum(), 8.07, 0.02)]
    out["disparidad_raza"] = {**resumen(h), "razon": razon(h)}
    return out


# ---------------------------------------------------------------- J. OULAD
def oulad() -> dict:
    df = pd.read_csv(FUENTES / "oulad" / "oulad_clean.csv")
    out = {"caso": "OULAD (Le Quy §3.4.2)", "criterios": []}
    c = out["criterios"]
    c += [exacto("filas", len(df), 21562), exacto("aprueba", (df.final_result == "Pass").sum(), 14655), exacto("reprueba", (df.final_result == "Fail").sum(), 6907),
          exacto("hombres", (df.gender == "M").sum(), 11568), exacto("mujeres", (df.gender == "F").sum(), 9994)]
    h = check_disparity(df, "final_result", "gender", "Pass", "M")
    out["disparidad_sexo_sin_criterio"] = {**resumen(h), "razon": razon(h)}
    return out


# ---------------------------------------------------------------- K. Student performance
def student() -> dict:
    out = {"caso": "Student performance (Le Quy §3.4.1)", "criterios": []}
    c = out["criterios"]
    for materia, archivo, filas, sexos, ir in (("Matemáticas", "student_mat_new.csv", 395, (208, 187), 2.04), ("Portugués", "student_por_new.csv", 649, (383, 266), 5.09)):
        df = pd.read_csv(FUENTES / "student" / archivo)
        clases = df["class"].value_counts()
        c += [exacto(f"{materia}: filas", len(df), filas), par(f"{materia}: tamaños de los dos grupos de sexo", df.sex.value_counts().to_dict(), sexos),
              check(f"{materia}: razón clase mayoritaria : minoritaria", clases.max() / clases.min(), ir, 0.02)]
        h = check_disparity(df, "class", "sex", "High", "M")
        out[f"disparidad_sexo_{materia}_sin_criterio"] = {**resumen(h), "razon": razon(h) if "ratio_lowest_over_highest" in h.measurements else None}
    return out


# ---------------------------------------------------------------- L. Adult
def adult() -> dict:
    df = pd.read_csv(FUENTES / "adult" / "adult-clean.csv")
    raw = pd.read_csv(ROOT / "datos" / "conjuntos" / "adult.csv")
    out = {"caso": "Adult (Le Quy §3.1.1)", "criterios": []}
    c = out["criterios"]
    edad = df.age.between(25, 60)
    clases = df["Class-label"].value_counts()
    c += [exacto("filas (limpio)", len(df), 45222), exacto("blancos", (df.race == "White").sum(), 38903), exacto("no blancos", (df.race != "White").sum(), 6319),
          exacto("edad 25–60", edad.sum(), 35066), exacto("edad < 25 o > 60", (~edad).sum(), 10156),
          check("razón ≤ 50K : > 50K", clases.max() / clases.min(), 3.03, 0.02),
          exacto("hombres (original)", (raw.sex == "Male").sum(), 32650), exacto("mujeres (original)", (raw.sex == "Female").sum(), 16192)]
    favorable = clases.idxmin()  # la clase minoritaria es «> 50K»
    h = check_disparity(df, "Class-label", "gender", favorable, "Male")
    out["disparidad_sexo_sin_criterio"] = {**resumen(h), "razon": razon(h), "clase_favorable_usada": str(favorable)}
    return out


# ---------------------------------------------------------------- M. Diabetes
def diabetes() -> dict:
    df = pd.read_csv(FUENTES / "diabetes" / "diabetes-clean.csv")
    out = {"caso": "Diabetes (Le Quy §3.3.1)", "criterios": []}
    c = out["criterios"]
    c += [exacto("hombres", (df.gender == "Male").sum(), 20653), exacto("mujeres", (df.gender == "Female").sum(), 25062)]
    h = check_disparity(df, "readmitted", "gender", ">30", "Male")
    for g in ("Male", "Female"):
        t = 100 - tasa_favorable(h, g)
        c.append({"criterio": f"reingreso < 30 días, {g} (%)", "obtenido": round(t, 2), "esperado": "entre 22 y 26", "cumple": 22 <= t <= 26})
    c.append(estado("disparidad por sexo = NOT_SUPPORTED", h, "NOT_SUPPORTED"))
    out["disparidad_sexo"] = {**resumen(h), "razon": razon(h)}
    return out


if __name__ == "__main__":
    res = [german(), law(), oulad(), student(), adult(), diabetes()]
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "resultados_lequy_parte3.json").write_text(json.dumps(res, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    for r in res:
        print("\n==", r["caso"])
        for c in r["criterios"]:
            print(("OK   " if c["cumple"] else "FALLA"), c["criterio"], "→", c["obtenido"], "(esperado", c["esperado"], ")")
        for k, v in r.items():
            if k.startswith("disparidad"):
                print("   ", k, v.get("status"), "razón", v.get("razon"))
    total = [c for r in res for c in r["criterios"]]
    print(f"\n{sum(c['cumple'] for c in total)} de {len(total)} criterios cumplidos")
