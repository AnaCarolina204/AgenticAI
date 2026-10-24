"""Presentación de la verificación con los datos (dimensión de sesgos, Capa 2) en palabras simples."""
from __future__ import annotations

import textwrap
from typing import Any

_BIAS_NAMES = {"FRAMING": "ENCUADRE (¿Y mide lo que se quiere?)", "HISTORICAL": "HISTÓRICO (¿Y arrastra desigualdades pasadas?)",
               "SELECTION": "SELECCIÓN (¿para quién existe Y?)"}
_ICONS = {
    "confirmed": "✅", "explained_by_factors": "⚠️", "found_only_by_data": "⚠️", "not_confirmed": "➖", "no_signal": "➖", "supported_without_context": "✅",
    "no_signal_without_context": "➖", "not_verifiable": "❔", "verification_failed": "❌", "pending_verifier": "⏳",
}
_STATUS_TEXT = {"SUPPORTED": "respaldada por los datos", "NOT_SUPPORTED": "no respaldada por los datos", "INCONCLUSIVE": "no concluyente"}


def _wrap(prefix: str, text: str, width: int = 100) -> str:
    return textwrap.fill(f"{prefix}{text}", width, subsequent_indent=" " * len(prefix))


def render_bias_text(state: dict[str, Any], technical: bool = False) -> str:
    report = state.get("bias_report")
    if not report:
        return "VERIFICACIÓN CON LOS DATOS: no se generó el informe de sesgos (ver el registro de errores)."
    out = ["VERIFICACIÓN CON LOS DATOS · SESGOS", "(Cada sospecha de la Capa 1 se contrasta con cálculos sobre el CSV. Son indicios, no veredictos.)", ""]
    for row in report["rows"]:
        out.append(f"{_ICONS[row['verdict']]} {_BIAS_NAMES[row['bias_type']]}")
        out.append(_wrap("    ", row["reading"]))
        if row.get("finding_summary"):
            out.append(_wrap("    · ", row["finding_summary"]))
        if row.get("detail") and row["verdict"] in ("not_verifiable", "pending_verifier"):
            out.append(_wrap("    · Motivo: ", row["detail"]))
        for refinement in row.get("refinements", []):
            out.append(_wrap("    ↳ Disparidad condicionada: ", refinement["summary"]))
        out.append("")
    if report.get("errors"):
        out += ["REGISTRO DE ERRORES", *[_wrap("  - ", e) for e in report["errors"]], ""]
    if technical:
        findings = state.get("findings") or []
        out.append("DETALLE TÉCNICO")
        for finding in findings:
            out.append(f"  [{finding['agent']}] {_STATUS_TEXT[finding['status']]}")
            thresholds = ", ".join(f"{k}={v}" for k, v in finding["thresholds"].items() if k != "nota")
            out.append(_wrap("    Umbrales (convenciones): ", thresholds))
            out += [_wrap("    Límite: ", limit) for limit in finding["limits"]]
        out.append("")
    return "\n".join(out).rstrip()
