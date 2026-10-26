"""Ejecutar la evaluación:

    python -m backend.arnes_evaluacion --casos evaluacion/casos --repeticiones 3

Escribe `resultados.json` (todas las ejecuciones) y `resumen.md` en `evaluacion/resultados/<fecha>/`.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import warnings
from datetime import datetime
from pathlib import Path

from ..nucleo import rutas
from .casos import load_cases
from .informe import render_summary
from .ejecutor import CONFIGS, compute_metrics, evaluate_case, run_metadata
from ..nucleo.configuracion import activar_cache_llm

ROOT = rutas.RAIZ


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="backend.arnes_evaluacion", description="Evalúa el agente de contexto contra casos etiquetados.")
    parser.add_argument("--casos", nargs="+", default=[str(ROOT / "evaluacion" / "casos")], help="Carpeta(s) con casos JSON.")
    parser.add_argument("--repeticiones", type=int, default=5, help="Repeticiones por caso en las configuraciones con LLM (Gemini no es determinista).")
    parser.add_argument("--configs", default=",".join(CONFIGS), help=f"Subconjunto de: {', '.join(CONFIGS)}.")
    parser.add_argument("--cache", action="store_true", help="Guarda y reutiliza las respuestas del modelo (datos/cache_llm/): repetir la corrida solo consulta lo que falló o cambió.")
    parser.add_argument("--salida", default=str(ROOT / "evaluacion" / "resultados"))
    args = parser.parse_args(argv)
    warnings.filterwarnings("ignore")
    logging.disable(logging.CRITICAL)

    if args.cache:
        activar_cache_llm()
    configs = [c.strip() for c in args.configs.split(",") if c.strip()]
    unknown = [c for c in configs if c not in CONFIGS]
    if unknown:
        print(f"Configuraciones desconocidas: {unknown}", file=sys.stderr)
        return 2

    cases, problems = [], {}
    for folder in args.casos:
        loaded, issues = load_cases(Path(folder))
        cases += loaded
        problems.update(issues)
    for name, errors in problems.items():
        print(f"✗ {name}: " + " | ".join(errors), file=sys.stderr)
    if not cases:
        print("No hay casos válidos que evaluar.", file=sys.stderr)
        return 2

    results = []
    for i, case in enumerate(cases, start=1):
        print(f"[{i}/{len(cases)}] {case.case_id}", flush=True)
        results.append(evaluate_case(case, configs, args.repeticiones))

    meta = run_metadata(args.repeticiones, configs, len(cases))
    metrics = compute_metrics(results, cases, configs)
    out_dir = Path(args.salida) / datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "resultados.json").write_text(json.dumps({"metadatos": meta, "metricas": metrics, "casos": results}, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    summary = render_summary(meta, metrics, results, problems)
    (out_dir / "resumen.md").write_text(summary, encoding="utf-8")
    print("\n" + summary)
    print(f"\nResultados en {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
