"""Entry point de demostración: chat conversacional sobre un reporte de auditoría ya generado.

Es un script de terminal (no la app Streamlit) pensado para probar
`ReportChatAgent` de forma aislada, sin depender de la UI web -- corre la
auditoría de demo (`run_demo_audit`, el mismo dataset de ejemplo que usa
`app.py`) y abre un loop de preguntas/respuestas sobre el `final_report`
resultante, manteniendo el historial en una única instancia de
`ReportChatAgent` (a diferencia de `ask_about_report`, usado por el backend
HTTP, que es sin estado).
"""
from __future__ import annotations

import sys

from ethical_audit.llm.chat import ReportChatAgent
from ethical_audit.llm.client import is_llm_available
from ethical_audit.main import run_demo_audit

if __name__ == "__main__":
    # ---- Verificación temprana de la API key ----
    # A diferencia de `generate_llm_narrative` (que se degrada en silencio),
    # este script ES el chat: sin GOOGLE_API_KEY no tiene sentido seguir, así
    # que se corta aquí con un mensaje accionable antes de correr la
    # auditoría de demo (evita hacerla dos veces si el usuario configura la
    # clave y reintenta).
    if not is_llm_available():
        print(
            "GOOGLE_API_KEY no está configurada. Copia .env.example a .env "
            "y completa el valor para usar el chat sobre el reporte."
        )
        sys.exit(1)

    # ---- Generación del reporte sobre el que se conversará ----
    # Reutiliza el pipeline determinista completo (`run_demo_audit`, en
    # `ethical_audit/main.py`) para no duplicar lógica de orquestación de
    # agentes aquí -- este script solo añade la capa conversacional encima.
    print("Ejecutando la auditoría de demostración...")
    final_report = run_demo_audit()

    print(
        f"\nAuditoría {final_report['audit_id']} completada. "
        f"Riesgo global: {final_report['overall_risk_level']}. "
        f"Dimensiones evaluadas: {', '.join(final_report['dimensions_evaluated'])}.\n"
    )

    # ---- Sesión de chat interactiva ----
    # Una única instancia de `ReportChatAgent` vive durante todo el loop, así
    # que su `_history` interno acumula turnos y el modelo mantiene contexto
    # de preguntas anteriores dentro de esta misma ejecución del script.
    agent = ReportChatAgent(final_report)

    while True:
        question = input("Pregunta sobre el reporte (o 'salir'): ").strip()
        if question.lower() in {"salir", "exit", "quit"}:
            break
        if not question:
            # Entrada vacía (usuario presionó Enter sin escribir nada): se
            # ignora en vez de mandarla al LLM como pregunta vacía.
            continue
        print(agent.ask(question))
