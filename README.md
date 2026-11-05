# AgenticAI

Trabajo de grado: *Implementación de una herramienta de software utilizando Agentic AI para la evaluación ética de datos en proyectos de IA*.

La herramienta recibe un dataset, sospecha sesgos con un agente de contexto (modelo de lenguaje + normas), los verifica con los datos y entrega un informe con dictamen. Cubre dos dimensiones del marco de Hoyos (2025): **detección y mitigación de sesgos** y **privacidad diferencial y anonimización**.

## Dónde está cada cosa

| Carpeta | Qué contiene |
|---|---|
| [`ethical-ai-audit-tool/`](ethical-ai-audit-tool/) | **Todo el proyecto.** Su [README](ethical-ai-audit-tool/README.md) explica cómo se usa y cómo está organizado. |
| `apuntes_tesis` | Enlace local a los apuntes personales de la autora (no se versiona). |

Dentro de `ethical-ai-audit-tool/`:

| Carpeta | Qué es |
|---|---|
| `backend/` | **La aplicación en Python**, organizada por capas (`capa1_contexto`, `capa2_verificadores`, `capa3_dictamen`), con el grafo que las une (`grafo/`), los contratos de datos (`esquemas/`) y el servidor (`main.py`). |
| `frontend/` | **La interfaz web** (React): `componentes/`, `paginas/` y `servicios/`. |
| `datos/` | **Lo que la aplicación lee y escribe:** `conjuntos/` (datasets y fichas), `normas/` (base de conocimiento), `pruebas_manuales/`, e `indice_vectorial/`, `cache_llm/` y `auditorias_guardadas/` (se generan solos). |
| `evaluacion/` | **La evidencia:** validación con auditorías publicadas, sensibilidad de umbrales, ablación de la Capa 1, evaluación del agente conversacional y resultados de las corridas. |
| `documentacion/` | **El documento de arquitectura y diseño técnico** (HTML y PDF). |
| `pruebas/` | 766 pruebas automáticas, en carpetas que reflejan el código. |
| `utilidades/` | Guiones auxiliares: preparar y descargar datos, validar con auditorías publicadas. |
| `iniciar.sh` | Arranca la aplicación en http://127.0.0.1:8000. |
