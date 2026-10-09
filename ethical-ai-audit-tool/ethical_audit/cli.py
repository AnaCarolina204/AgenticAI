"""Auditar cualquier dataset tabular desde la terminal, en dos pasos.

    # 1) El perfilador propone el mapeo de columnas y deja en blanco lo que solo una persona puede declarar
    python -m ethical_audit.cli profile datos.csv -o spec.json

    # 2) Completa en spec.json los campos null (dominio, Y*, descripción de Y), revisa lo propuesto y audita
    python -m ethical_audit.cli run datos.csv --spec spec.json -o reporte.json

`run` valida la especificación contra el CSV y se detiene (código 2) listando TODOS los problemas
antes de gastar una auditoría; nunca rellena lo que falta con valores de otro caso.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import textwrap
import warnings
from pathlib import Path

import pandas as pd
from pydantic import ValidationError

from .audit_spec import AuditSpec, validate_spec
from .explain import render_markdown
from .profiling import propose_spec


def _cmd_profile(args: argparse.Namespace) -> int:
    df = pd.read_csv(args.dataset)
    spec = propose_spec(df)
    text = json.dumps(spec, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
        print(f"Borrador de especificación escrito en {args.output} ({len(df)} filas, {df.shape[1]} columnas).")
    else:
        print(text)
    print("\nRevisa lo propuesto y COMPLETA lo que solo una persona puede declarar:", ", ".join(spec["_needs_human"]))
    for warning in spec["_warnings"]:
        print(f"  ! {warning}")
    preview = spec.get("_group_preview")
    if preview:
        print(f"\nVista previa de '{spec['sensitive_attribute']}' -> tasa de '{spec['target_column']}'={spec['favorable_outcome']!r}:")
        for group, rate in preview["favorable_rate_by_group"].items():
            print(f"  {group}: {rate:.1%} (n={preview['group_sizes'][group]})")
        print(f"  Disparate Impact del peor par: {preview['worst_pair_disparate_impact']}")
    return 0


def _load_spec(path: str) -> AuditSpec | None:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    pending = [k for k in raw.get("_needs_human", []) if raw.get(k) in (None, "", [])]
    try:
        return AuditSpec.from_dict(raw)
    except ValidationError as exc:
        print("La especificación está incompleta o es inválida:", file=sys.stderr)
        missing = [".".join(map(str, e["loc"])) for e in exc.errors() if e["type"] in ("missing", "string_type", "bool_type", "int_type")]
        for name in dict.fromkeys(pending + missing):
            print(f"  - falta declarar '{name}'", file=sys.stderr)
        for error in exc.errors():
            if error["type"] not in ("missing", "string_type", "bool_type", "int_type"):
                print(f"  - {'.'.join(map(str, error['loc']))}: {error['msg']}", file=sys.stderr)
        return None


def _cmd_run(args: argparse.Namespace) -> int:
    spec = _load_spec(args.spec)
    if spec is None:
        return 2
    df = pd.read_csv(args.dataset)

    validation = validate_spec(spec, df)
    for warning in validation.warnings:
        print(f"  ! {warning}")
    if not validation.ok:
        print("La especificación no cuadra con el dataset; no se audita:", file=sys.stderr)
        for error in validation.errors:
            print(f"  - {error}", file=sys.stderr)
        return 2

    from .graph.build_graph import build_audit_graph  # import tardío: carga LangGraph, spaCy, etc.

    state = build_audit_graph().invoke(
        {
            "dataset_reference": args.dataset,
            "dataset_metadata": spec.to_dataset_metadata(df),
            "model_reference": spec.model_path,
        }
    )
    report = state["final_report"]
    _print_plain(report["plain_language"])
    if args.technical:
        _print_technical(report)
    if args.markdown:
        Path(args.markdown).write_text(render_markdown(report), encoding="utf-8")
        print(f"\nInforme en palabras simples: {args.markdown}")
    if args.output:
        Path(args.output).write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        print(f"\nReporte completo en {args.output}")
    return 0


def _print_plain(plain: dict) -> None:
    icons = {"LOW": "🟢", "MEDIUM": "🟡", "HIGH": "🟠", "CRITICAL": "🔴"}
    print(f"\n{icons[plain['overall_severity']]} RESULTADO: {plain['overall_label'].upper()}")
    print(textwrap.fill(plain["verdict"], 100))
    print("\nLO MÁS IMPORTANTE")
    for line in plain["summary"][1:]:
        print(textwrap.fill(f"  • {line}", 100, subsequent_indent="    "))
    print("\nPOR ÁREA")
    for area in plain["by_dimension"]:
        print(f"  {icons[area['severity']]} {area['dimension']}: {area['severity_label']}. {area['summary']}")
    ctx = plain.get("context")
    if ctx:
        print("\nCONTEXTO")
        for line in ctx["points"]:
            print(textwrap.fill(f"  • {line}", 100, subsequent_indent="    "))
    if plain["not_evaluated"]:
        print("\nNO SE PUDO EVALUAR")
        for line in plain["not_evaluated"]:
            print(textwrap.fill(f"  • {line}", 100, subsequent_indent="    "))
    print("\nPara cada revisión explicada paso a paso use --markdown informe.md; para las cifras técnicas, --technical.")


def _print_technical(report: dict) -> None:
    print(f"\n--- DETALLE TÉCNICO ---\nRIESGO GLOBAL: {report['overall_risk_level']}")
    print("Por dimensión:", report["risk_by_dimension"])
    context = report.get("context")
    if context:
        grounding = context["grounding"]
        print(
            f"\nCONTEXTO ({context['analysis_source']}): riesgo {context['risk_level']}, "
            f"sesgo de encuadre={context['framing_bias_detected']}, "
            f"fundamentado={grounding['status']} ({len(grounding['citations'])} citas normativas)"
        )
    print("\nHALLAZGOS:")
    for finding in report["findings"]:
        print(f"  [{finding['risk_level']:<8}] {finding['ethical_dimension']:<14} {finding['metric_name']} = {finding['metric_value']}")
    if report["errors"]:
        print("\nNO EVALUADO / ERRORES:")
        for error in report["errors"]:
            print(f"  - {error}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ethical_audit.cli", description="Auditoría ética de cualquier dataset tabular.")
    sub = parser.add_subparsers(dest="command", required=True)

    profile = sub.add_parser("profile", help="Proponer la especificación de auditoría a partir del CSV.")
    profile.add_argument("dataset")
    profile.add_argument("-o", "--output", help="Archivo JSON donde guardar el borrador.")
    profile.set_defaults(func=_cmd_profile)

    run = sub.add_parser("run", help="Validar la especificación y ejecutar la auditoría.")
    run.add_argument("dataset")
    run.add_argument("--spec", required=True, help="JSON de especificación (salida de `profile`, completado).")
    run.add_argument("-o", "--output", help="Archivo JSON donde guardar el reporte completo.")
    run.add_argument("--markdown", help="Archivo .md donde guardar el informe en palabras simples.")
    run.add_argument("--technical", action="store_true", help="Mostrar también el detalle técnico (métricas y valores).")
    run.set_defaults(func=_cmd_run)

    args = parser.parse_args(argv)
    warnings.filterwarnings("ignore")
    logging.disable(logging.CRITICAL)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
