# AgenticAI

Trabajo de grado: *Implementación de una herramienta de software utilizando Agentic AI para la evaluación ética de datos en proyectos de IA*.

La herramienta recibe un dataset, sospecha sesgos con un agente de contexto (modelo de lenguaje + normas), los verifica con los datos y entrega un informe con dictamen. Cubre dos dimensiones del marco de Hoyos (2025): **detección y mitigación de sesgos** y **privacidad diferencial y anonimización**.

## Dónde está cada cosa

| Carpeta | Qué contiene |
|---|---|
| [`ethical-ai-audit-tool/`](ethical-ai-audit-tool/) | **Todo el proyecto.** Su [README](ethical-ai-audit-tool/README.md) explica cómo se usa y cómo está organizado. |
| `apuntes_tesis` | Enlace a tus apuntes personales (no se versiona). |

Dentro de `ethical-ai-audit-tool/`:

| Carpeta | Qué es |
|---|---|
| `backend/` | **La aplicación en Python:** `auditoria_etica/` (el código por capas), `pruebas/` y `herramientas/` (guiones). |
| `frontend/` | **La interfaz web** (React). |
| `datos/` | **Lo que la aplicación lee y escribe:** `conjuntos/` (datasets), `base_de_conocimiento/` (normas), `indice_vectorial/` y `auditorias_guardadas/` (se generan solos). |
| `evaluacion/` | **Resultados y evidencia:** casos, corridas e informes de validación. |
| `iniciar.sh` | Arranca la aplicación en http://127.0.0.1:8000. |
