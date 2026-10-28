"""Orquestador raíz (entre la Capa 2 y la Capa 3): deja constancia de qué dimensiones se ejecutaron y aplica UNA regla de coordinación entre ellas.

Qué hace y qué no. El enrutamiento sigue en el grafo y en el orquestador de sesgos: este nodo no lanza ni omite verificadores. Lee los hallazgos de las
dimensiones de sesgos y de privacidad, y registra (1) qué corrió, con su estado, y (2) la decisión sobre el atributo protegido, que es lo único con
fuente: el Reglamento de IA de la UE, art. 10, apartado 5 («en la medida en que sea estrictamente necesario para garantizar la detección y corrección
de los sesgos […] podrán tratar excepcionalmente las categorías especiales de datos personales […]», con las condiciones a–f) y, como planteamiento del
conflicto con la minimización, Veale y Binns (2017), *Big Data & Society* 4(2): la minimización choca con la necesidad de tener atributos sensibles para
auditar equidad; los autores no resuelven el conflicto legal. No inventa más reglas.

Aplicación por analogía: el art. 10(5) obliga a proveedores de sistemas de alto riesgo que entrenan modelos; esta herramienta audita datos. Tampoco
verifica las condiciones a–f (seguridad, acceso, borrado…): son obligaciones de quien audita y aquí solo se listan.
"""
from __future__ import annotations

import logging
from typing import Any

from ..esquemas.contexto import DIM_BIAS, DIM_PRIVACY
from ..grafo.estado import AuditState
from ..nucleo.enumeraciones import AgentRole
from ..nucleo.guarda_nodos import audit_node_guard
from ..nucleo.modulos import MODULE_AGENTS_IN_CORE_DIMENSION, MODULES
from .cobertura import compute_coverage

logger = logging.getLogger(__name__)

SOURCE = "Reglamento (UE) 2024/1689, art. 10, apartado 5; Veale y Binns (2017), Big Data & Society 4(2)."
ART_10_5_CONDITIONS = [
    "a) que no baste tratar otros datos (sintéticos o anonimizados) para detectar y corregir el sesgo;",
    "b) limitaciones técnicas a la reutilización y medidas de seguridad y protección de la intimidad, incluida la seudonimización;",
    "c) controles estrictos y documentación del acceso, solo para personas autorizadas y con confidencialidad;",
    "d) que no se transmitan ni se transfieran a terceros;",
    "e) eliminarlos cuando se haya corregido el sesgo o termine el período de conservación, si es anterior;",
    "f) que el registro de tratamientos explique por qué era estrictamente necesario y por qué no bastaban otros datos.",
]
LIMITS = [
    "Registra y aplica una sola regla con fuente; no planifica de forma dinámica ni decide qué verificadores se ejecutan.",
    "No verifica las condiciones a–f del art. 10(5): son obligaciones de quien audita; aquí solo se enumeran.",
    "El art. 10(5) obliga a proveedores de sistemas de IA de alto riesgo que entrenan modelos; aquí se aplica por analogía y no es una conclusión legal.",
    "Veale y Binns plantean el conflicto con la minimización pero no lo resuelven; la base legal del tratamiento de datos sensibles para auditar sesgos es discutida.",
]


def _names(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [v for v in value.split(",")]
    return [str(v).strip() for v in (value or []) if str(v).strip()]


def _dimension_row(dimension: str, findings: list[dict[str, Any]]) -> dict[str, Any]:
    mine = [f for f in findings if f.get("dimension") == dimension and f.get("agent") not in MODULE_AGENTS_IN_CORE_DIMENSION]  # los módulos opcionales de sesgos y privacidad no son verificadores del núcleo
    return {
        "dimension": dimension, "executed": bool(mine),
        "agents": [{"agent": f["agent"], "status": f["status"]} for f in mine],
        "note": None if mine else "no hay hallazgos de esta dimensión (el nodo no corrió o falló: revisa el registro de errores).",
    }


def _sensitive_attribute_decision(state: AuditState, findings: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    metadata = state.dataset_metadata
    sensitive = str(metadata.get("sensitive_attribute") or "").strip()
    if not sensitive:
        return [], []
    bias_used = any(f.get("dimension") == DIM_BIAS and f.get("agent") not in MODULE_AGENTS_IN_CORE_DIMENSION and f["status"] != "INCONCLUSIVE" for f in findings)
    minimization = next((f for f in findings if f.get("agent") == "MINIMIZATION_AGENT"), None)
    counted_needed = bool(minimization and sensitive in (minimization.get("measurements", {}).get("needed_by_audit") or {}))
    quasi = sensitive in _names(metadata.get("quasi_identifiers"))

    if bias_used:
        decision = {
            "rule": "atributo_protegido_necesario_para_auditar", "attribute": sensitive, "outcome": "conservar",
            "summary": f"«{sensitive}» se conserva: la dimensión de sesgos lo usó para comparar grupos, y el art. 10(5) del Reglamento de IA permite tratar categorías "
                       "especiales de datos en la medida en que sea estrictamente necesario para detectar sesgos.",
            "minimization_counted_it_as_needed": counted_needed, "conditions_for_the_auditor": ART_10_5_CONDITIONS, "source": SOURCE,
        }
    else:
        decision = {
            "rule": "atributo_protegido_necesario_para_auditar", "attribute": sensitive, "outcome": "necesidad_no_demostrada",
            "summary": f"«{sensitive}» está declarado, pero ninguna comprobación de sesgos pudo comparar grupos con él (todas fueron inconcluyentes). "
                       "El art. 10(5) exige que sea estrictamente necesario: si no se va a usar para auditar, la minimización pide no conservarlo.",
            "minimization_counted_it_as_needed": counted_needed, "conditions_for_the_auditor": ART_10_5_CONDITIONS, "source": SOURCE,
        }
    governance = next((f for f in findings if f.get("agent") == "GOVERNANCE_RISK_AGENT"), None)
    if governance is not None:  # el módulo de gobernanza corre antes que este nodo: sabe qué condiciones del art. 10(5) se declararon
        compliance = next((c for c in governance["measurements"].get("criteria", []) if c.get("key") == "compliance"), {})
        decision["art10_5_missing"] = compliance.get("art10_5_missing", [])
        if decision["outcome"] == "conservar" and decision["art10_5_missing"]:
            decision["summary"] += " Faltan por declarar como cumplidas las condiciones: " + ", ".join(decision["art10_5_missing"]) + "."
    else:
        decision["art10_5_missing"] = None  # módulo de gobernanza desconectado: no se sabe
    tensions = []
    if quasi:
        tensions.append({
            "attribute": sensitive,
            "summary": f"«{sensitive}» es a la vez atributo protegido y cuasi-identificador declarado: la dimensión de privacidad lo cuenta en el riesgo de "
                       "reidentificación y la de sesgos lo necesita para comparar grupos. No se resuelve de forma automática: generalizarlo o quitarlo "
                       "impediría auditar; conservarlo mantiene el riesgo.",
            "source": SOURCE,
        })
    return [decision], tensions


def coordinate(state: AuditState) -> dict[str, Any]:
    findings = list(state.findings)
    plan = (state.context_analysis or {}).get("layer1_plan")
    decisions, tensions = _sensitive_attribute_decision(state, findings)
    modules = [{"module": name, "label": spec["label"], "dimension": spec["dimension"], "enabled": bool(state.optional_modules.get(name, False)),
                "note": None if state.optional_modules.get(name, False) else "desconectado: sus criterios no se evaluaron en esta corrida."}
               for name, spec in MODULES.items()]
    return {
        "modules": modules, "coverage": compute_coverage(findings),
        "context": {"executed": state.context_analysis is not None, "plan_available": bool(plan)},
        "dimensions": [_dimension_row(DIM_BIAS, findings), _dimension_row(DIM_PRIVACY, findings)],
        "quantitative_evaluator": {"executed": state.layer2_report is not None},
        "decisions": decisions, "tensions": tensions, "limits": list(LIMITS), "source": SOURCE,
    }


@audit_node_guard(AgentRole.ROOT_ORCHESTRATOR)
def root_orchestrator_node(state: AuditState) -> dict:
    report = coordinate(state)
    logger.info("ROOT_ORCHESTRATOR: decisiones=%d tensiones=%d", len(report["decisions"]), len(report["tensions"]))
    return {"coordination_report": report}
