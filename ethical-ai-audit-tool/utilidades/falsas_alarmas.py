"""Falsas alarmas con datos reales sin sesgo (prueba de permutación).

Criterios fijados antes de ejecutar en `evaluacion/falsas_alarmas/criterios.md`. En cada repetición se baraja al azar la columna
del grupo: los datos siguen siendo reales, pero el grupo ya no guarda relación con el resultado, así que todo `SUPPORTED` es
una falsa alarma. Reutiliza los escenarios y los cargadores de `utilidades/concordancia/preparar.py`.

Uso:  python utilidades/falsas_alarmas.py     # escribe evaluacion/falsas_alarmas/resultados.json
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "utilidades" / "concordancia"))
import preparar as P  # noqa: E402
from backend.capa2_verificadores.sesgos.disparidad_errores.verificador import check_error_disparity  # noqa: E402
from backend.capa2_verificadores.sesgos.disparidad_tasas.verificador import check_disparity  # noqa: E402

REPETICIONES = 200
SUBMUESTRA = 500
SALIDA = ROOT / "evaluacion" / "falsas_alarmas"
LIM_ESCENARIO, LIM_TOTAL = 0.08, 0.05


def _tasas(args):
    sid, carga_idx, y, fav, a, submuestra = args
    df = P.TASAS[carga_idx][1]()[[y, a]].dropna().reset_index(drop=True)
    estados = Counter()
    for r in range(REPETICIONES):
        rng = np.random.default_rng(20261108 + r)
        d = df.sample(n=SUBMUESTRA, random_state=int(rng.integers(1 << 31))).reset_index(drop=True) if submuestra and len(df) > SUBMUESTRA else df
        d = d.assign(**{a: rng.permutation(d[a].to_numpy())})
        estados[check_disparity(d, y, a, fav).status.value] += 1
    return sid, dict(estados), len(df)


def _errores(args):
    sid, archivo, dcol, fav, gt, pos, a = args
    df = pd.read_csv(archivo)
    estados = Counter()
    for r in range(REPETICIONES):
        rng = np.random.default_rng(20261108 + r)
        d = df.assign(**{a: rng.permutation(df[a].to_numpy())})
        estados[check_error_disparity(d, dcol, fav, gt, pos, a).status.value] += 1
    return sid, dict(estados), len(df)


def resumen(nombre, filas):
    total_alarmas = sum(f["estados"].get("SUPPORTED", 0) for f in filas)
    total = sum(sum(f["estados"].values()) for f in filas)
    for f in filas:
        f["falsas_alarmas"] = f["estados"].get("SUPPORTED", 0) / sum(f["estados"].values())
        f["cumple"] = f["falsas_alarmas"] <= LIM_ESCENARIO
    return {"bloque": nombre, "escenarios": filas, "falsas_alarmas_total": total_alarmas / total, "cumple_total": total_alarmas / total <= LIM_TOTAL,
            "repeticiones": total}


def main():
    con = json.loads((ROOT / "evaluacion" / "concordancia" / "herramienta.json").read_text(encoding="utf-8"))
    datos = ROOT / "evaluacion" / "concordancia" / "datos"
    tareas_t = [(sid, i, y, fav, a, False) for i, (sid, _, y, fav, a) in enumerate(P.TASAS)]
    tareas_s = [(sid, i, y, fav, a, True) for i, (sid, _, y, fav, a) in enumerate(P.TASAS)]
    tareas_e = [(sid, str(datos / e["archivo"]), e["decision"], e["favorable"], e["real"], e["positivo"], e["atributo"]) for sid, e in con["errores"].items()]
    with ProcessPoolExecutor() as ex:
        completos = list(ex.map(_tasas, tareas_t))
        pequenos = list(ex.map(_tasas, tareas_s))
        errores = list(ex.map(_errores, tareas_e))
    fila = lambda r: {"escenario": r[0], "filas": r[2], "estados": r[1]}  # noqa: E731
    res = [resumen("tasas_completos", [fila(r) for r in completos]), resumen("tasas_submuestra_500", [fila(r) for r in pequenos]),
           resumen("errores", [fila(r) for r in errores])]
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "resultados.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    cumplidos = total = 0
    for b in res:
        print(f"\n== {b['bloque']}: falsas alarmas totales {100 * b['falsas_alarmas_total']:.2f} % ({'OK' if b['cumple_total'] else 'FALLA'})")
        for f in b["escenarios"]:
            print(("OK   " if f["cumple"] else "FALLA"), f"{f['escenario']:<28} {100 * f['falsas_alarmas']:5.1f} %  {f['estados']}")
        cumplidos += sum(f["cumple"] for f in b["escenarios"]) + b["cumple_total"]
        total += len(b["escenarios"]) + 1
    print(f"\n{cumplidos} de {total} criterios cumplidos")


if __name__ == "__main__":
    main()
