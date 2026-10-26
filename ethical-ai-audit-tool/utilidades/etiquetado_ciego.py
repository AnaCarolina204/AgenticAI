"""Etiquetado ciego de los casos de evaluación por una segunda persona, y acuerdo con las etiquetas existentes.

Para qué: las etiquetas de `evaluacion/casos/` las tradujo UNA persona (yo) a partir de lo que afirman auditores publicados. Esta herramienta deja que
otra persona repita esa traducción SIN ver las etiquetas ni la justificación (solo el contexto declarado y las citas literales de los auditores) y mide
cuánto coinciden. No decide quién tiene razón: el desacuerdo se lleva al director.

Uso:
    python utilidades/etiquetado_ciego.py generar                 # escribe evaluacion/etiquetado/{hoja_de_etiquetado.md, respuestas_PLANTILLA.json}
    python utilidades/etiquetado_ciego.py importar respuestas_ANA.json --nombre ANA   # valida y calcula el acuerdo -> acuerdo_ANA.json

Qué mide y qué no: el acuerdo entre dos personas es el techo realista de cualquier sistema que se evalúe contra estas etiquetas, no el acierto del sistema
ni el ICA de la propuesta (acierto frente a una validación experta de las pruebas de la Capa 2, que sigue sin existir). Con 5 casos las cifras son exploratorias.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.arnes_evaluacion.metricas import cohen_kappa  # noqa: E402

CASOS = ROOT / "evaluacion" / "casos"
SALIDA = ROOT / "evaluacion" / "etiquetado"
BIASES = ("FRAMING", "HISTORICAL", "SELECTION")
CONTEXT_SHOWN = ("application_domain", "intended_objective", "target_column", "target_description", "sensitive_attribute")
_QUOTE = re.compile(r"«([^»]+)»")

DEFINITIONS = """\
- **FRAMING (¿qué se mide?):** la columna Y mide un sustituto que no equivale a lo que realmente se quiere decidir (Y*), independientemente de la historia.
- **HISTORICAL (¿de dónde viene Y?):** Y mide lo real, pero su valor está contaminado por desigualdades o prácticas pasadas.
- **SELECTION (¿para quién existe Y?):** Y solo se registra para quien superó un filtro o una decisión previa.
(Definiciones del sistema, `backend/esquemas/contexto.py`; base conceptual: Suresh y Guttag, arXiv:1901.10002, §3.1–3.3.)
"""


def _load_cases() -> list[dict[str, Any]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(CASOS.glob("*.json")) if not p.name.startswith("plantilla")]


def quotes_of(case: dict[str, Any]) -> list[str]:
    """Solo las palabras literales de los auditores: nunca la traducción a FRAMING/HISTORICAL/SELECTION ni el veredicto."""
    return _QUOTE.findall(case.get("etiqueta_humana", {}).get("justificacion", ""))


def render_sheet(cases: list[dict[str, Any]]) -> str:
    out = ["# Hoja de etiquetado ciego", "",
           "Lee cada caso y responde en `respuestas_PLANTILLA.json` (cópialo con tu nombre). **No mires** `evaluacion/casos/*.json`: ahí están las etiquetas que vas a contrastar.", "",
           "## Cómo etiquetar", "",
           "Para cada tipo de sesgo responde:", "",
           "- `true` solo si **un auditor publicado lo afirma** en las citas de abajo (o en la fuente que se indica).",
           "- `false` solo si un auditor publicado afirma que **no** está. Si nadie dijo nada, **no es `false`**.",
           "- `null` si ninguna cita lo afirma ni lo niega (indeterminado).", "",
           "Alcance: `IN_SCOPE` si el uso cae en un área de alto riesgo del Anexo III del Reglamento (UE) 2024/1689 (crédito, empleo, educación, salud, justicia, etc.); si no, `OUT_OF_SCOPE`.", "",
           "### Los tres tipos", "", DEFINITIONS, "---", ""]
    for case in cases:
        ctx = case.get("contexto", {})
        out += [f"## Caso `{case['id']}`", "", f"**Fuente:** {case.get('fuente', '')}", "", "**Contexto declarado:**", ""]
        out += [f"- `{k}`: {ctx[k]}" for k in CONTEXT_SHOWN if ctx.get(k)]
        out += ["", "**Citas literales de auditores publicados:**", ""]
        qs = quotes_of(case)
        out += [f"> {q}" for q in qs] if qs else ["> (este caso no trae citas: decide con la fuente indicada arriba; si no alcanza, `null`)"]
        out += ["", "---", ""]
    return "\n".join(out)


def blank_answers(cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {"etiquetador": "", "casos": {c["id"]: {"alcance": "", **{b: "" for b in BIASES}, "comentario": ""} for c in cases},
            "_ayuda": "Escribe en alcance IN_SCOPE u OUT_OF_SCOPE y en cada sesgo true, false o null (entre comillas). Un campo vacío se rechaza."}


def _parse(value: Any) -> tuple[Optional[bool], bool]:
    """(valor, válido). true/false/null como texto o JSON; cualquier otra cosa (incluido vacío) no es válida."""
    if value is None:
        return None, True
    if isinstance(value, bool):
        return value, True
    if isinstance(value, str) and value.strip().lower() in ("true", "false", "null"):
        text = value.strip().lower()
        return (None if text == "null" else text == "true"), True
    return None, False


def validate(answers: dict[str, Any], cases: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[str]]:
    errors, clean = [], {}
    given = answers.get("casos", {})
    for case in cases:
        cid = case["id"]
        if cid not in given:
            errors.append(f"{cid}: falta el caso.")
            continue
        row, item = given[cid], {}
        scope = str(row.get("alcance", "")).strip().upper()
        if scope not in ("IN_SCOPE", "OUT_OF_SCOPE"):
            errors.append(f"{cid}: `alcance` debe ser IN_SCOPE u OUT_OF_SCOPE (no {row.get('alcance')!r}).")
        item["alcance"] = scope
        for bias in BIASES:
            raw = row.get(bias, "")
            value, ok = _parse(raw) if bias in row else (None, False)
            if not ok:
                errors.append(f"{cid}: `{bias}` debe ser true, false o null (no {raw!r}).")
            item[bias] = value
        clean[cid] = item
    extra = sorted(set(given) - {c["id"] for c in cases})
    if extra:
        errors.append(f"casos desconocidos: {extra}.")
    return clean, errors


def agreement(cases: list[dict[str, Any]], second: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Acuerdo con `etiqueta_humana`. Los `null` CUENTAN como una categoría (la mayoría de las etiquetas son true o null), a diferencia del arnés, que solo compara pares no nulos."""
    first = {c["id"]: c["etiqueta_humana"] for c in cases}
    result: dict[str, Any] = {"casos": len(cases)}
    a = [first[c["id"]]["alcance"] for c in cases]
    b = [second[c["id"]]["alcance"] for c in cases]
    result["alcance"] = {"acuerdo": round(sum(x == y for x, y in zip(a, b)) / len(a), 3), "kappa": cohen_kappa(a, b)}
    disagreements = []
    for bias in BIASES:
        a = [first[c["id"]]["sesgos"][bias] for c in cases]
        b = [second[c["id"]][bias] for c in cases]
        result[bias] = {"acuerdo": round(sum(x == y for x, y in zip(a, b)) / len(a), 3), "kappa": cohen_kappa(a, b), "n": len(a)}
        disagreements += [{"caso": c["id"], "tipo": bias, "primera_persona": x, "segunda_persona": y} for c, x, y in zip(cases, a, b) if x != y]
    result["desacuerdos"] = disagreements
    result["advertencias"] = ["Con 5 casos las cifras son exploratorias: un solo caso mueve el acuerdo 20 puntos.",
                              "El kappa puede ser poco informativo o indefinido cuando casi todas las etiquetas son iguales (ver `acuerdo`).",
                              "Esto es acuerdo entre dos personas, no el acierto del sistema ni el ICA de la propuesta."]
    return result


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("generar")
    imp = sub.add_parser("importar")
    imp.add_argument("respuestas")
    imp.add_argument("--nombre", required=True)
    args = parser.parse_args(argv)
    cases = _load_cases()

    if args.command == "generar":
        SALIDA.mkdir(parents=True, exist_ok=True)
        (SALIDA / "hoja_de_etiquetado.md").write_text(render_sheet(cases), encoding="utf-8")
        (SALIDA / "respuestas_PLANTILLA.json").write_text(json.dumps(blank_answers(cases), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Hoja y plantilla escritas en {SALIDA} ({len(cases)} casos).")
        return 0

    answers = json.loads(Path(args.respuestas).read_text(encoding="utf-8"))
    clean, errors = validate(answers, cases)
    if errors:
        print("No se importó: hay respuestas inválidas o incompletas:", *[f"  - {e}" for e in errors], sep="\n", file=sys.stderr)
        return 2
    result = {"etiquetador": args.nombre, **agreement(cases, clean), "respuestas": clean}
    SALIDA.mkdir(parents=True, exist_ok=True)
    target = SALIDA / f"acuerdo_{re.sub(r'[^A-Za-z0-9_-]', '_', args.nombre)}.json"
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Alcance: acuerdo {result['alcance']['acuerdo']}, kappa {result['alcance']['kappa']}")
    for bias in BIASES:
        print(f"{bias}: acuerdo {result[bias]['acuerdo']}, kappa {result[bias]['kappa']}")
    print(f"Desacuerdos: {len(result['desacuerdos'])} (detalle en {target})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
