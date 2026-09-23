"""Entry point de demostración: chat conversacional sobre un reporte de auditoría ya generado."""
from __future__ import annotations

import sys

from ethical_audit.llm.chat import ReportChatAgent
from ethical_audit.llm.client import is_llm_available
from ethical_audit.main import run_demo_audit

if __name__ == "__main__":
    if not is_llm_available():
        print(
            "ANTHROPIC_API_KEY no está configurada. Copia .env.example a .env "
            "y completa el valor para usar el chat sobre el reporte."
        )
        sys.exit(1)

    print("Ejecutando la auditoría de demostración...")
    final_report = run_demo_audit()

    print(
        f"\nAuditoría {final_report['audit_id']} completada. "
        f"Riesgo global: {final_report['overall_risk_level']}. "
        f"Dimensiones evaluadas: {', '.join(final_report['dimensions_evaluated'])}.\n"
    )

    agent = ReportChatAgent(final_report)

    while True:
        question = input("Pregunta sobre el reporte (o 'salir'): ").strip()
        if question.lower() in {"salir", "exit", "quit"}:
            break
        if not question:
            continue
        print(agent.ask(question))
