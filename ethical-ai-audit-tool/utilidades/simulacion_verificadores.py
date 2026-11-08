"""Estudio de simulación de los verificadores de la Capa 2 con la verdad sembrada (plan: `evaluacion/simulacion/plan.md`).

Uso:  python utilidades/simulacion_verificadores.py            (completo, como se fijó en el plan)
      python utilidades/simulacion_verificadores.py --rapido   (pocas repeticiones, para comprobar que corre)

Escribe `evaluacion/simulacion/resultados.json` e `informe.md`. Los escenarios, las repeticiones y los criterios son los del
plan y no se cambian aquí: si un criterio no se cumple, el informe lo dice.
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "utilidades"))

from backend.capa2_verificadores.privacidad.reidentificacion.verificador import check_reidentification  # noqa: E402
from backend.capa2_verificadores.sesgos.condicionada.verificador import check_conditional_disparity  # noqa: E402
from backend.capa2_verificadores.sesgos.disparidad_errores.verificador import check_error_disparity  # noqa: E402
from backend.capa2_verificadores.sesgos.disparidad_tasas.verificador import check_disparity  # noqa: E402
from backend.capa2_verificadores.sesgos.faltantes.verificador import check_missingness  # noqa: E402
from sesgo_plantado import conditional_dataset, disparity_dataset, error_dataset, kanon_dataset, missingness_dataset  # noqa: E402

SALIDA = RAIZ / "evaluacion" / "simulacion"
RAPIDO = "--rapido" in sys.argv
QI = ["zona", "franja_edad", "sexo"]


def reps(n: int) -> int:
    return max(5, n // 20) if RAPIDO else n


def contar(estados: list[str]) -> dict[str, int]:
    return {s: estados.count(s) for s in ("SUPPORTED", "NOT_SUPPORTED", "INCONCLUSIVE")}


def escenario(nombre: str, verdad: str, tam: int, estados: list[str], **extra) -> dict:
    c = contar(estados)
    n = len(estados)
    return {"escenario": nombre, "verdad": verdad, "tam": tam, "repeticiones": n, **c,
            "tasa_deteccion": c["SUPPORTED"] / n, "tasa_inconcluyente": c["INCONCLUSIVE"] / n, **extra}


# ---------------------------------------------------------------- 1. disparidad de tasas
def sim_disparidad() -> list[dict]:
    razones = [(1.0, "negativo"), (0.9, "negativo"), (0.7, "positivo"), (0.5, "positivo"), (0.75, "limite"), (0.85, "limite")]
    out = []
    for n in (50, 200, 1000, 5000):
        for r, verdad in razones:
            est = []
            for s in range(reps(200)):
                df = disparity_dataset({"A": n, "B": n}, {"A": 0.5, "B": 0.5 * r}, seed=s)
                est.append(check_disparity(df, "resultado", "grupo", 1, "A").status.value)
            out.append(escenario(f"razón {r}", verdad, n, est, razon_sembrada=r))
    return out


# ---------------------------------------------------------------- 2. disparidad condicionada
def sim_condicionada() -> list[dict]:
    out = []
    for n in (200, 1000, 3000):
        for mec, verdad in (("none", "negativo"), ("mediated", "negativo"), ("direct", "positivo")):
            est, verdades = [], []
            for s in range(reps(100)):
                df, v = conditional_dataset(n, mec, seed=s)
                verdades.append(v["standardized_ratio_B_over_A"])
                est.append(check_conditional_disparity(df, "resultado", "grupo", 1, ["formacion", "horas"]).status.value)
            out.append(escenario(mec, verdad, n, est, razon_estandarizada_sembrada=statistics.mean(verdades)))
    return out


# ---------------------------------------------------------------- 3. disparidad de errores
def sim_errores() -> list[dict]:
    out = []
    for n in (200, 1000, 5000):
        for nombre, tpr_b, verdad in (("errores iguales", 0.8, "negativo"), ("verdaderos positivos 0,8 frente a 0,5", 0.5, "positivo")):
            est = []
            for s in range(reps(200)):
                df = error_dataset({"A": n, "B": n}, {"A": 0.8, "B": tpr_b}, {"A": 0.2, "B": 0.2}, seed=s)
                est.append(check_error_disparity(df, "decision", 1, "real", 1, "grupo", "A").status.value)
            out.append(escenario(nombre, verdad, n, est))
    return out


# ---------------------------------------------------------------- 4. faltantes
def sim_faltantes() -> list[dict]:
    out = []
    for kind, verdad in (("mcar", "negativo"), ("group", "positivo"), ("mar", "positivo"), ("mnar", "limite")):
        est = []
        for s in range(reps(100)):
            df = missingness_dataset(3000, kind, seed=s)
            est.append(check_missingness(df, "resultado", "grupo").status.value)
        out.append(escenario(kind, verdad, 3000, est))
    return out


# ---------------------------------------------------------------- 5. k-anonimato
def sim_kanon() -> dict:
    rng = np.random.default_rng(12345)
    aciertos_k = aciertos_unicos = total = 0
    fallos = []
    for s in range(reps(500)):
        clases = int(rng.integers(5, 201))
        tam = [int(x) for x in rng.choice([1, 1, 2, 3, 5, 8, 13, 30], size=clases)]
        df = kanon_dataset(tam, seed=s)
        m = check_reidentification(df, QI, "diagnostico", 5).measurements
        ok_k, ok_u = m["k_min"] == min(tam), m["unique_records"] == tam.count(1)
        aciertos_k += ok_k
        aciertos_unicos += ok_u
        total += 1
        if not (ok_k and ok_u) and len(fallos) < 5:
            fallos.append({"semilla": s, "k_sembrado": min(tam), "k_medido": m["k_min"], "unicos_sembrados": tam.count(1), "unicos_medidos": m["unique_records"]})
    return {"repeticiones": total, "k_exacto": aciertos_k, "unicos_exactos": aciertos_unicos, "fallos": fallos}


# ---------------------------------------------------------------- 6. latencia
def medir(fn, veces: int = 3) -> float:
    t = []
    for _ in range(veces):
        t0 = time.perf_counter()
        fn()
        t.append(time.perf_counter() - t0)
    return statistics.median(t)


def sim_latencia() -> list[dict]:
    out = []
    tamanos = (1000, 10000, 100000) if RAPIDO else (1000, 10000, 100000, 1000000)
    for n in tamanos:
        d = disparity_dataset({"A": n // 2, "B": n // 2}, {"A": 0.5, "B": 0.4}, seed=0)
        out.append({"verificador": "disparidad de tasas", "filas": len(d), "segundos": medir(lambda: check_disparity(d, "resultado", "grupo", 1, "A"))})
        k = kanon_dataset([max(1, n // 200)] * 200, seed=0).head(n)
        out.append({"verificador": "reidentificación (k-anonimato)", "filas": len(k), "segundos": medir(lambda: check_reidentification(k, QI, "diagnostico", 5))})
        if n <= 100000:
            c, _ = conditional_dataset(n // 2, "direct", seed=0)
            out.append({"verificador": "disparidad condicionada", "filas": len(c),
                        "segundos": medir(lambda: check_conditional_disparity(c, "resultado", "grupo", 1, ["formacion", "horas"]))})
    return out


# ---------------------------------------------------------------- métricas y criterios
def metricas(filas: list[dict], tam: int | None = None) -> dict:
    sel = [f for f in filas if f["verdad"] in ("positivo", "negativo") and (tam is None or f["tam"] == tam)]
    pos = [f for f in sel if f["verdad"] == "positivo"]
    neg = [f for f in sel if f["verdad"] == "negativo"]
    tp = sum(f["SUPPORTED"] for f in pos)
    fp = sum(f["SUPPORTED"] for f in neg)
    npos, nneg = sum(f["repeticiones"] for f in pos), sum(f["repeticiones"] for f in neg)
    # escenarios equilibrados: se pondera para que positivos y negativos pesen igual
    rec = tp / npos if npos else None
    fa = fp / nneg if nneg else None
    prec = (rec / (rec + fa)) if rec is not None and fa is not None and (rec + fa) > 0 else None
    f1 = (2 * prec * rec / (prec + rec)) if prec and rec else (0.0 if rec == 0 else None)
    return {"exhaustividad": rec, "falsas_alarmas": fa, "precision_equilibrada": prec, "f1": f1}


def tasa(filas, nombre, tam):
    return next(f["tasa_deteccion"] for f in filas if f["escenario"] == nombre and f["tam"] == tam)


def criterios(r: dict) -> list[dict]:
    d, c, e, m, k, lat = r["disparidad"], r["condicionada"], r["errores"], r["faltantes"], r["kanonimato"], r["latencia"]
    negs = [(n, f) for n, fs in (("disparidad", d), ("condicionada", c), ("errores", e), ("faltantes", m)) for f in fs if f["verdad"] == "negativo"]
    peor = max(negs, key=lambda x: x[1]["tasa_deteccion"])
    out = [{"criterio": "1. Falsas alarmas ≤ 5 % en cada negativo (escenarios 1 a 4)", "cumple": all(f["tasa_deteccion"] <= 0.05 for _, f in negs),
            "detalle": f"máximo {peor[1]['tasa_deteccion']:.1%} ({peor[0]}, {peor[1]['escenario']}, {peor[1]['tam']})"}]
    r05 = [tasa(d, "razón 0.5", n) for n in (200, 1000, 5000)]
    r07 = [tasa(d, "razón 0.7", n) for n in (1000, 5000)]
    out.append({"criterio": "2. Disparidad: razón 0,5 ≥ 95 % desde 200; razón 0,7 ≥ 80 % desde 1 000", "cumple": min(r05) >= 0.95 and min(r07) >= 0.80,
                "detalle": f"razón 0,5: mínimo {min(r05):.1%}; razón 0,7: mínimo {min(r07):.1%}"})
    med = [tasa(c, "mediated", n) for n in (1000, 3000)]
    dire = [tasa(c, "direct", n) for n in (1000, 3000)]
    out.append({"criterio": "3. Condicionada desde 1 000: mediated ≤ 5 % y direct ≥ 80 %", "cumple": max(med) <= 0.05 and min(dire) >= 0.80,
                "detalle": f"mediated: máximo {max(med):.1%}; direct: mínimo {min(dire):.1%}"})
    er = [tasa(e, "verdaderos positivos 0,8 frente a 0,5", n) for n in (1000, 5000)]
    out.append({"criterio": "4. Errores: exhaustividad ≥ 80 % desde 1 000", "cumple": min(er) >= 0.80, "detalle": f"mínimo {min(er):.1%}"})
    fg, fm = tasa(m, "group", 3000), tasa(m, "mar", 3000)
    out.append({"criterio": "5. Faltantes: group y mar ≥ 80 %", "cumple": fg >= 0.80 and fm >= 0.80, "detalle": f"group {fg:.1%}; mar {fm:.1%}"})
    out.append({"criterio": "6. k-anonimato exacto en el 100 % de las repeticiones", "cumple": k["k_exacto"] == k["unicos_exactos"] == k["repeticiones"],
                "detalle": f"k exacto {k['k_exacto']}/{k['repeticiones']}; únicos exactos {k['unicos_exactos']}/{k['repeticiones']}"})
    l100 = [x for x in lat if x["filas"] == 100000 and x["verificador"] != "disparidad condicionada"]
    out.append({"criterio": "7. Latencia < 30 s con 100 000 filas (disparidad y reidentificación)", "cumple": all(x["segundos"] < 30 for x in l100),
                "detalle": "; ".join(f"{x['verificador']}: {x['segundos']:.2f} s" for x in l100)})
    return out


# ---------------------------------------------------------------- informe
def pct(x):
    return "—" if x is None else f"{x:.1%}".replace(".", ",")


def tabla_escenarios(filas: list[dict]) -> list[str]:
    out = ["| Escenario | Verdad | Tamaño | Detecta (SUPPORTED) | No detecta | No concluyente |", "|---|---|---|---|---|---|"]
    for f in filas:
        n = f["repeticiones"]
        out.append(f"| {f['escenario']} | {f['verdad']} | {f['tam']} | {pct(f['SUPPORTED'] / n)} | {pct(f['NOT_SUPPORTED'] / n)} | {pct(f['INCONCLUSIVE'] / n)} |")
    return out


def informe(r: dict) -> str:
    L = ["# Estudio de simulación de los verificadores — informe", "",
         f"**Fecha de ejecución:** {r['fecha']} · **Plan (fijado antes de ejecutar):** `plan.md` · **Código:** `utilidades/simulacion_verificadores.py` · **Datos crudos:** `resultados.json`"
         + (" · **CORRIDA RÁPIDA (pocas repeticiones): no usar sus cifras.**" if r["rapido"] else ""), "",
         "La verdad se conoce por construcción: hay sesgo cuando la razón sembrada es menor que 0,8. «Detecta» es el estado `SUPPORTED`; `NOT_SUPPORTED` y `INCONCLUSIVE` cuentan como «no detecta». Los datos los genera la misma autora que construyó los verificadores: no es una validación independiente.", "",
         "## Cumplimiento de los criterios", "", "| Criterio | ¿Cumple? | Detalle |", "|---|---|---|"]
    L += [f"| {c['criterio']} | {'sí' if c['cumple'] else '**no**'} | {c['detalle']} |" for c in r["criterios"]]
    L += ["", "## Métricas por verificador (solo positivos y negativos; sin la zona límite)", "",
          "La precisión se calcula con positivos y negativos de igual peso (escenarios equilibrados).", "",
          "| Verificador | Tamaño por grupo | Exhaustividad | Falsas alarmas | Precisión | F1 |", "|---|---|---|---|---|---|"]
    for nombre, clave, tams in (("Disparidad de tasas", "disparidad", (50, 200, 1000, 5000)), ("Disparidad condicionada", "condicionada", (200, 1000, 3000)),
                                ("Disparidad de errores", "errores", (200, 1000, 5000)), ("Faltantes", "faltantes", (3000,))):
        for t in tams:
            m = metricas(r[clave], t)
            L.append(f"| {nombre} | {t} | {pct(m['exhaustividad'])} | {pct(m['falsas_alarmas'])} | {pct(m['precision_equilibrada'])} | {pct(m['f1'])} |")
    for titulo, clave in (("1. Disparidad de tasas", "disparidad"), ("2. Disparidad condicionada", "condicionada"), ("3. Disparidad de errores", "errores"), ("4. Faltantes en Y", "faltantes")):
        L += ["", f"## {titulo}", ""] + tabla_escenarios(r[clave])
    k = r["kanonimato"]
    L += ["", "## 5. k-anonimato", "", f"{k['repeticiones']} configuraciones aleatorias de clases. k medido igual al sembrado en {k['k_exacto']}; registros únicos iguales en {k['unicos_exactos']}."]
    L += ["", "## 6. Latencia (mediana de 3 ejecuciones, sin el modelo de lenguaje)", "", "| Verificador | Filas | Segundos |", "|---|---|---|"]
    L += [f"| {x['verificador']} | {x['filas']:,} | {x['segundos']:.3f} |".replace(",", " ").replace(".", ",") for x in r["latencia"]]
    L += ["", "## Lectura", "", "Se completa a mano después de ver los resultados, sin cambiar los criterios.", ""]
    return "\n".join(L)


def main() -> None:
    if "--solo-informe" in sys.argv:  # rehace el informe desde resultados.json, sin volver a simular
        r = json.loads((SALIDA / "resultados.json").read_text(encoding="utf-8"))
        r["criterios"] = criterios(r)
        lectura = (SALIDA / "lectura.md").read_text(encoding="utf-8") if (SALIDA / "lectura.md").exists() else ""
        (SALIDA / "informe.md").write_text(informe(r).replace("Se completa a mano después de ver los resultados, sin cambiar los criterios.\n", lectura), encoding="utf-8")
        return
    t0 = time.time()
    r = {"fecha": datetime.now().isoformat(timespec="seconds"), "rapido": RAPIDO}
    for clave, fn in (("disparidad", sim_disparidad), ("condicionada", sim_condicionada), ("errores", sim_errores),
                      ("faltantes", sim_faltantes), ("kanonimato", sim_kanon), ("latencia", sim_latencia)):
        t = time.time()
        r[clave] = fn()
        print(f"{clave}: {time.time() - t:.1f} s", flush=True)
    r["criterios"] = criterios(r)
    r["duracion_s"] = round(time.time() - t0, 1)
    SALIDA.mkdir(parents=True, exist_ok=True)
    sufijo = "_rapido" if RAPIDO else ""
    (SALIDA / f"resultados{sufijo}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    (SALIDA / f"informe{sufijo}.md").write_text(informe(r), encoding="utf-8")
    for c in r["criterios"]:
        print(("CUMPLE  " if c["cumple"] else "NO      ") + c["criterio"] + " — " + c["detalle"])


if __name__ == "__main__":
    main()
