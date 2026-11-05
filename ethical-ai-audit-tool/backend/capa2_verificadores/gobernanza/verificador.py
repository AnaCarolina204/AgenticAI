"""Módulo opcional de gobernanza y gestión de riesgos (dimensión «Gobernanza y gestión de riesgos de IA» de Hoyos, 2025). ALCANCE LIMITADO, dicho de entrada:

Casi todos los criterios de Hoyos aquí son organizacionales: ni un CSV ni este código pueden verificar que alguien rinda cuentas o que una política se cumpla.
Este módulo hace dos cosas: (1) comprueba que existan las DECLARACIONES de quien audita (no que sean ciertas ni que se cumplan) y (2) consolida un registro de
riesgos con los hallazgos que respaldan una brecha. Lo que la persona no declara se informa como «falta»; nunca se supone.

Criterios de Hoyos que cubre, y qué se mira en cada uno:
- Rendición de cuentas: `accountable_party` declarado.
- Cumplimiento normativo: la Capa 1 clasificó el uso (Anexo III del Reglamento de IA) y, si hay atributo protegido, que se hayan declarado las condiciones a) a f)
  del art. 10(5) del Reglamento (leído: apartado 5 completo) como cumplidas.
- Gestión de riesgos éticos: registro de riesgos a partir de los hallazgos SUPPORTED (hallazgo, dimensión, resumen; qué hacer lo decide una persona).
- Gestión de políticas: `policies` declaradas (y, si existe, `human_oversight`).
- Auditoría de IA: `audit_scope` declarado (interna o externa).

Semántica del estado: SUPPORTED = se observa la BRECHA (faltan declaraciones); NOT_SUPPORTED = no se observa. Nunca es INCONCLUSIVE: «falta una declaración» es una respuesta, no una duda.
"""
from __future__ import annotations

from typing import Any, Optional

from ...esquemas.contexto import DIM_GOV
from ...esquemas.hallazgos import Finding, FindingStatus
from ...nucleo.art10_2 import ART_10_2
from ...nucleo.modulos import ALL_MODULE_AGENTS

AGENT = "GOVERNANCE_RISK_AGENT"
ART_10_5_LETTERS = ("a", "b", "c", "d", "e", "f")
AUDIT_SCOPES = ("interna", "externa")
OWN_AGENTS = {AGENT} | ALL_MODULE_AGENTS  # el registro de riesgos no se alimenta de sí mismo ni de los módulos opcionales (documentación, propuestas y simulaciones no son un riesgo del dataset)
_LIMITS = [
    "Comprueba que la declaración EXISTE, no que sea cierta ni que se cumpla: no verifica roles, políticas, supervisión humana ni las condiciones del art. 10(5).",
    "El registro de riesgos solo consolida los hallazgos de esta auditoría; no es una evaluación de impacto ético ni cubre riesgos que los verificadores no miden.",
    "El art. 10(5) obliga a proveedores de sistemas de IA de alto riesgo que entrenan modelos; aquí se usa por analogía para una auditoría de datos y no es una conclusión legal.",
    "Qué roles y políticas hay que declarar es criterio del autor, tomado de la descripción de Hoyos (2025); cada organización tendrá los suyos.",
]


def _thresholds() -> dict[str, Any]:
    return {"nota": "sin umbral numérico: cuenta qué declaraciones están presentes (criterio del autor)"}


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _list(value: Any) -> list[str]:
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    return [v.strip() for v in str(value or "").split(",") if v.strip()]


def risk_register(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Un renglón por hallazgo que respalda una brecha. No propone acciones: qué hacer lo decide una persona."""
    return [
        {"agent": f["agent"], "dimension": f.get("dimension"), "bias_type": f.get("bias_type"), "summary": f.get("summary"), "limits": f.get("limits", []),
         "requires_human_decision": True}
        for f in findings if f.get("status") == "SUPPORTED" and f.get("agent") not in OWN_AGENTS
    ]


_BIAS_AGENTS = {"DISPARITY_AGENT", "CONDITIONAL_DISPARITY_AGENT", "MISSINGNESS_AGENT", "ERROR_DISPARITY_AGENT"}
_ESTADO = {2: "presente", 1: "parcial", 0: "sin evidencia"}


def data_governance_evidence(metadata: dict[str, Any], findings: list[dict[str, Any]], context_analysis: Optional[dict[str, Any]]) -> list[dict[str, Any]]:
    """Para cada práctica del art. 10(2) del Reglamento, si HAY EVIDENCIA en esta auditoría: lo declarado, o un verificador que corrió sin quedar inconcluyente. Es evidencia presente, no
    cumplimiento: no se juzga si la práctica es adecuada. Qué evidencia cuenta para cada letra es criterio del autor."""
    ran = {f.get("agent") for f in findings if f.get("status") != "INCONCLUSIVE"}
    bias_ran = bool(ran & _BIAS_AGENTS)
    hypotheses = bool((context_analysis or {}).get("bias_hypotheses"))
    has = lambda key: bool(_text(metadata.get(key)))  # noqa: E731
    level = {
        "a": (int(has("intended_objective")) + int(has("target_description"))),
        "b": int(has("data_origin")) + int(has("dataset_original_purpose")),
        "c": 2 if has("cleaning_applied") else 0,
        "d": 2 if hypotheses and has("target_description") else int(hypotheses or has("target_description")),
        "e": 1 if bias_ran else 0,  # mide cuántos casos hay por grupo; no evalúa si los datos son adecuados
        "f": 2 if bias_ran else 0,
        "g": 1 if (bias_ran or "MITIGATION_AGENT" in ran) else 0,  # detectar sí; prevenir y mitigar solo se propone (reponderación)
        "h": int("MISSINGNESS_AGENT" in ran) + int(has("known_limitations")),
    }
    out = []
    for letter, info in ART_10_2.items():
        score = min(level[letter], 2)
        out.append({"letter": letter, "ref": f"art. 10(2)({letter})", "practice": info["practice"], "quote": info["quote"], "evidence": _ESTADO[score]})
    return out


def check_governance(metadata: dict[str, Any], findings: list[dict[str, Any]], context_analysis: Optional[dict[str, Any]]) -> Finding:
    criteria: list[dict[str, Any]] = []

    owner = _text(metadata.get("accountable_party"))
    criteria.append({"key": "accountability", "criterion": "Rendición de cuentas", "status": "declarado" if owner else "falta",
                     "detail": "responsable declarado." if owner else "falta declarar quién responde por los datos y por las decisiones del modelo (`accountable_party`)."})

    classified = bool((context_analysis or {}).get("normative_risk_category"))
    needs_conditions = bool(_text(metadata.get("sensitive_attribute")))
    declared = {c.lower() for c in _list(metadata.get("art10_5_conditions"))}
    missing_letters = [c for c in ART_10_5_LETTERS if c not in declared] if needs_conditions else []
    if not classified and not needs_conditions:
        compliance = ("no_evaluable", "la Capa 1 no clasificó el uso y no hay atributo protegido declarado: no hay nada que comprobar.")
    elif missing_letters or not classified:
        parts = []
        if not classified:
            parts.append("la Capa 1 no clasificó el uso (no hay ficha de contexto)")
        if missing_letters:
            parts.append("faltan por declarar como cumplidas las condiciones del art. 10(5): " + ", ".join(missing_letters))
        compliance = ("falta", "; ".join(parts) + ".")
    else:
        compliance = ("declarado", "uso clasificado por la Capa 1 y condiciones a) a f) del art. 10(5) declaradas.")
    criteria.append({"key": "compliance", "criterion": "Cumplimiento normativo", "status": compliance[0], "detail": compliance[1],
                     "art10_5_missing": missing_letters, "art10_5_applies": needs_conditions})

    register = risk_register(findings)
    criteria.append({"key": "risk_management", "criterion": "Gestión de riesgos éticos", "status": "registrado" if findings else "no_evaluable",
                     "detail": (f"{len(register)} hallazgo(s) respaldan una brecha y quedan en el registro de riesgos." if findings
                                else "no hay hallazgos de los verificadores con los que armar el registro.")})

    policies = _list(metadata.get("policies"))
    criteria.append({"key": "policies", "criterion": "Gestión de políticas", "status": "declarado" if policies else "falta",
                     "detail": (f"{len(policies)} política(s) declarada(s)" + ("; supervisión humana declarada." if _text(metadata.get('human_oversight')) else "."))
                     if policies else "falta declarar las políticas internas aplicables (uso de datos, supervisión humana, respuesta a incidentes) (`policies`)."})

    scope = _text(metadata.get("audit_scope")).lower()
    criteria.append({"key": "ai_audit", "criterion": "Auditoría de IA", "status": "declarado" if scope in AUDIT_SCOPES else "falta",
                     "detail": f"auditoría {scope}; esta herramienta cubre solo la parte técnica de los datos." if scope in AUDIT_SCOPES
                     else "falta declarar si la auditoría es interna o externa (`audit_scope`)."})

    gaps = [c["criterion"] for c in criteria if c["status"] == "falta"]
    status = FindingStatus.SUPPORTED if gaps else FindingStatus.NOT_SUPPORTED
    summary = (f"Faltan declaraciones de gobernanza en {len(gaps)} de {len(criteria)} criterios: {', '.join(gaps)}. " if gaps
               else f"Los {len(criteria)} criterios de gobernanza tienen su declaración. ") + \
              f"El registro de riesgos reúne {len(register)} hallazgo(s) con brecha. Comprueba que las declaraciones existan, no que se cumplan."
    practices = data_governance_evidence(metadata, findings, context_analysis)
    counts = {e: sum(1 for p in practices if p["evidence"] == e) for e in ("presente", "parcial", "sin evidencia")}
    summary += (f" Prácticas de gobernanza de datos del Reglamento (UE) 2024/1689, art. 10(2): {counts['presente']} con evidencia, {counts['parcial']} parcial y {counts['sin evidencia']} sin evidencia "
                "en esta auditoría (evidencia presente, no cumplimiento).")
    limits = list(_LIMITS) + [
        "Las prácticas del art. 10(2) se muestran como evidencia PRESENTE en esta auditoría (algo declarado o un verificador que corrió), no como cumplimiento: no se juzga si la práctica es adecuada. "
        "El artículo se exige a proveedores de sistemas de IA de alto riesgo; aquí se usa como criterio. Qué evidencia cuenta para cada letra es criterio del autor.",
    ]
    return Finding(agent=AGENT, dimension=DIM_GOV, status=status, summary=summary,
                   measurements={"criteria": criteria, "risk_register": register, "gaps": gaps, "data_governance": practices}, thresholds=_thresholds(), limits=limits)
