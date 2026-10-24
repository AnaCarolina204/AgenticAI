"""Orquestador de sesgos (Capa 2): decide qué verificadores lanzar, y después contrasta lo que sospechaba la Capa 1 con
lo que midieron los datos. Es DETERMINISTA: las cifras las calculan los agentes y el orquestador solo ordena y compara.
(Una elección de comprobaciones con LLM, sobre un menú fijo, es una extensión posible; no es necesaria hoy.)"""
from __future__ import annotations

from typing import Any, Optional

from ...nucleo.esquema import BiasType
from ...nucleo.hallazgos import FindingStatus
from ...nucleo.ontologia.enumeraciones import AgentRole
from ...nucleo.ontologia.estado import AuditState
from ...nucleo.guarda_nodos import audit_node_guard, context_suspicion

# Menú fijo: cada comprobación, el nodo que la ejecuta y el sesgo de la Capa 1 que verifica.
CHECKS: dict[str, dict[str, Any]] = {
    "disparity": {"node": "disparity_agent", "agent": "DISPARITY_AGENT", "bias": BiasType.HISTORICAL.value, "primary": True},
    "missingness": {"node": "missingness_agent", "agent": "MISSINGNESS_AGENT", "bias": BiasType.SELECTION.value, "primary": True},
    # Indicio de sesgo de medición/encuadre: compara la decisión registrada con un resultado real declarado (si no hay, es INCONCLUSIVE).
    "error_disparity": {"node": "error_disparity_agent", "agent": "ERROR_DISPARITY_AGENT", "bias": BiasType.FRAMING.value, "primary": True},
    # Refinamiento del anterior (mismo sesgo): no reemplaza su veredicto, lo matiza.
    "conditional_disparity": {"node": "conditional_disparity_agent", "agent": "CONDITIONAL_DISPARITY_AGENT", "bias": BiasType.HISTORICAL.value, "primary": False},
}
CHECK_NODES = [c["node"] for c in CHECKS.values()]
NO_VERIFIER: dict[str, str] = {}  # todos los sesgos de la Capa 1 tienen ya un agente verificador

_VERDICT_TEXT = {
    "confirmed": "La Capa 1 lo sospechaba y los datos lo respaldan.",
    "found_only_by_data": "La Capa 1 no lo sospechaba, pero los datos lo respaldan (la sospecha por texto se quedó corta).",
    "not_confirmed": "La Capa 1 lo sospechaba, pero los datos no muestran el patrón (no equivale a descartarlo).",
    "no_signal": "Ni la Capa 1 lo sospechaba ni los datos muestran el patrón.",
    "supported_without_context": "Los datos respaldan el patrón (la Capa 1 no entregó sospechas con las que contrastar: uso fuera de cobertura u omitida).",
    "no_signal_without_context": "Los datos no muestran el patrón (la Capa 1 no entregó sospechas con las que contrastar: uso fuera de cobertura u omitida).",
    "explained_by_factors": "Los datos muestran la brecha, pero desaparece al controlar por los factores legítimos que declaró quien audita. "
                            "Eso no la descarta: si alguno de esos factores es a su vez consecuencia de la discriminación, controlar por él puede ocultarla.",
    "not_verifiable": "Los datos no alcanzan para verificarlo (ver el motivo).",
    "verification_failed": "El agente verificador falló y no entregó hallazgo (ver el registro de errores).",
    "pending_verifier": "Todavía no existe un agente que lo verifique con los datos.",
}


def _verdict(suspected: Optional[bool], status: FindingStatus) -> str:
    if status == FindingStatus.INCONCLUSIVE:
        return "not_verifiable"
    supported = status == FindingStatus.SUPPORTED
    if suspected is None:
        return "supported_without_context" if supported else "no_signal_without_context"
    return ("confirmed" if suspected else "found_only_by_data") if supported else ("not_confirmed" if suspected else "no_signal")


@audit_node_guard(AgentRole.BIAS_ORCHESTRATOR)
def bias_planner_node(state: AuditState) -> dict:
    """Arma el plan: todas las comprobaciones del menú (cuestan poco y cada una explica por qué no puede si no puede),
    ordenadas con las que la Capa 1 sospechaba primero. Las ejecuta LangGraph en paralelo."""
    entries = []
    for check, spec in CHECKS.items():
        suspected = context_suspicion(state.context_analysis, spec["bias"])
        entries.append({
            "check": check, "node": spec["node"], "bias_type": spec["bias"], "context_suspected": suspected,
            "priority": "alta" if suspected else "normal",
            "why": "la Capa 1 sospechaba este sesgo" if suspected else (
                "la Capa 1 no lo sospechaba: se verifica igual, porque la sospecha por texto puede quedarse corta"
                if suspected is False else "no hubo ficha de contexto: se verifica sin priorizar"),
        })
    entries.sort(key=lambda e: e["priority"] != "alta")
    return {"bias_plan": {"checks": entries, "context_available": state.context_analysis is not None}}


def route_checks(state: AuditState) -> list[str]:
    """Nodos que lanza el plan (en paralelo). Si no hay plan, corre el menú completo."""
    plan = state.bias_plan
    return [e["node"] for e in plan["checks"]] if plan else list(CHECK_NODES)


@audit_node_guard(AgentRole.BIAS_ORCHESTRATOR)
def bias_consolidator_node(state: AuditState) -> dict:
    """Contrasta, tipo de sesgo por tipo de sesgo, la hipótesis de la Capa 1 con el hallazgo del verificador."""
    primary_agents = {spec["agent"]: spec["bias"] for spec in CHECKS.values() if spec["primary"]}
    refiners = {spec["agent"]: spec["bias"] for spec in CHECKS.values() if not spec["primary"]}
    by_bias: dict[str, dict[str, Any]] = {}
    refinements: dict[str, list[dict[str, Any]]] = {}
    for finding in state.findings:
        agent = finding.get("agent")
        if agent in primary_agents:
            by_bias[primary_agents[agent]] = finding
        elif agent in refiners:
            refinements.setdefault(refiners[agent], []).append(
                {"agent": agent, "status": finding["status"], "summary": finding["summary"], "reason": finding.get("reason")}
            )

    ran = {e["bias_type"] for e in (state.bias_plan or {}).get("checks", [])} or {c["bias"] for c in CHECKS.values()}
    rows = []
    for bias in BiasType:
        suspected = context_suspicion(state.context_analysis, bias.value)
        finding = by_bias.get(bias.value)
        if bias.value not in {c["bias"] for c in CHECKS.values()}:
            verdict, note = "pending_verifier", NO_VERIFIER.get(bias.value)
        elif finding is None:
            verdict, note = "verification_failed", None
        else:
            verdict, note = _verdict(suspected, FindingStatus(finding["status"])), finding.get("reason")
            # Si la comparación simple respalda la brecha pero la condicionada (por factores declarados) dice que no persiste, el titular no puede ser «confirmado».
            if finding["status"] == FindingStatus.SUPPORTED.value and any(r["status"] == FindingStatus.NOT_SUPPORTED.value for r in refinements.get(bias.value, [])):
                verdict = "explained_by_factors"
        rows.append({
            "bias_type": bias.value, "context_suspected": suspected, "verifier_status": finding["status"] if finding else None,
            "verdict": verdict, "reading": _VERDICT_TEXT[verdict], "detail": note,
            "finding_summary": finding["summary"] if finding else None, "refinements": refinements.get(bias.value, []),
        })
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    return {"bias_report": {"rows": rows, "counts": counts, "checks_ran": sorted(ran), "errors": list(state.error_log)}}
