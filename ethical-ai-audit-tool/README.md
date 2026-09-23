# Ethical AI Audit Tool

Herramienta de auditoría ética de sistemas de IA basada en agentes
(LangGraph), organizada como una **Orquestación Jerárquica
Supervisor-Workers**: un nodo Supervisor distribuye el trabajo a cuatro
agentes especialistas -- Fairness, Privacy, Accountability y Transparency --
que se ejecutan en paralelo sobre un mismo dataset, y un nodo Consolidador
agrega sus hallazgos en un reporte final.

## Filosofía: "Auditor, no Corrector"

Este sistema **diagnostica, no remedia**. Cada agente especialista calcula
métricas deterministas (sin aleatoriedad ni simulación) contra umbrales
normativos/estadísticos reconocidos, y reporta el resultado como un
`AgentCommunicationMessage` inmutable con una cadena de razonamiento
(`reasoning_chain`) explícita y auditable.

Cuando se detecta una violación, el agente adjunta una `remediation_recipe`:
un snippet de código de mitigación (ej. `CorrelationRemover` de Fairlearn,
`ThresholdOptimizer`, enmascarado con Presidio, imputación de nulos). **El
auditor nunca ejecuta esa receta ni modifica el dataset o el modelo por su
cuenta** -- la prescripción es texto para que un humano la revise y la
aplique de forma controlada. Esta separación (diagnóstico automático /
remediación humana) es la decisión de diseño central del proyecto.

## Funciones opcionales con LLM (Claude)

La herramienta es 100% determinista por defecto: ninguna auditoría depende
de un LLM. Opcionalmente (`ethical_audit/llm/`), y solo si se configura una
clave de Anthropic, se pueden activar dos funciones adicionales:

- **Narrativa enriquecida de hallazgos**: una explicación en lenguaje
  natural, para lectores no técnicos, de un hallazgo ya calculado.
- **Chat sobre el reporte**: `python chat_with_report.py` ejecuta la
  auditoría de demo y abre una conversación en la terminal para preguntar
  sobre el `final_report` generado (ej. "¿por qué Fairness quedó en
  riesgo alto?").

Para activarlas: copia `.env.example` a `.env` y completa
`ANTHROPIC_API_KEY`. Si la clave no está configurada, ambas funciones
quedan desactivadas (la narrativa se omite en silencio, el chat falla con
un mensaje explicativo) y el resto del sistema funciona exactamente igual.

En ningún caso el LLM decide ni modifica `risk_level` ni ninguna métrica:
esos valores siempre vienen del motor determinista (`classify_risk_level`).
El LLM solo explica o conversa sobre datos ya calculados -- coherente con
la filosofía "Auditor, no Corrector": tampoco puede modificar el dataset o
el modelo auditado.

## Interfaz de resultados: chat conversacional en lugar de dashboard visual

Esta entrega expone los resultados de la auditoría mediante
`python chat_with_report.py` (`ReportChatAgent`, ver
`ethical_audit/llm/`): una conversación en lenguaje natural sobre el
`final_report` ya calculado, en vez de un dashboard gráfico con
widgets/paneles.

Es una decisión de interfaz deliberada, no una limitación de alcance. La
salida de la auditoría (hallazgos estructurados por dimensión más una
`remediation_recipe` textual por cada violación) es, por naturaleza,
explicativa y textual -- coherente con la filosofía "Auditor, no
Corrector": el sistema diagnostica y explica, no ejecuta acciones. Un chat
le permite a un interesado no técnico preguntar directamente sobre el
reporte (ej. "¿por qué el riesgo de fairness quedó en HIGH?") y recibir una
respuesta en lenguaje natural anclada en las métricas ya calculadas, en vez
de tener que leer el JSON crudo o navegar controles de un dashboard para
llegar al mismo dato.

`final_report` es JSON bien estructurado (`audit_id`, `dimensions_evaluated`,
`risk_by_dimension`, `findings`, `errors`, ...), así que un dashboard
gráfico futuro (ej. Streamlit o Gradio) podría construirse encima de él sin
tocar el motor de auditoría -- pero eso queda fuera del alcance de esta
entrega.

## Los 4 pilares y su mapeo a estándares internacionales

| Pilar | Qué evalúa | Estándares de referencia |
|---|---|---|
| **Fairness** (Equidad) | Disparate Impact (regla del 80%), proxies del atributo sensible (VIF), Equalized Odds | **EEOC** four-fifths rule (regla del 80%); **NIST AI RMF** (función *Measure*, sesgo y equidad); **ISO/IEC 42001** (gestión de riesgos de IA) |
| **Privacy** (Privacidad) | Detección de PII (Presidio + spaCy), k-anonimidad (Sweeney, 2002) | **GDPR** (minimización de datos, Art. 5 y 25 "privacy by design"); **NIST AI RMF** (función *Manage*, riesgos de privacidad) |
| **Accountability** (Responsabilidad) | Completitud, integridad y contrato de esquema (Great Expectations) | **NIST AI RMF** (función *Govern*, gobierno de datos); **ISO/IEC 42001** (control de calidad de datos del sistema de gestión de IA) |
| **Transparency** (Transparencia) | Linaje/documentación del dataset, colinealidad global (VIF), explicabilidad (SHAP) | **NIST AI RMF** (función *Map*, documentación y trazabilidad); **GDPR** (Art. 22, derecho a explicación); **ISO/IEC 42001** (transparencia y documentación) |

## Arquitectura

```
START -> Supervisor --(fan-out paralelo)--> {Fairness, Privacy,
                                              Accountability, Transparency}
      cada agente --> Consolidador (fan-in, sincronización automática)
Consolidador -> END
```

- **Ontología de comunicación** (`ethical_audit/ontology/`): `AuditState`
  (estado global del grafo, Pydantic v2) y `AgentCommunicationMessage`
  (contrato inmutable e inmutable de cada hallazgo, con `reasoning_chain`
  obligatorio).
- **Agentes** (`ethical_audit/agents/`): un nodo por pilar, más el
  Supervisor y el Consolidador. Un fallo aislado en un agente (ej. modelo de
  spaCy faltante) se captura y registra en `error_log` sin tumbar el resto
  del grafo (`audit_node_guard`).
- **Herramientas deterministas** (`ethical_audit/tools/`): funciones
  `@tool` (LangChain) que calculan cada métrica con librerías estándar
  (pandas, scipy, statsmodels, Fairlearn, Presidio, SHAP, Great Expectations).
- **Configuración centralizada** (`config/audit_config.py`): un único
  `AuditConfig` (Pydantic v2) con las rutas por defecto, las variables del
  dataset de demo (atributo sensible, columnas, grupos privilegiados,
  metadatos de linaje) y los umbrales normativos de los 4 pilares. Es la
  fuente de verdad que usa `run_demo_audit()` -- para auditar un dataset
  distinto o ajustar un umbral, este es el archivo a modificar.

## Instalación

```bash
git clone <url-del-repositorio>
cd ethical-ai-audit-tool

python -m venv venv
source venv/bin/activate        # En Windows: venv\Scripts\activate

pip install -r requirements.txt

# Modelo de spaCy en español requerido por PrivacyAgent (detección de PII
# con Presidio). No es un paquete pip -- se descarga aparte:
python -m spacy download es_core_news_lg
```

## Configuración de entorno

Copia `.env.example` a `.env` y completa los valores según necesites:

```bash
cp .env.example .env
```

El pipeline actual es 100% determinista (no invoca ningún LLM), así que
ninguna de esas variables es leída todavía por el código -- quedan
documentadas para integraciones futuras (ej. enriquecer la narrativa de
`reasoning_chain` con un LLM sin romper el determinismo de `risk_level`).

## Ejecución

**Auditoría de demostración** (Supervisor -> 4 agentes -> Consolidador sobre
`datasets/credit_scoring_sample_v1.csv`):

```bash
python main.py
```

Imprime el `final_report` consolidado en JSON: riesgo global, riesgo por
dimensión, la lista completa de hallazgos (`findings`, cada uno con su
`reasoning_chain` y, si aplica, su `remediation_recipe`) y el registro de
errores aislados por agente (`errors`).

**Suite de pruebas** (pytest):

```bash
python -m pytest
```

Algunos tests se saltan automáticamente si falta una dependencia pesada u
opcional en el entorno (`great-expectations`, `shap`, o el modelo de spaCy
`es_core_news_lg`) -- esto es esperado en sandboxes sin acceso a descargar
esos modelos.

**Cambiar el dataset auditado, sus columnas o los umbrales de riesgo**: edita
`config/audit_config.py` (clase `AuditConfig`) -- es la única fuente de
verdad que consume `ethical_audit/main.py` vía el singleton `DEFAULT_CONFIG`.

## Estructura del proyecto

```
ethical-ai-audit-tool/
├── main.py                        # Punto de entrada raíz
├── config/
│   └── audit_config.py            # Configuración centralizada (rutas, dataset, umbrales)
├── ethical_audit/
│   ├── main.py                    # run_demo_audit()
│   ├── ontology/                  # AuditState, AgentCommunicationMessage, enums
│   ├── agents/                    # Supervisor, 4 agentes especialistas, Consolidador
│   ├── tools/                     # Herramientas deterministas (@tool) por pilar
│   ├── common/                    # Carga de datos y clasificación de riesgo compartidas
│   └── graph/                     # Construcción del StateGraph (LangGraph)
├── tests/                         # Suite pytest (unitarios por pilar + integración end-to-end)
├── test_pipeline.py                # Script QA standalone (no es parte de la suite pytest)
└── datasets/                      # Dataset de demostración
```

## Notas de diseño relevantes

- **Aislamiento de fallos por agente**: un error en un pilar (ej. Presidio
  sin modelo de spaCy) no aborta la auditoría completa; queda registrado en
  `error_log` y los demás pilares terminan de evaluarse.
- **Determinismo del `risk_level`**: la clasificación de riesgo
  (`classify_risk_level`) es siempre una función pura de `metric_value` vs.
  `reference_threshold`, nunca delegada a un LLM, para que el resultado sea
  reproducible y auditable.
- **Trazabilidad completa**: cada hallazgo lleva `reasoning_chain` (los
  pasos que documentan cómo se llegó a la conclusión) y un `correlation_id`
  compartido por todos los mensajes de una misma ejecución de auditoría.
