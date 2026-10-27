"""Texto en palabras simples de los módulos opcionales (explicabilidad, gobernanza y mitigación) y de la cobertura por criterio, para la línea de comandos."""
from __future__ import annotations

from typing import Any


def render_modules_text(state: dict[str, Any]) -> str:
    coordination = state.get("coordination_report") or {}
    if not coordination:
        return ""
    lines = ["MÓDULOS OPCIONALES Y COBERTURA"]
    for m in coordination.get("modules", []):
        lines.append(f"  · {m['label']}: {'conectado' if m['enabled'] else 'DESCONECTADO (sus criterios no se evaluaron)'}")
    for f in state.get("findings", []):
        if f.get("agent") in ("EXPLAINABILITY_AGENT", "GOVERNANCE_RISK_AGENT", "MITIGATION_AGENT"):
            lines.append(f"\n  [{f['agent']}] {f['status']}: {f['summary']}")
            for c in (f.get("measurements") or {}).get("criteria", []):
                lines.append(f"     - {c['criterion']}: {c['status']}. {c['detail']}")
    cov = coordination.get("coverage")
    if cov:
        lines.append(f"\n  Cobertura de la taxonomía de Hoyos por criterio: {cov['evaluated']} de {cov['total']} evaluados en esta corrida "
                     f"({cov['evaluated_complete']} con cobertura completa). {cov['note']}")
    return "\n".join(lines)
