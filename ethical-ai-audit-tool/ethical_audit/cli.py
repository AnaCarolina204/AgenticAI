"""Ejecutar el agente de contexto (primera capa) sobre cualquier dataset tabular, desde la terminal.

    # 1) El perfilador propone las variables y deja en blanco lo que solo una persona puede declarar
    python -m ethical_audit.cli profile datos.csv -o contexto.json

    # 2) Completa en contexto.json los campos null (dominio, Y*, descripción de Y), revisa lo propuesto y ejecuta
    python -m ethical_audit.cli context datos.csv --spec contexto.json --markdown contexto.md

Si falta una variable o una columna declarada no existe, el agente se detiene y lo dice (código 2): nunca
rellena con valores de otro caso.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import warnings
from pathlib import Path

import pandas as pd

from .context.render import render_context_markdown, render_context_text
from .profiling import propose_context

REQUIRED = ("application_domain", "intended_objective", "target_column", "target_description")


def _cmd_profile(args: argparse.Namespace) -> int:
    df = pd.read_csv(args.dataset)
    spec = propose_context(df)
    text = json.dumps(spec, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
        print(f"Borrador escrito en {args.output} ({len(df)} filas, {df.shape[1]} columnas).")
    else:
        print(text)
    print("\nRevisa lo propuesto y COMPLETA lo que solo una persona puede declarar:", ", ".join(spec["_needs_human"]))
    for warning in spec["_warnings"]:
        print(f"  ! {warning}")
    return 0


def _cmd_context(args: argparse.Namespace) -> int:
    raw = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    metadata = {k: v for k, v in raw.items() if not k.startswith("_")}
    missing = [k for k in REQUIRED if metadata.get(k) in (None, "", [])]
    if missing:
        print("Faltan variables que solo una persona puede declarar:", file=sys.stderr)
        for name in missing:
            print(f"  - {name}", file=sys.stderr)
        return 2

    from .graph.build_graph import build_context_graph  # import tardío: carga LangGraph y el índice

    state = build_context_graph().invoke({"dataset_reference": args.dataset, "dataset_metadata": metadata})
    if state.get("error_log"):
        print("El agente de contexto no pudo ejecutarse:", file=sys.stderr)
        for error in state["error_log"]:
            print(f"  - {error}", file=sys.stderr)
        return 2

    analysis = state["context_analysis"]
    print(render_context_text(analysis, technical=args.technical))
    if args.markdown:
        Path(args.markdown).write_text(render_context_markdown(analysis), encoding="utf-8")
        print(f"\nInforme de contexto: {args.markdown}")
    if args.output:
        Path(args.output).write_text(json.dumps(analysis, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Análisis completo (JSON): {args.output}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ethical_audit.cli", description="Agente de contexto para la auditoría ética de datos.")
    sub = parser.add_subparsers(dest="command", required=True)

    profile = sub.add_parser("profile", help="Proponer las variables de entrada a partir del CSV.")
    profile.add_argument("dataset")
    profile.add_argument("-o", "--output", help="Archivo JSON donde guardar el borrador.")
    profile.set_defaults(func=_cmd_profile)

    context = sub.add_parser("context", help="Ejecutar el agente de contexto.")
    context.add_argument("dataset")
    context.add_argument("--spec", required=True, help="JSON con las variables (salida de `profile`, completado).")
    context.add_argument("-o", "--output", help="Archivo JSON donde guardar el análisis completo.")
    context.add_argument("--markdown", help="Archivo .md donde guardar el informe en palabras simples.")
    context.add_argument("--technical", action="store_true", help="Mostrar también citas, fundamentación e instrucciones técnicas.")
    context.set_defaults(func=_cmd_context)

    args = parser.parse_args(argv)
    warnings.filterwarnings("ignore")
    logging.disable(logging.CRITICAL)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
