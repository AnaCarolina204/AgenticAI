"""Cobertura de la taxonomía de Hoyos (2025) por CRITERIO, calculada por código a partir de los hallazgos de la corrida.

La propuesta define la tasa de cobertura (TCD) como la proporción de criterios del marco evaluados sobre el total de la taxonomía; el dictamen de la Capa 3 la
calcula por dimensiones (máximo 50 %). Este módulo calcula la versión por criterios, para que las dos puedan compararse; no reemplaza a la de la Capa 3.

Cada criterio tiene un nivel fijo (`level`): «completo» si el verificador lo cubre entero, «parcial» si cubre una parte, «diseñado» si solo existe el diseño y
«no_cubierto» si un CSV no puede medirlo. El nivel es una valoración del autor (pendiente de revisión). Lo que se calcula en cada corrida es si el criterio fue
EVALUADO: que su verificador exista, esté conectado y no haya salido inconcluyente.
"""
from __future__ import annotations

from typing import Any

# (dimensión, criterio, nivel, fuente de evidencia): ("agents", [agentes]) o ("sub", agente, clave) o None
CRITERIA: list[tuple[str, str, str, Any]] = [
    ("Sesgos", "Equidad", "completo", ("agents", ["DISPARITY_AGENT", "CONDITIONAL_DISPARITY_AGENT", "ERROR_DISPARITY_AGENT"])),
    ("Sesgos", "No discriminación", "parcial", ("agents", ["DISPARITY_AGENT", "CONDITIONAL_DISPARITY_AGENT", "ERROR_DISPARITY_AGENT"])),
    ("Sesgos", "Reducción de prejuicios", "parcial", ("agents", ["DISPARITY_AGENT", "CONDITIONAL_DISPARITY_AGENT", "ERROR_DISPARITY_AGENT", "MISSINGNESS_AGENT"])),
    ("Sesgos", "Justicia algorítmica", "no_cubierto", None),
    ("Explicabilidad", "Transparencia", "parcial", ("sub", "EXPLAINABILITY_AGENT", "transparency")),
    ("Explicabilidad", "Auditabilidad", "completo", ("sub", "EXPLAINABILITY_AGENT", "auditability")),
    ("Explicabilidad", "Confianza para el usuario", "diseñado", ("sub", "EXPLAINABILITY_AGENT", "user_trust")),
    ("Explicabilidad", "Explicabilidad (propia)", "diseñado", ("sub", "EXPLAINABILITY_AGENT", "own_explainability")),
    ("Privacidad", "Protección de la privacidad de los datos", "parcial", ("agents", ["REIDENTIFICATION_AGENT"])),
    ("Privacidad", "Minimización de datos", "completo", ("agents", ["MINIMIZATION_AGENT"])),
    ("Privacidad", "Anonimización", "parcial", ("agents", ["REIDENTIFICATION_AGENT"])),
    ("Privacidad", "No reidentificación", "completo", ("agents", ["REIDENTIFICATION_AGENT"])),
    ("Gobernanza", "Rendición de cuentas", "parcial", ("sub", "GOVERNANCE_RISK_AGENT", "accountability")),
    ("Gobernanza", "Cumplimiento normativo", "parcial", ("sub", "GOVERNANCE_RISK_AGENT", "compliance")),
    ("Gobernanza", "Gestión de riesgos éticos", "parcial", ("sub", "GOVERNANCE_RISK_AGENT", "risk_management")),
    ("Gobernanza", "Gestión de políticas", "parcial", ("sub", "GOVERNANCE_RISK_AGENT", "policies")),
    ("Gobernanza", "Auditoría de IA", "parcial", ("sub", "GOVERNANCE_RISK_AGENT", "ai_audit")),
]


def _evaluated(spec: Any, findings: list[dict[str, Any]]) -> tuple[bool, list[str]]:
    if spec is None:
        return False, []
    if spec[0] == "agents":
        hit = [f["agent"] for f in findings if f.get("agent") in spec[1] and f.get("status") != "INCONCLUSIVE"]
        return bool(hit), hit
    _, agent, key = spec
    for f in findings:
        if f.get("agent") == agent:
            for item in (f.get("measurements") or {}).get("criteria", []):
                if item.get("key") == key and item.get("status") != "no_evaluable":
                    return True, [agent]
    return False, []


def compute_coverage(findings: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for dimension, criterion, level, spec in CRITERIA:
        evaluated, evidence = _evaluated(spec, findings)
        rows.append({"dimension": dimension, "criterion": criterion, "level": level, "evaluated": evaluated, "evidence": evidence})
    total = len(rows)
    any_degree = sum(r["evaluated"] for r in rows)
    full_only = sum(r["evaluated"] and r["level"] == "completo" for r in rows)
    return {
        "criteria": rows, "total": total, "evaluated": any_degree, "evaluated_complete": full_only,
        "share_evaluated": round(any_degree / total, 4), "share_evaluated_complete": round(full_only / total, 4),
        "note": ("Se cuenta un criterio como evaluado si su verificador está conectado y no salió inconcluyente; «completo» y «parcial» son una valoración del autor sobre cuánto "
                 "del criterio cubre ese verificador. La tasa de cobertura del dictamen (Capa 3) se calcula por dimensiones y es otra cifra."),
    }
