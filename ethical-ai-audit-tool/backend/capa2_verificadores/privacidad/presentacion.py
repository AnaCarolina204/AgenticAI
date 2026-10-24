"""Presentación de la dimensión de privacidad en palabras simples."""
from __future__ import annotations

import textwrap
from typing import Any

from ...esquemas.contexto import DIM_PRIVACY

_ICON = {"SUPPORTED": "⚠️", "NOT_SUPPORTED": "➖", "INCONCLUSIVE": "❔"}


def render_privacy_text(state: dict[str, Any], technical: bool = False) -> str:
    findings = [f for f in state.get("findings", []) if f.get("dimension") == DIM_PRIVACY]
    if not findings:
        return ""
    out = ["VERIFICACIÓN CON LOS DATOS · PRIVACIDAD", "(Mide la facilidad de identificar personas. Nunca muestra valores de personas, solo columnas y conteos.)", ""]
    for f in findings:
        out.append(textwrap.fill(f"{_ICON[f['status']]} {f['summary']}", 100, subsequent_indent="    "))
        if technical:
            out += [textwrap.fill(f"    Límite: {limit}", 100, subsequent_indent="      ") for limit in f["limits"]]
        out.append("")
    return "\n".join(out).rstrip()
