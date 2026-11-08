"""Concordancia con herramientas de otros auditores, paso 1 de 3 (entorno del proyecto).

Arma los escenarios fijados en `evaluacion/concordancia/criterios.md`, escribe para cada uno el CSV exacto que leerán todas las
herramientas (en `evaluacion/concordancia/datos/`, ignorada por git) y guarda lo que responde la herramienta en `herramienta.json`.

Uso:  python utilidades/concordancia/preparar.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import arff
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.capa2_verificadores.privacidad.diversidad_l.verificador import check_l_diversity  # noqa: E402
from backend.capa2_verificadores.privacidad.reidentificacion.verificador import check_reidentification  # noqa: E402
from backend.capa2_verificadores.sesgos.disparidad_errores.verificador import check_error_disparity  # noqa: E402
from backend.capa2_verificadores.sesgos.disparidad_tasas.verificador import check_disparity  # noqa: E402

F = ROOT / "evaluacion" / "fuentes" / "lequy"
OUT = ROOT / "evaluacion" / "concordancia"
DATOS = OUT / "datos"


# ------------------------------------------------------------------ conjuntos (variable de resultado ya en texto)
def adult():
    return pd.read_csv(ROOT / "datos" / "conjuntos" / "adult.csv")


def compas():
    d = pd.read_csv(ROOT / "datos" / "conjuntos" / "compas.csv")
    d["riesgo"] = d["score_text"].map(lambda s: "bajo" if s == "Low" else "medio_alto")
    d["reincide"] = d["two_year_recid"].map({1: "si", 0: "no"})
    return d


def german():
    d = pd.read_csv(F / "german" / "german_data_credit.csv")
    d["edad_grupo"] = d["age"].map(lambda a: "<=25" if a <= 25 else ">25")
    d["clase"] = d["class-label"].map({1: "bueno", 0: "malo"})
    return d.drop(columns=["class-label"])


def law():
    d = pd.read_csv(F / "law_school" / "law_school_clean.csv")
    d["aprueba"] = d["pass_bar"].map({1.0: "si", 0.0: "no"})
    d["sexo"] = d["male"].map({1: "hombre", 0: "mujer"})
    return d.drop(columns=["pass_bar"])


def oulad():
    return pd.read_csv(F / "oulad" / "oulad_clean.csv")


def student(archivo):
    return pd.read_csv(F / "student" / archivo)


def diabetes():
    return pd.read_csv(F / "diabetes" / "diabetes-clean.csv")


def dutch():
    d, _ = arff.loadarff(F / "dutch" / "dutch_census_2001.arff")
    d = pd.DataFrame(d).apply(lambda s: s.str.decode("utf-8") if s.dtype == object else s)
    d["sexo"] = d["sex"].map({"1": "hombre", "2": "mujer"})
    d["ocupacion"] = d["occupation"].map({"2_1": "alto", "5_4_9": "bajo"})
    return d


def credit():
    d = pd.read_csv(F / "credit_card" / "credit_card_clients.csv")
    d["sexo"] = d["SEX"].map({1: "hombre", 2: "mujer"})
    d["pago"] = d["default payment next month"].map({0: "no_impago", 1: "impago"})
    d["educacion"] = d["EDUCATION"].astype(str)
    return d.drop(columns=["default payment next month", "ID"])


def bank():
    return pd.read_csv(F / "bank" / "bank-full.csv", sep=";")


def ricci():
    d = pd.read_csv(F / "ricci" / "Ricci.csv")
    d["promovido"] = d["Combine"].map(lambda x: "si" if x >= 70 else "no")
    return d


def berkeley():
    return pd.read_csv(ROOT / "datos" / "conjuntos" / "berkeley_1973.csv")


# ------------------------------------------------------------------ escenarios (criterios.md)
TASAS = [  # (id, cargador, resultado, favorable, atributo)
    ("adult_sexo", adult, "income", ">50K", "sex"), ("adult_raza", adult, "income", ">50K", "race"),
    ("compas_raza", compas, "riesgo", "bajo", "race"), ("compas_sexo", compas, "riesgo", "bajo", "sex"), ("compas_edad", compas, "riesgo", "bajo", "age_cat"),
    ("german_sexo", german, "clase", "bueno", "sex"), ("german_edad", german, "clase", "bueno", "edad_grupo"),
    ("law_raza", law, "aprueba", "si", "race"), ("law_sexo", law, "aprueba", "si", "sexo"),
    ("oulad_sexo", oulad, "final_result", "Pass", "gender"), ("oulad_discapacidad", oulad, "final_result", "Pass", "disability"),
    ("student_mat_sexo", lambda: student("student_mat_new.csv"), "class", "High", "sex"), ("student_por_sexo", lambda: student("student_por_new.csv"), "class", "High", "sex"),
    ("diabetes_sexo", diabetes, "readmitted", ">30", "gender"), ("diabetes_raza", diabetes, "readmitted", ">30", "race"),
    ("dutch_sexo", dutch, "ocupacion", "alto", "sexo"),
    ("credit_sexo", credit, "pago", "no_impago", "sexo"), ("credit_educacion", credit, "pago", "no_impago", "educacion"),
    ("bank_estado_civil", bank, "y", "yes", "marital"), ("ricci_raza", ricci, "promovido", "si", "Race"), ("berkeley_sexo", berkeley, "Admit", "Admitted", "Gender"),
]

ERRORES_COMPAS = [("compas_errores_raza", "race"), ("compas_errores_sexo", "sex"), ("compas_errores_edad", "age_cat")]
ERRORES_MODELO = [  # (id, cargador, resultado, positivo, atributos)
    ("german", german, "clase", "bueno", ["sex", "edad_grupo"]), ("adult", adult, "income", ">50K", ["sex", "race"]),
    ("law", law, "aprueba", "si", ["race"]), ("credit", credit, "pago", "no_impago", ["sexo"]),
    ("bank", bank, "y", "yes", ["marital"]), ("diabetes", diabetes, "readmitted", ">30", ["gender"]),
]

PRIVACIDAD = [  # (id, cargador, cuasi-identificadores, atributo sensible)
    ("adult_ejemplo_pycanon", adult, ["age", "education", "occupation", "relationship", "sex", "native-country"], "income"),
    ("adult_basico", adult, ["age", "sex", "race"], "occupation"),
    ("compas", compas, ["age", "sex", "race"], "c_charge_degree"),
    ("german", german, ["age", "sex", "marital-status"], "purpose"),
    ("diabetes", diabetes, ["age", "gender", "race"], "readmitted"),
    ("student_por", lambda: student("student_por_new.csv"), ["age", "sex", "address", "famsize"], "health"),
    ("law", law, ["male", "race", "fam_inc", "tier"], "aprueba"),  # enmienda 1 de criterios.md
    ("oulad", oulad, ["age_band", "gender", "region", "imd_band"], "disability"),
    ("credit", credit, ["AGE", "SEX", "EDUCATION", "MARRIAGE"], "pago"),
    ("bank", bank, ["age", "job", "marital", "education"], "y"),
]


def predicciones(df: pd.DataFrame, resultado: str, positivo: str, protegidos: list[str]) -> np.ndarray:
    """Regresión logística, validación cruzada de 5 particiones, random_state = 0, umbral 0,5 (criterios.md)."""
    X = df.drop(columns=[resultado, *protegidos])
    y = (df[resultado].astype(str).str.strip() == positivo).astype(int)
    cat = [c for c in X.columns if not pd.api.types.is_numeric_dtype(X[c])]
    num = [c for c in X.columns if c not in cat]
    X = X.copy()
    X[cat] = X[cat].astype(str)
    X[num] = X[num].fillna(X[num].median())
    pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=20), cat), ("num", StandardScaler(), num)])
    modelo = make_pipeline(pre, LogisticRegression(max_iter=2000))
    return cross_val_predict(modelo, X, y, cv=StratifiedKFold(5, shuffle=True, random_state=0))


def main():
    DATOS.mkdir(parents=True, exist_ok=True)
    res = {"tasas": {}, "errores": {}, "privacidad": {}}
    for sid, carga, y, fav, a in TASAS:
        df = carga()[[y, a]]
        df.to_csv(DATOS / f"tasas_{sid}.csv", index=False)
        df = pd.read_csv(DATOS / f"tasas_{sid}.csv")  # se mide sobre el mismo archivo que leen las referencias
        h = check_disparity(df, y, a, fav)
        m = h.measurements
        res["tasas"][sid] = {"archivo": f"tasas_{sid}.csv", "resultado": y, "favorable": fav, "atributo": a, "status": h.status.value,
                             "grupos": [{k: g[k] for k in ("group", "n", "favorable", "rate", "usable")} for g in m["groups"]],
                             "razon": m.get("ratio_lowest_over_highest"), "diferencia": m.get("difference_highest_minus_lowest")}

    escenarios = [(sid, compas, "riesgo", "medio_alto", "reincide", "si", a) for sid, a in ERRORES_COMPAS]
    for nombre, carga, y, pos, attrs in ERRORES_MODELO:
        df = carga()
        df["prediccion"] = np.where(predicciones(df, y, pos, attrs) == 1, pos, "otro")
        for a in attrs:
            escenarios.append((f"{nombre}_errores_{a}", lambda df=df: df, "prediccion", pos, y, pos, a))
    for sid, carga, d, fav, gt, pos, a in escenarios:
        df = carga()[[d, gt, a]]
        df.to_csv(DATOS / f"errores_{sid}.csv", index=False)
        df = pd.read_csv(DATOS / f"errores_{sid}.csv")
        h = check_error_disparity(df, d, fav, gt, pos, a)
        res["errores"][sid] = {"archivo": f"errores_{sid}.csv", "decision": d, "favorable": fav, "real": gt, "positivo": pos, "atributo": a, "status": h.status.value,
                               "grupos": [{k: g[k] for k in ("group", "n", "real_positives", "real_negatives", "true_positives", "false_positives", "tpr", "fpr")}
                                          for g in h.measurements["groups"]]}

    for sid, carga, qis, sa in PRIVACIDAD:
        df = carga()[[*qis, sa]].copy()
        df[qis] = df[qis].astype(object).where(df[qis].notna(), "(faltante)")
        df.to_csv(DATOS / f"privacidad_{sid}.csv", index=False)
        df = pd.read_csv(DATOS / f"privacidad_{sid}.csv", dtype=str, keep_default_na=False)
        r = check_reidentification(df, qis, sa)
        lv = check_l_diversity(df, qis, sa)
        res["privacidad"][sid] = {"archivo": f"privacidad_{sid}.csv", "qi": qis, "sensible": sa, "k": r.measurements["k_min"],
                                  "clases": r.measurements["equivalence_classes"], "l": lv.measurements.get("min_distinct_values"),
                                  "l_reidentificacion": r.measurements.get("l_min_distinct_sensitive_values"), "l_entropia": lv.measurements.get("min_entropy_l")}
    (OUT / "herramienta.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print({k: len(v) for k, v in res.items()})


if __name__ == "__main__":
    main()
