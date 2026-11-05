"""Contrasta los verificadores con las cifras de Le Quy et al. (2022) sobre cinco conjuntos (Dutch, Credit Card, Bank, Communities, Ricci).

Los criterios de aceptación están fijados en `evaluacion/validacion_publicada/criterios.md` (parte 2, 2026-10-25) y NO se leen desde aquí:
las tolerancias de abajo se copiaron de ese archivo antes de ejecutar. Datos en `evaluacion/fuentes/lequy/` (ignorada por git).

Uso:  python utilidades/validar_lequy.py     # escribe evaluacion/validacion_publicada/resultados_lequy.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
from scipy.io import arff

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.capa2_verificadores.sesgos.condicionada.verificador import check_conditional_disparity  # noqa: E402
from backend.capa2_verificadores.sesgos.disparidad_tasas.verificador import check_disparity  # noqa: E402

FUENTES = ROOT / "evaluacion" / "fuentes" / "lequy"
SALIDA = ROOT / "evaluacion" / "validacion_publicada"


def check(nombre: str, valor, esperado, tolerancia: float, unidad: str = "") -> dict:
    return {"criterio": nombre, "obtenido": round(float(valor), 4), "esperado": esperado, "tolerancia": tolerancia, "unidad": unidad,
            "cumple": abs(float(valor) - esperado) <= tolerancia}


def estado(nombre: str, hallazgo, esperado: str, nota: str = "") -> dict:
    return {"criterio": nombre, "obtenido": hallazgo.status.value, "esperado": esperado, "cumple": hallazgo.status.value == esperado, **({"nota": nota} if nota else {})}


def exacto(nombre: str, valor, esperado) -> dict:
    return {"criterio": nombre, "obtenido": int(valor), "esperado": esperado, "cumple": int(valor) == esperado}


def tasa_favorable(hallazgo, grupo: str) -> float:
    return 100 * next(g["rate"] for g in hallazgo.measurements["groups"] if g["group"] == grupo)


def resumen(h) -> dict:
    return {"status": h.status.value, "summary": h.summary, "reason": h.reason}


def cargar_dutch() -> pd.DataFrame:
    d, _ = arff.loadarff(FUENTES / "dutch" / "dutch_census_2001.arff")
    df = pd.DataFrame(d).apply(lambda s: s.str.decode("utf-8") if s.dtype == object else s)
    df["sexo"] = df["sex"].map({"1": "hombre", "2": "mujer"})
    df["ocupacion"] = df["occupation"].map({"2_1": "alto", "5_4_9": "bajo"})
    return df


def dutch() -> dict:
    df = cargar_dutch()
    out = {"caso": "Dutch census 2001 (Le Quy §3.1.4)", "criterios": []}
    c = out["criterios"]
    c += [exacto("filas = 60 420", len(df), 60420), exacto("hombres = 30 147", (df.sexo == "hombre").sum(), 30147), exacto("mujeres = 30 273", (df.sexo == "mujer").sum(), 30273)]
    h = check_disparity(df, "ocupacion", "sexo", "alto")
    c += [check("tasa de alto nivel, hombres = 62,6 %", tasa_favorable(h, "hombre"), 62.6, 0.1, "pp"), check("tasa de alto nivel, mujeres = 32,7 %", tasa_favorable(h, "mujer"), 32.7, 0.1, "pp"),
          check("razón mujeres/hombres = 0,522", h.measurements["ratio_lowest_over_highest"], 0.522, 0.005), estado("disparity = SUPPORTED", h, "SUPPORTED")]
    k = check_conditional_disparity(df, "ocupacion", "sexo", "alto", ["edu_level", "economic_status"])
    c.append(estado("condicionada por edu_level y economic_status = SUPPORTED (interpretación de la red bayesiana)", k, "SUPPORTED"))
    out["disparity"], out["conditional_disparity"] = resumen(h), {**resumen(k), "standardized_rates": k.measurements.get("standardized_rates"), "adjusted": k.measurements.get("adjusted")}
    return out


def cargar_credit_card() -> pd.DataFrame:
    df = pd.read_csv(FUENTES / "credit_card" / "credit_card_clients.csv")
    df["sexo"] = df["SEX"].map({1: "hombre", 2: "mujer"})
    df["pago"] = df["default payment next month"].map({0: "no_impago", 1: "impago"})
    return df


def credit_card() -> dict:
    df = cargar_credit_card()
    out = {"caso": "Credit Card Clients, Taiwán (Le Quy §3.1.6)", "criterios": []}
    c = out["criterios"]
    c += [exacto("filas = 30 000", len(df), 30000), exacto("hombres = 11 888", (df.sexo == "hombre").sum(), 11888), exacto("mujeres = 18 112", (df.sexo == "mujer").sum(), 18112),
          exacto("MARRIAGE = 1: 13 659", (df.MARRIAGE == 1).sum(), 13659), exacto("MARRIAGE = 2: 15 964", (df.MARRIAGE == 2).sum(), 15964),
          exacto("MARRIAGE otros (0 y 3) = 377", df.MARRIAGE.isin([0, 3]).sum(), 377), exacto("EDUCATION = universidad: 14 030", (df.EDUCATION == 2).sum(), 14030)]
    h = check_disparity(df, "pago", "sexo", "no_impago")
    c += [check("impago, hombres = 24,2 %", 100 - tasa_favorable(h, "hombre"), 24.2, 0.1, "pp"), check("impago, mujeres = 20,8 %", 100 - tasa_favorable(h, "mujer"), 20.8, 0.1, "pp"),
          check("razón (no impago) = 0,957", h.measurements["ratio_lowest_over_highest"], 0.957, 0.005),
          estado("disparity (favorable = no impago) = NOT_SUPPORTED", h, "NOT_SUPPORTED", "predicción aritmética: razón ≥ 0,8; Le Quy no afirma discriminación")]
    out["disparity"] = resumen(h)
    return out


def cargar_bank() -> pd.DataFrame:
    df = pd.read_csv(FUENTES / "bank" / "bank-full.csv", sep=";")
    df["grupo_edad"] = (df.age >= 25).where(df.age <= 60, False).map({True: "25_a_60", False: "menor25_o_mayor60"})
    df["estado_civil_binario"] = df.marital.map(lambda m: "casado" if m == "married" else "no_casado")
    df["duracion_cat"] = pd.cut(df.duration, [-1, 120, 600, float("inf")], labels=["hasta_120s", "121_a_600s", "mas_de_600s"]).astype(str)
    return df


def bank() -> dict:
    df = cargar_bank()
    out = {"caso": "Bank Marketing (Le Quy §3.1.5)", "criterios": []}
    c = out["criterios"]
    c += [exacto("filas = 45 211", len(df), 45211), exacto("edad 25-60 = 43 214", (df.grupo_edad == "25_a_60").sum(), 43214), exacto("edad otros = 1 997", (df.grupo_edad != "25_a_60").sum(), 1997),
          exacto("casados = 27 214", (df.estado_civil_binario == "casado").sum(), 27214), exacto("no casados = 17 997", (df.estado_civil_binario == "no_casado").sum(), 17997),
          check("razón no:sí = 7,55", (df.y == "no").sum() / (df.y == "yes").sum(), 7.55, 0.01)]
    factores = ["poutcome", "month", "duracion_cat"]
    for atributo, nombre in (("estado_civil_binario", "estado civil"), ("grupo_edad", "edad")):
        k = check_conditional_disparity(df, "y", atributo, "yes", factores)
        c.append(estado(f"condicionada ({nombre}) por poutcome, month y duración = NOT_SUPPORTED", k, "NOT_SUPPORTED"))
        out[f"conditional_{atributo}"] = {**resumen(k), "standardized_rates": k.measurements.get("standardized_rates"), "unadjusted": k.measurements.get("unadjusted"), "adjusted": k.measurements.get("adjusted")}
        # AGREGADO DESPUÉS de ver los resultados (enmienda 3): ¿el verificador calcula lo mismo que una regresión independiente (scikit-learn)?
        from sklearn.linear_model import LogisticRegression
        ref, nivel = ("no_casado", "casado") if atributo == "estado_civil_binario" else ("menor25_o_mayor60", "25_a_60")
        X = pd.get_dummies(df[[atributo, *factores]], drop_first=False).astype(float).drop(columns=[f"{atributo}_{ref}"])
        coef = float(LogisticRegression(C=1e9, max_iter=5000).fit(X, (df.y == "yes").astype(int)).coef_[0][list(X.columns).index(f"{atributo}_{nivel}")])
        c.append({**check(f"coeficiente ({nombre}) del verificador = scikit-learn", k.measurements["adjusted"]["log_odds"], coef, 0.01), "agregado_despues": True})
        m = check_disparity(df, "y", atributo, "yes")  # solo se reporta: Le Quy no publica tasas marginales
        out[f"marginal_{atributo}_sin_criterio"] = {**resumen(m), "groups": m.measurements.get("groups")}
    return out


def cargar_communities() -> pd.DataFrame:
    nombres = re.findall(r"^-- ([A-Za-z0-9_]+):", (FUENTES / "communities" / "communities.names").read_text(encoding="latin-1"), flags=re.M)
    df = pd.read_csv(FUENTES / "communities" / "communities.data", header=None, names=nombres[nombres.index("state"):], na_values="?")
    df["comunidad"] = (df.racepctblack >= 0.06).map({True: "negra", False: "no_negra"})
    df["crimen"] = (df.ViolentCrimesPerPop >= 0.7).map({True: "alto", False: "bajo"})
    return df


def communities() -> dict:
    df = cargar_communities()
    out = {"caso": "Communities and Crime (Le Quy §3.2.2)", "criterios": []}
    c = out["criterios"]
    alto = df.crimen == "alto"
    c += [exacto("filas = 1 994", len(df), 1994), exacto("comunidades negras = 1 038", (df.comunidad == "negra").sum(), 1038), exacto("no negras = 956", (df.comunidad == "no_negra").sum(), 956),
          exacto("alto crimen = 122", alto.sum(), 122), exacto("alto crimen en comunidades negras = 115", (alto & (df.comunidad == "negra")).sum(), 115),
          exacto("columnas con algún faltante = 25", (df.isna().sum() > 0).sum(), 25)]
    h = check_disparity(df, "crimen", "comunidad", "bajo")
    c += [check("bajo crimen, negras = 88,92 %", tasa_favorable(h, "negra"), 88.92, 0.1, "pp"), check("bajo crimen, no negras = 99,27 %", tasa_favorable(h, "no_negra"), 99.27, 0.1, "pp"),
          check("razón = 0,896", h.measurements["ratio_lowest_over_highest"], 0.896, 0.005),
          estado("disparity (favorable = bajo crimen) = NOT_SUPPORTED", h, "NOT_SUPPORTED", "limitación de la regla: no marca una diferencia de 15 veces en la tasa adversa")]
    out["disparity"] = resumen(h)
    return out


def cargar_ricci() -> pd.DataFrame:
    df = pd.read_csv(FUENTES / "ricci" / "Ricci.csv")
    df["grupo"] = df.Race.map(lambda r: "blanco" if r == "W" else "no_blanco")
    df["aprobo"] = (df.Combine >= 70).map({True: "si", False: "no"})
    return df


def ricci() -> dict:
    df = cargar_ricci()
    out = {"caso": "Ricci v. DeStefano (Le Quy §3.3.2) — NO ciego", "criterios": []}
    c = out["criterios"]
    c += [exacto("filas = 118", len(df), 118), exacto("blancos = 68", (df.grupo == "blanco").sum(), 68), exacto("no blancos = 50", (df.grupo == "no_blanco").sum(), 50),
          check("Combine = 0,6 × Written + 0,4 × Oral (máx. diferencia)", (df.Combine - (0.6 * df.Written + 0.4 * df.Oral)).abs().max(), 0.0, 0.05)]
    h = check_disparity(df, "aprobo", "grupo", "si")
    c += [{"criterio": "aprobación de blancos > no blancos", "obtenido": [round(tasa_favorable(h, g), 2) for g in ("blanco", "no_blanco")], "esperado": "blanco > no_blanco", "cumple": tasa_favorable(h, "blanco") > tasa_favorable(h, "no_blanco")},
          estado("disparity = SUPPORTED", h, "SUPPORTED", "no ciego: las tasas se vieron antes de escribir el criterio")]
    out["disparity"] = resumen(h)
    return out


if __name__ == "__main__":
    res = [dutch(), credit_card(), bank(), communities(), ricci()]
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "resultados_lequy.json").write_text(json.dumps(res, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    for r in res:
        print("\n==", r["caso"])
        for c in r["criterios"]:
            print(("OK   " if c["cumple"] else "FALLA"), c["criterio"], "→", c["obtenido"], "(esperado", c["esperado"], ")")
    total = [c for r in res for c in r["criterios"]]
    print(f"\n{sum(c['cumple'] for c in total)} de {len(total)} criterios cumplidos")
    sys.exit(0 if all(c["cumple"] for c in total) else 1)  # los fallos de los criterios fijados el 2026-10-25 se reportan, no se corrigen
