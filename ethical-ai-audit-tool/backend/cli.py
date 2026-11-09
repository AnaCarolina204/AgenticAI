"""Ejecutar el agente de contexto (primera capa) sobre cualquier dataset tabular, desde la terminal.

    # 1) El perfilador propone las variables y deja en blanco lo que solo una persona puede declarar
    python -m backend.cli profile datos.csv -o contexto.json

    # 2) Completa en contexto.json los campos null (dominio, Y*, descripción de Y), revisa lo propuesto y ejecuta
    python -m backend.cli context datos.csv --spec contexto.json --markdown contexto.md

    # 3) Contexto + verificación con los datos (sesgos): añade `favorable_outcome` y, si quieres, `legitimate_factors`
    python -m backend.cli audit datos.csv --spec contexto.json --technical -o auditoria.json

    # 4) Conversar con el asistente: te hace las preguntas, ejecuta las capas como utilidades y explica los resultados
    python -m backend.cli chat datos.csv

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

from .nucleo import rutas
from .capa1_contexto.presentacion import render_context_markdown, render_context_text
from .interfaz.perfilado import propose_context
from .nucleo.herramientas.lectura_csv import leer_csv

REQUIRED = ("application_domain", "intended_objective", "target_column", "target_description")


def _cmd_profile(args: argparse.Namespace) -> int:
    df = leer_csv(args.dataset)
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

    from .grafo.construir_grafo import build_context_graph  # import tardío: carga LangGraph y el índice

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


def _cmd_audit(args: argparse.Namespace) -> int:
    from .capa2_verificadores.sesgos.presentacion import render_bias_text  # import tardío: carga LangGraph, scikit-learn y el índice
    from .grafo.construir_grafo import build_audit_graph
    from .capa2_verificadores.privacidad.presentacion import render_privacy_text

    raw = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    metadata = {k: v for k, v in raw.items() if not k.startswith("_")}
    from .nucleo.modulos import normalize as normalize_modules
    from .orquestador_raiz.presentacion import render_modules_text

    try:
        modules = normalize_modules({name: False for name in (args.disable or [])})
    except ValueError as exc:
        print(f"Error: {exc}")
        return 2
    state = build_audit_graph().invoke({"dataset_reference": args.dataset, "dataset_metadata": metadata, "optional_modules": modules})

    if state.get("context_analysis"):
        print(render_context_text(state["context_analysis"], technical=args.technical))
        print("\n" + "─" * 100 + "\n")
    else:
        print("FICHA DE CONTEXTO: no se generó (falta `application_domain` u otra variable de la Capa 1; ver errores abajo).\n")
    print(render_bias_text(state, technical=args.technical))
    privacy = render_privacy_text(state, technical=args.technical)
    if privacy:
        print("\n" + privacy)
    extra = render_modules_text(state)
    if extra:
        print("\n" + extra)
    if args.output:
        Path(args.output).write_text(json.dumps(state, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        print(f"\nResultado completo (JSON): {args.output}")
    if args.informe_md:
        from .interfaz.chat.sesion import ChatSession
        from .interfaz.exportar_informe import render_report_markdown

        session = ChatSession(args.dataset, confirm=lambda f, v: True)  # solo para armar el informe con el estado ya calculado: no se vuelve a ejecutar nada
        session.declarations, session.modules, session.state = dict(metadata), modules, state
        Path(args.informe_md).write_text(render_report_markdown(session.report(), Path(args.dataset).name), encoding="utf-8")
        print(f"\nInforme completo (Markdown): {args.informe_md}")
    return 0


def _ask_confirmation(field: str, value: object) -> bool:
    print(f"\n  El asistente propone declarar:\n    {field}: {value}")
    return input("  ¿Lo confirmas? [s/n] > ").strip().lower() in ("s", "si", "sí", "y", "yes")


def _cmd_chat(args: argparse.Namespace) -> int:
    from datetime import datetime

    from .nucleo.llm.cliente import _DEFAULT_MODEL, get_llm, is_llm_available

    if not is_llm_available():
        print("El chat necesita el modelo de lenguaje: configura GOOGLE_API_KEY en el archivo .env (ver .env.example).", file=sys.stderr)
        return 2
    from .interfaz.chat.agente import ChatAgent
    from .interfaz.chat.sesion import ChatSession

    session = ChatSession(args.dataset, confirm=_ask_confirmation)
    agent = ChatAgent(session, get_llm())
    print(agent.start())
    while True:
        try:
            text = input("\nTú > ").strip()
        except (EOFError, KeyboardInterrupt):
            text = "/salir"
        if not text:
            continue
        if text == "/salir":
            break
        if text == "/declaraciones":
            print(json.dumps(session.show(), indent=2, ensure_ascii=False))
            continue
        if text.startswith("/ayuda"):
            from .interfaz.preguntas_frecuentes import FAQ, answer
            topic = text.removeprefix("/ayuda").strip()
            if not topic:
                print("\n".join(f"  /ayuda {i['id']:<15} {i['pregunta']}" for i in FAQ))
            else:
                found = answer(topic)
                print(f"{found['pregunta']}\n{found['respuesta']}\n(Documentado en: {found['donde']})" if found["ok"] else found["reason"] + " Escribe /ayuda para ver los temas.")
            continue
        print("\nAsistente > " + agent.turn(text))
    target = args.guardar or str(rutas.AUDITORIAS / f"chat-{datetime.now():%Y%m%d-%H%M%S}.json")
    print(f"\nConversación y declaraciones guardadas en {session.save(target, agent.transcript, _DEFAULT_MODEL)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="backend.cli", description="Agente de contexto para la auditoría ética de datos.")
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

    audit = sub.add_parser("audit", help="Contexto (Capa 1) + verificación de sesgos con los datos (Capa 2).")
    audit.add_argument("dataset")
    audit.add_argument("--spec", required=True, help="JSON con las variables; la Capa 2 usa además favorable_outcome y legitimate_factors.")
    audit.add_argument("-o", "--output", help="Archivo JSON donde guardar el resultado completo.")
    audit.add_argument("--technical", action="store_true", help="Mostrar umbrales y límites de cada comprobación.")
    audit.add_argument("--informe-md", metavar="ARCHIVO", help="Guarda el informe completo en Markdown (el mismo que descarga la interfaz).")
    audit.add_argument("--disable", nargs="+", metavar="MÓDULO", help="Desconecta módulos opcionales: explainability, governance, mitigation, qi_sensitivity, l_diversity, anonymization_simulation (ver backend/nucleo/modulos.py).")
    audit.set_defaults(func=_cmd_audit)

    chat = sub.add_parser("chat", help="Conversar con el asistente para formular el contexto y ejecutar la auditoría.")
    chat.add_argument("dataset")
    chat.add_argument("--guardar", help="Archivo JSON donde guardar la conversación y las declaraciones confirmadas.")
    chat.set_defaults(func=_cmd_chat)

    args = parser.parse_args(argv)
    warnings.filterwarnings("ignore")
    logging.disable(logging.CRITICAL)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
