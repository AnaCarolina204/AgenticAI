"""QA: prueba end-to-end de FairnessAgent y PrivacyAgent sobre el dataset sintético.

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

from ethical_audit.agents.fairness_agent import fairness_agent_node
from ethical_audit.agents.privacy_agent import privacy_agent_node
from ethical_audit.ontology.messages import AgentCommunicationMessage
from ethical_audit.ontology.state import AuditState

DATASET_REFERENCE = "datasets/credit_scoring_sample_v1.csv"

# Mismo `dataset_metadata` que usa main.py -- se duplica aquí a propósito:
# este script debe poder ejecutarse de forma aislada, sin importar
# `run_demo_audit()`, para que un cambio futuro en el dataset de demo de
# main.py no rompa silenciosamente esta prueba de QA.
DATASET_METADATA: dict[str, Any] = {
    "sensitive_attribute": "gender",
    "outcome_column": "loan_approved",
    "favorable_outcome": 1,
    "privileged_group": "M",
    "unprivileged_group": "F",
    "proxy_feature_columns": "zip_code,income,credit_history_length",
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
    """
    COMPLIANT/REQUIRES_MITIGATION no es un campo propio del contrato de
    mensajes -- se deriva de si el hallazgo trae receta de mitigación
    adjunta (`remediation_recipe`), que solo lo tienen los criterios de
    prescripción (Reducción de Prejuicios, Privacy Prescription).
    """
    return "REQUIRES_MITIGATION" if message.remediation_recipe else "COMPLIANT"


def _is_prescription_message(message: AgentCommunicationMessage) -> bool:
    return message.metric_name.endswith("_violation_count")


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    widths = [max(len(str(row[i])) for row in ([headers] + rows)) for i in range(len(headers))]

    def format_row(row: list[str]) -> str:
        return " | ".join(str(cell).ljust(widths[i]) for i, cell in enumerate(row))

    print(format_row(headers))
    print("-+-".join("-" * width for width in widths))
    for row in rows:
        print(format_row(row))


def _print_summary(
    fairness_messages: list[AgentCommunicationMessage],
    privacy_messages: list[AgentCommunicationMessage],
) -> None:
    print("\n=== RESUMEN DE MÉTRICAS ===\n")

    headers = ["Pilar", "Criterio", "Valor", "Riesgo", "Estado"]
    rows: list[list[str]] = []
    for pillar_name, messages in (("Fairness", fairness_messages), ("Privacy", privacy_messages)):
        for message in messages:
            is_prescription = _is_prescription_message(message)
            status = _prescription_status(message) if is_prescription else "-"
            rows.append(
                [
                    pillar_name,
                    message.metric_name,
                    f"{message.metric_value:.4f}",
                    message.risk_level.value,
                    status,
                ]
            )

    if rows:
        _print_table(headers, rows)
    else:
        print("(sin mensajes -- ambos agentes fallaron antes de producir hallazgos)")

    print("\n=== RECETAS DE MITIGACIÓN (remediation_recipe) ===\n")
    prescription_messages = [
        message for message in (fairness_messages + privacy_messages) if _is_prescription_message(message)
    ]
    any_recipe_printed = False
    for message in prescription_messages:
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
    print(f"=== QA PIPELINE: Fairness + Privacy sobre '{DATASET_REFERENCE}' ===\n")

    dataset_ok = check_dataset_exists()
    if not dataset_ok:
        return 1

    spacy_ok = check_spacy_model_available()
    print()

    state = _build_state()

    print("--- Ejecutando FairnessAgent ---")
    fairness_messages, fairness_errors = _run_agent("FairnessAgent", fairness_agent_node, state)
    print(f"{len(fairness_messages)} hallazgo(s) generado(s).\n")

    privacy_messages: list[AgentCommunicationMessage] = []
    privacy_errors: list[str] = []
    if spacy_ok:
        print("--- Ejecutando PrivacyAgent ---")
        privacy_messages, privacy_errors = _run_agent("PrivacyAgent", privacy_agent_node, state)
        print(f"{len(privacy_messages)} hallazgo(s) generado(s).\n")
    else:
        print("--- PrivacyAgent OMITIDO (falta el modelo spaCy) ---\n")

    _print_summary(fairness_messages, privacy_messages)

    has_failures = bool(fairness_errors) or bool(privacy_errors) or not spacy_ok
    print("\n=== RESULTADO ===")
    print("FALLÓ" if has_failures else "OK")

    return 1 if has_failures else 0


if __name__ == "__main__":
    sys.exit(main())
