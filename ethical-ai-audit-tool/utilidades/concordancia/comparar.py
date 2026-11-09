"""Concordancia con herramientas de otros auditores, paso 3 de 3: aplica los criterios de `evaluacion/concordancia/criterios.md`.

Uso:  python utilidades/concordancia/comparar.py   # escribe evaluacion/concordancia/resultados.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "evaluacion" / "concordancia"
TOL_TASA, TOL_REDONDEO = 1e-9, 5e-5


def igual_tasa(a, b) -> bool:
    if a is None or b is None or (isinstance(a, float) and math.isnan(a)) or (isinstance(b, float) and math.isnan(b)):
        return (a is None or math.isnan(a)) and (b is None or math.isnan(b))
    return abs(a - b) <= TOL_TASA


def main():
    h = json.loads((OUT / "herramienta.json").read_text(encoding="utf-8"))
    r = json.loads((OUT / "referencia.json").read_text(encoding="utf-8"))
    escenarios, valores = [], 0

    def registrar(tipo, sid, fallos, n):
        nonlocal valores
        valores += n
        escenarios.append({"tipo": tipo, "escenario": sid, "valores_comparados": n, "cumple": not fallos, "discrepancias": fallos})

    for sid, e in h["tasas"].items():
        fallos, n = [], 0
        for ref in ("aif360", "aequitas"):
            R = r["tasas"][sid][ref]
            if set(R) != {g["group"] for g in e["grupos"]}:
                fallos.append(f"{ref}: grupos distintos {sorted(R)} frente a {sorted(g['group'] for g in e['grupos'])}")
            for g in e["grupos"]:
                x = R.get(g["group"], {})
                for clave in ("n", "favorable"):
                    n += 1
                    if x.get(clave) != g[clave]:
                        fallos.append(f"{ref} {g['group']} {clave}: {x.get(clave)} frente a {g[clave]}")
                n += 1
                if not igual_tasa(x.get("rate"), g["rate"]):
                    fallos.append(f"{ref} {g['group']} tasa: {x.get('rate')} frente a {g['rate']}")
            usables = [R[g["group"]]["rate"] for g in e["grupos"] if g["usable"] and g["group"] in R]
            if e["razon"] is not None and len(usables) >= 2:
                for nombre, ref_v, v in (("razón", min(usables) / max(usables), e["razon"]), ("diferencia", max(usables) - min(usables), e["diferencia"])):
                    n += 1
                    if abs(ref_v - v) > TOL_REDONDEO:
                        fallos.append(f"{ref} {nombre}: {ref_v:.6f} frente a {v}")
        registrar("tasas", sid, fallos, n)

    for sid, e in h["errores"].items():
        fallos, n = [], 0
        for ref in ("aif360", "aequitas"):
            R = r["errores"][sid][ref]
            if set(R) != {g["group"] for g in e["grupos"]}:
                fallos.append(f"{ref}: grupos distintos")
            for g in e["grupos"]:
                x = R.get(g["group"], {})
                for clave in ("n", "real_positives", "real_negatives", "true_positives", "false_positives"):
                    n += 1
                    if x.get(clave) != g[clave]:
                        fallos.append(f"{ref} {g['group']} {clave}: {x.get(clave)} frente a {g[clave]}")
                for clave in ("tpr", "fpr"):
                    n += 1
                    if not igual_tasa(x.get(clave), g[clave]):
                        fallos.append(f"{ref} {g['group']} {clave}: {x.get(clave)} frente a {g[clave]}")
        registrar("errores", sid, fallos, n)

    for sid, e in h["privacidad"].items():
        p = r["privacidad"][sid]["pycanon"]
        fallos = [f"{c}: pyCANON {p[c]} frente a {e[c]}" for c in ("k", "clases", "l") if p[c] != e[c]]
        if math.floor(e["l_entropia"]) != p["l_entropia"]:
            fallos.append(f"l_entropia: pyCANON {p['l_entropia']} frente a {e['l_entropia']}")
        registrar("privacidad", sid, fallos, 4)

    ok = sum(s["cumple"] for s in escenarios)
    res = {"versiones_referencia": r["versiones"], "escenarios_concordantes": ok, "escenarios": len(escenarios), "valores_comparados": valores, "detalle": escenarios}
    (OUT / "resultados.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    for s in escenarios:
        print("OK   " if s["cumple"] else "FALLA", s["tipo"], s["escenario"], s["valores_comparados"], "; ".join(s["discrepancias"])[:300])
    print(f"\n{ok} de {len(escenarios)} escenarios concuerdan; {valores} valores comparados")


if __name__ == "__main__":
    main()
