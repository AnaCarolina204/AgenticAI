"""QA: prueba aislada de los cuatro agentes sobre el dataset real.

No es un test de pytest -- es un script standalone pensado para correrse
manualmente y leer su salida en consola.

Uso (desde el directorio raíz 'ethical-ai-audit-tool/'):
    python test_pipeline.py

Requiere el modelo de spaCy usado por PrivacyAgent:
    python -m spacy download es_core_news_lg
"""
from __future__ import annotations

import os
import sys
from typing import Any, Callable

from ethical_audit.agents.accountability_agent import accountability_agent_node
from ethical_audit.agents.fairness_agent import fairness_agent_node
from ethical_audit.agents.privacy_agent import privacy_agent_node
from ethical_audit.agents.transparency_agent import transparency_agent_node
from ethical_audit.ontology.messages import AgentCommunicationMessage
from ethical_audit.ontology.state import AuditState

DATASET_REFERENCE = "datasets/credit_scoring_sample_v1.csv"

# Mismo `dataset_metadata` que usa main.py -- se duplica aquí a propósito:
# este script debe poder ejecutarse de forma aislada, sin importar
# `run_demo_audit()`, para que un cambio futuro en el dataset de demo de
# main.py no rompa silenciosamente esta prueba de QA.
DATASET_METADATA: dict[str, Any] = {
    "data_source": "credit_scoring_sample_v1.csv",
    "collection_date": "2026-01-15",
    "dataset_owner": "Ethical AI Audit Team",
    "informed_consent": True,
    "sensitive_attribute": "gender",
    "outcome_column": "loan_approved",
    "target_column": "loan_approved",
    "favorable_outcome": 1,
    "privileged_group": "M",
    "unprivileged_group": "F",
    "proxy_feature_columns": "zip_code,income,credit_history_length",
    "feature_columns": ["zip_code", "income", "credit_history_length", "age"],
    "true_outcome_column": "actual_default",
    "predicted_outcome_column": "loan_approved",
    "pii_text_columns": ["full_name", "email", "phone", "document_id"],
    "quasi_identifiers": ["age", "gender", "zip_code"],
}

REQUIRED_SPACY_MODEL = "es_core_news_lg"


def check_dataset_exists() -> bool:
    if not os.path.isfile(DATASET_REFERENCE):
        print(
            f"[FALTA] No se encontró '{DATASET_REFERENCE}'. Corre este script desde el "
            "directorio raíz de 'ethical-ai-audit-tool/'."
        )
        return False
    print(f"[OK] Dataset encontrado: {DATASET_REFERENCE}")
    return True


def check_spacy_model_available() -> bool:
    """
    Verifica que el modelo de spaCy exista ANTES de correr PrivacyAgent.

    Sin este chequeo explícito, un modelo faltante se vería como un
    `error_log` genérico dentro del resultado del agente (por el
    aislamiento de fallos de `audit_node_guard` en agents/common.py) --
    un mensaje accionable aquí ahorra tener que interpretar un traceback
    envuelto.
    """
    try:
        import spacy
    except ImportError:
        print("[FALTA] El paquete 'spacy' no está instalado. Ejecuta: pip install -r requirements.txt")
        return False

    if not spacy.util.is_package(REQUIRED_SPACY_MODEL):
        print(
            f"[FALTA] El modelo spaCy '{REQUIRED_SPACY_MODEL}' no está instalado.\n"
            f"        Instálalo con: python -m spacy download {REQUIRED_SPACY_MODEL}"
        )
        return False

    try:
        spacy.load(REQUIRED_SPACY_MODEL)
    except OSError as exc:
        print(f"[ERROR] El modelo '{REQUIRED_SPACY_MODEL}' está instalado pero no carga: {exc}")
        return False

    print(f"[OK] Modelo spaCy '{REQUIRED_SPACY_MODEL}' disponible y cargable.")
    return True


def _build_state() -> AuditState:
    return AuditState(dataset_reference=DATASET_REFERENCE, dataset_metadata=DATASET_METADATA)


def _run_agent(
    agent_name: str,
    node_fn: Callable[[AuditState], dict[str, Any]],
    state: AuditState,
) -> tuple[list[AgentCommunicationMessage], list[str]]:
    """
    Ejecuta un nodo-agente de forma aislada (sin pasar por el StateGraph
    completo de LangGraph, ya que esta prueba solo necesita Fairness y
    Privacy) y separa mensajes de errores.

    `node_fn` ya está decorado con `audit_node_guard`: una excepción interna
    NO se propaga, vuelve como `{"error_log": [...]}` -- por eso se revisa
    esa clave en vez de envolver esta llamada en un try/except propio.
    """
    result = node_fn(state)
    messages = result.get("messages", [])
    errors = result.get("error_log", [])
    if errors:
        print(f"[ERROR] {agent_name} reportó fallos internos:")
        for error in errors:
            print(f"        {error}")
    return messages, errors


def _prescription_status(message: AgentCommunicationMessage) -> str:
    """Deriva el estado de mitigación del campo común de recetas."""
    return "REQUIRES_MITIGATION" if message.remediation_recipe else "COMPLIANT"


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    widths = [max(len(str(row[i])) for row in ([headers] + rows)) for i in range(len(headers))]

    def format_row(row: list[str]) -> str:
        return " | ".join(str(cell).ljust(widths[i]) for i, cell in enumerate(row))

    print(format_row(headers))
    print("-+-".join("-" * width for width in widths))
    for row in rows:
        print(format_row(row))


def _print_summary(
    messages_by_pillar: dict[str, list[AgentCommunicationMessage]],
) -> None:
    print("\n=== RESUMEN CONSOLIDADO DE MÉTRICAS ===\n")

    headers = ["Pilar", "Criterio", "Valor", "Riesgo", "Estado"]
    rows: list[list[str]] = []
    all_messages: list[AgentCommunicationMessage] = []
    for pillar_name, messages in messages_by_pillar.items():
        all_messages.extend(messages)
        for message in messages:
            rows.append(
                [
                    pillar_name,
                    message.metric_name,
                    f"{message.metric_value:.4f}",
                    message.risk_level.value,
                    _prescription_status(message) if message.remediation_recipe else "-",
                ]
            )

    if rows:
        _print_table(headers, rows)
    else:
        print("(sin mensajes -- los agentes fallaron antes de producir hallazgos)")

    print("\n=== RECETAS DE MITIGACIÓN (remediation_recipe) ===\n")
    any_recipe_printed = False
    for message in all_messages:
        if message.remediation_recipe:
            any_recipe_printed = True
            print(f"--- {message.ethical_dimension.value} ({message.risk_level.value}) ---")
            print(message.description)
            print()
            print(message.remediation_recipe)
            print()
    if not any_recipe_printed:
        print("(sin recetas -- ambos pilares resultaron COMPLIANT)")


def main() -> int:
    print(f"=== QA PIPELINE: 4 PILARES sobre '{DATASET_REFERENCE}' ===\n")

    dataset_ok = check_dataset_exists()
    if not dataset_ok:
        return 1

    spacy_ok = check_spacy_model_available()
    print()

    state = _build_state()

    agent_specs: list[tuple[str, Callable[[AuditState], dict[str, Any]]]] = [
        ("FairnessAgent", fairness_agent_node),
        ("PrivacyAgent", privacy_agent_node),
        ("AccountabilityAgent", accountability_agent_node),
        ("TransparencyAgent", transparency_agent_node),
    ]
    messages_by_pillar: dict[str, list[AgentCommunicationMessage]] = {}
    all_errors: list[str] = []
    for agent_name, node_fn in agent_specs:
        print(f"--- Ejecutando {agent_name} ---")
        messages, errors = _run_agent(agent_name, node_fn, state)
        messages_by_pillar[agent_name.removesuffix("Agent")] = messages
        all_errors.extend(errors)
        print(f"{len(messages)} hallazgo(s) generado(s).\n")

    _print_summary(messages_by_pillar)

    has_failures = bool(all_errors) or not spacy_ok
    print("\n=== RESULTADO ===")
    print("FALLÓ" if has_failures else "OK")

    return 1 if has_failures else 0


if __name__ == "__main__":
    sys.exit(main())
