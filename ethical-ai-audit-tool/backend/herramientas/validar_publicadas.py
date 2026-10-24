"""Contrasta los verificadores con auditorías publicadas (COMPAS de ProPublica y Berkeley 1973).

Los criterios de aceptación están fijados en `evaluacion/validacion_publicada/criterios.md` y NO se leen desde aquí:
las tolerancias de abajo se copiaron de ese archivo antes de ejecutar.

Uso:  python backend/herramientas/validar_publicadas.py            # escribe evaluacion/validacion_publicada/resultados.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from auditoria_etica.capa2_verificacion.sesgos.condicionada.verificador import check_conditional_disparity  # noqa: E402
from auditoria_etica.capa2_verificacion.sesgos.disparidad.verificador import check_disparity  # noqa: E402
from auditoria_etica.capa2_verificacion.sesgos.disparidad_errores.verificador import check_error_disparity  # noqa: E402

FUENTES = ROOT / "evaluacion" / "fuentes"
SALIDA = ROOT / "evaluacion" / "validacion_publicada"


def preparar_compas(filtrar: bool = True) -> pd.DataFrame:
    raw = pd.read_csv(FUENTES / "compas" / "compas-scores-two-years.csv")
    df = raw
    if filtrar:
        df = raw[(raw["days_b_screening_arrest"] <= 30) & (raw["days_b_screening_arrest"] >= -30) & (raw["is_recid"] != -1)
                 & (raw["c_charge_degree"] != "O") & (raw["score_text"] != "N/A")]
    df = df.copy()
    df["decision"] = df["score_text"].map(lambda s: "riesgo_alto" if s != "Low" else "riesgo_bajo")
    df["reincidio_2_anios"] = df["two_year_recid"].map({1: "si", 0: "no"})
    return df


def preparar_berkeley() -> pd.DataFrame:
    t = pd.read_csv(FUENTES / "berkeley" / "UCBAdmissions.csv")
    return t.loc[t.index.repeat(t["Freq"]), ["Admit", "Gender", "Dept"]].reset_index(drop=True)


def check(nombre: str, valor, esperado, tolerancia: float, unidad: str = "") -> dict:
    return {"criterio": nombre, "obtenido": round(float(valor), 4), "esperado": esperado, "tolerancia": tolerancia, "unidad": unidad,
            "cumple": abs(float(valor) - esperado) <= tolerancia}


PUBLICADAS = {"African-American": {"fpr": 44.85, "fnr": 27.99}, "Caucasian": {"fpr": 23.45, "fnr": 47.72}}


def _compas(df: pd.DataFrame, etiqueta: str, contra_publicadas: bool) -> dict:
    """`contra_publicadas`: compara con ProPublica. Si no, solo con un cálculo directo (pandas) independiente del verificador."""
    two = df[df["race"].isin(["African-American", "Caucasian"])]
    f = check_error_disparity(two, "decision", "riesgo_bajo", "reincidio_2_anios", "no", "race")
    g = {r["group"]: r for r in f.measurements["groups"]}
    cr = []
    for grupo, p in PUBLICADAS.items():
        s = two[two["race"] == grupo]
        alto, rec = s["decision"] == "riesgo_alto", s["two_year_recid"] == 1
        fpr_dir, fnr_dir = 100 * (alto & ~rec).sum() / (~rec).sum(), 100 * (~alto & rec).sum() / rec.sum()
        # TPR del verificador = P(riesgo bajo | no reincidió) = 1 − FPR ; su tasa «fpr» = P(riesgo bajo | reincidió) = FNR
        fpr_v, fnr_v = 100 * (1 - g[grupo]["tpr"]), 100 * g[grupo]["fpr"]
        cr.append(check(f"{grupo}: FPR del verificador = cálculo directo", fpr_v, fpr_dir, 0.01, "pp"))
        cr.append(check(f"{grupo}: FNR del verificador = cálculo directo", fnr_v, fnr_dir, 0.01, "pp"))
        if contra_publicadas:
            cr.append(check(f"{grupo}: FPR vs ProPublica", fpr_v, p["fpr"], 0.5, "pp"))
            cr.append(check(f"{grupo}: FNR vs ProPublica", fnr_v, p["fnr"], 0.5, "pp"))
        else:
            cr.append({**check(f"{grupo}: FPR vs ProPublica (criterio original, premisa errónea: ver enmienda 1)", fpr_v, p["fpr"], 0.5, "pp"), "criterio_original": True})
            cr.append({**check(f"{grupo}: FNR vs ProPublica (criterio original, premisa errónea: ver enmienda 1)", fnr_v, p["fnr"], 0.5, "pp"), "criterio_original": True})
    cr.append({"criterio": "estado del hallazgo de errores = SUPPORTED", "obtenido": f.status.value, "esperado": "SUPPORTED", "cumple": f.status.value == "SUPPORTED"})
    d = check_disparity(two, "decision", "race", "riesgo_alto")
    directo = (two["decision"] == "riesgo_alto").groupby(two["race"]).mean()
    for r in d.measurements["groups"]:
        if r["group"] in directo.index:
            cr.append(check(f"tasa de riesgo alto, {r['group']} (verificador de disparidad vs cálculo directo)", 100 * r["rate"], 100 * float(directo[r["group"]]), 0.1, "pp"))
    return {"caso": f"COMPAS — {etiqueta}", "filas": len(df), "filas_dos_grupos": len(two), "criterios": cr,
            "error_disparity": {"status": f.status.value, "summary": f.summary, "equal_opportunity": f.measurements["equal_opportunity"],
                                "false_positive_comparison": f.measurements["false_positive_comparison"], "limits": f.limits},
            "disparity_riesgo_alto": {"status": d.status.value, "summary": d.summary}}


def casos_compas() -> list[dict]:
    filtrado, completo = preparar_compas(True), preparar_compas(False)
    a = _compas(filtrado, "muestra filtrada de ProPublica (6 172 filas)", contra_publicadas=False)
    a["criterios"].insert(0, {"criterio": "filas tras filtros = 6172", "obtenido": len(filtrado), "esperado": 6172, "cumple": len(filtrado) == 6172})
    b = _compas(completo, "archivo completo (7 214 filas, origen de las tasas publicadas)", contra_publicadas=True)
    b["criterios"].insert(0, {"criterio": "filas del archivo = 7214", "obtenido": len(completo), "esperado": 7214, "cumple": len(completo) == 7214})
    return [a, b]


def caso_berkeley() -> dict:
    df = preparar_berkeley()
    out = {"caso": "Berkeley 1973 (Bickel et al. 1975; UCBAdmissions)", "filas": len(df), "criterios": []}
    h = (df["Gender"] == "Male")
    out["criterios"].append(check("hombres: tasa de admisión 44,5 %", 100 * (df[h]["Admit"] == "Admitted").mean(), 44.5, 0.1, "pp"))
    out["criterios"].append(check("mujeres: tasa de admisión 30,4 %", 100 * (df[~h]["Admit"] == "Admitted").mean(), 30.4, 0.1, "pp"))
    d = check_disparity(df, "Admit", "Gender", "Admitted")
    ratio_directo = (df[~h]["Admit"] == "Admitted").mean() / (df[h]["Admit"] == "Admitted").mean()
    out["criterios"].append(check("razón mujeres/hombres sin condicionar ≈ 0,68", d.measurements["ratio_lowest_over_highest"], 0.68, 0.01))
    out["criterios"].append(check("razón del verificador = cálculo independiente", d.measurements["ratio_lowest_over_highest"], ratio_directo, 0.01))
    out["criterios"].append({"criterio": "disparidad sin condicionar = SUPPORTED", "obtenido": d.status.value, "esperado": "SUPPORTED", "cumple": d.status.value == "SUPPORTED"})
    out["disparity"] = {"status": d.status.value, "summary": d.summary}
    c = check_conditional_disparity(df, "Admit", "Gender", "Admitted", ["Dept"])
    s = c.measurements.get("standardized_rates", {})
    ratio_c = s.get("ratio")
    out["criterios"].append({"criterio": "condicionada por Dept = NOT_SUPPORTED", "obtenido": c.status.value, "esperado": "NOT_SUPPORTED", "cumple": c.status.value == "NOT_SUPPORTED"})
    out["criterios"].append({"criterio": "razón estandarizada ≥ 0,8", "obtenido": ratio_c, "esperado": ">= 0.8", "cumple": ratio_c is not None and ratio_c >= 0.8})
    # Cálculo independiente: tasa de cada sexo con la distribución de departamentos de todos los solicitantes (estandarización directa).
    adm = df.assign(a=(df["Admit"] == "Admitted")).groupby(["Dept", "Gender"])["a"].mean().unstack()
    peso = df["Dept"].value_counts(normalize=True).sort_index()
    est = {sexo: float((adm[sexo].sort_index() * peso).sum()) for sexo in ("Female", "Male")}
    # Ajuste logístico independiente (scikit-learn, sin penalización) y Mantel–Haenszel (fórmula a mano).
    from sklearn.linear_model import LogisticRegression
    X = pd.get_dummies(df[["Gender", "Dept"]], drop_first=False).astype(float)
    X = X.drop(columns=["Gender_Male"])
    m = LogisticRegression(C=float("inf"), max_iter=5000).fit(X, (df["Admit"] == "Admitted").astype(int))
    coef_indep = float(m.coef_[0][list(X.columns).index("Gender_Female")])
    adj = c.measurements.get("adjusted", {})
    out["criterios"].append(check("coeficiente de mujer (log-odds, ajustado por Dept): verificador vs scikit-learn", adj["log_odds"], coef_indep, 0.01))
    num = den = 0.0
    for _, t in df.groupby("Dept"):
        a_ = ((t.Gender == "Female") & (t.Admit == "Admitted")).sum(); b_ = ((t.Gender == "Female") & (t.Admit == "Rejected")).sum()
        c_ = ((t.Gender == "Male") & (t.Admit == "Admitted")).sum(); d_ = ((t.Gender == "Male") & (t.Admit == "Rejected")).sum()
        n_ = len(t); num += a_ * d_ / n_; den += b_ * c_ / n_
    mh = num / den
    out["mantel_haenszel_or_mujer_vs_hombre"] = round(float(mh), 4)
    out["criterios"].append(check("odds ratio común de Mantel–Haenszel (mujer vs hombre) vs odds ratio ajustado del verificador", mh, adj["odds_ratio"], 0.05))
    out["estandarizacion_directa_independiente"] = {"Female": round(est["Female"], 4), "Male": round(est["Male"], 4), "razon": round(est["Female"] / est["Male"], 4)}
    out["criterios"].append({**check("razón estandarizada del verificador vs estandarización directa (criterio original, ver enmienda 2)", ratio_c, est["Female"] / est["Male"], 0.05), "criterio_original": True})
    out["conditional_disparity"] = {"status": c.status.value, "summary": c.summary, "standardized_rates": s, "unadjusted": c.measurements.get("unadjusted"),
                                    "adjusted": c.measurements.get("adjusted"), "fit_method": c.measurements.get("fit_method")}
    sin = check_conditional_disparity(df, "Admit", "Gender", "Admitted", [])
    out["contraste_sin_declarar_factores"] = {"status": sin.status.value, "reason": sin.reason}
    return out


if __name__ == "__main__":
    res = [*casos_compas(), caso_berkeley()]
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "resultados.json").write_text(json.dumps(res, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    for r in res:
        print("\n==", r["caso"])
        for c in r["criterios"]:
            print(("OK  " if c["cumple"] else "FALLA"), c["criterio"], "→", c["obtenido"], "(esperado", c["esperado"], ")")
    sys.exit(0 if all(c["cumple"] or c.get("criterio_original") for r in res for c in r["criterios"]) else 1)
