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

## Funciones opcionales con LLM (Google Gemini)

La herramienta es 100% determinista por defecto: ninguna auditoría depende
de un LLM. Opcionalmente (`ethical_audit/llm/`), y solo si se configura una
clave de Google Gemini (gratuita, sin tarjeta de crédito, en
https://aistudio.google.com/apikey), se pueden activar dos funciones
adicionales:

- **Narrativa enriquecida de hallazgos**: una explicación en lenguaje
  natural, para lectores no técnicos, de un hallazgo ya calculado.
- **Chat sobre el reporte**: `python chat_with_report.py` ejecuta la
  auditoría de demo y abre una conversación en la terminal para preguntar
  sobre el `final_report` generado (ej. "¿por qué Fairness quedó en
  riesgo alto?").

Para activarlas: copia `.env.example` a `.env` y completa
`GOOGLE_API_KEY`. Si la clave no está configurada, ambas funciones
quedan desactivadas (la narrativa se omite en silencio, el chat falla con
un mensaje explicativo) y el resto del sistema funciona exactamente igual.

En ningún caso el LLM decide ni modifica `risk_level` ni ninguna métrica:
esos valores siempre vienen del motor determinista (`classify_risk_level`).
El LLM solo explica o conversa sobre datos ya calculados -- coherente con
la filosofía "Auditor, no Corrector": tampoco puede modificar el dataset o
el modelo auditado.

## Interfaz de resultados: dashboard Streamlit + chat conversacional

`final_report` es JSON bien estructurado (`audit_id`, `dimensions_evaluated`,
`risk_by_dimension`, `findings`, `errors`, ...), por lo que esta entrega lo
expone de dos formas complementarias, ambas construidas ENCIMA del mismo
motor determinista sin modificarlo -- coherente con la filosofía "Auditor,
no Corrector": el sistema diagnostica y explica, nunca ejecuta acciones
sobre el dataset o el modelo auditado.

### `app.py` (dashboard visual)

```
streamlit run app.py
```

Un dashboard Streamlit de una sola página con 4 pestañas:

- **📁 Cargar y Configurar**: sube un CSV (o carga el dataset de ejemplo
  `datasets/credit_scoring_sample_v1.csv` con un clic), mapea sus columnas
  a los metadatos que necesita la auditoría (atributo sensible, outcome,
  grupos privilegiado/no privilegiado, proxies, PII, cuasi-identificadores,
  ...) y ejecuta el grafo completo (`build_audit_graph().invoke(...)`).
- **🔍 Diagnóstico de Calidad (Nivel 1)**: corre `DataCleaningAdvisor` sobre
  el CSV crudo apenas se sube, independiente de si ya se ejecutó la
  auditoría ética -- Nivel 1 precede conceptualmente a Nivel 2 (ver más
  arriba).
- **⚖️ Auditoría Ética (Nivel 2)**: badge de riesgo global, gráfica de
  riesgo por pilar (Plotly, coloreada por nivel de severidad) y una tabla
  de hallazgos con expandibles por hallazgo que muestran la
  `reasoning_chain` y la `remediation_recipe` -- aquí es donde se hacen
  visibles las citas a estándares (EEOC, GDPR, EU AI Act, NIST AI RMF, IEEE
  7000-2021, ISO 42001) de cada hallazgo.
- **💬 Chat sobre el Reporte**: el mismo `ReportChatAgent` de abajo,
  integrado como chat nativo de Streamlit sobre el reporte ya calculado.

Los colores de riesgo (LOW/MEDIUM/HIGH/CRITICAL) son consistentes en toda
la interfaz y siempre van acompañados de la etiqueta de texto -- nunca solo
color. El código vive en `dashboard/` (`audit_runner.py` puentea con el
grafo, `charts.py` define las gráficas Plotly y la paleta).

### `chat_with_report.py` (alternativa por terminal)

Para quien prefiere no levantar un servidor Streamlit,
`python chat_with_report.py` (`ReportChatAgent`, ver `ethical_audit/llm/`)
sigue disponible: una conversación en lenguaje natural sobre el
`final_report` ya calculado, directamente en la terminal. Le permite a un
interesado no técnico preguntar directamente sobre el reporte (ej. "¿por
qué el riesgo de fairness quedó en HIGH?") sin tener que leer el JSON
crudo. Ambas interfaces requieren `GOOGLE_API_KEY` en `.env` (copiar de
`.env.example`) para el chat -- el dashboard degrada mostrando un aviso
claro en vez de un chat roto si la clave no está configurada.

## Auditar cualquier dataset (flujo de trabajo)

La herramienta **no asume ningún caso concreto**: lo que depende del dataset se declara en una
*especificación de auditoría* (`AuditSpec`), y lo que no, se deriva de los propios datos. No hay
valores por defecto de otro dataset (antes, lo que faltaba se rellenaba en silencio con `gender`,
`loan_approved`, `M`/`F`...).

```
# 1) El perfilador propone el mapeo de columnas y deja en blanco lo que solo una persona puede declarar
python -m ethical_audit.cli profile datos.csv -o spec.json

# 2) Completa en spec.json los campos null, revisa lo propuesto y audita
python -m ethical_audit.cli run datos.csv --spec spec.json -o reporte.json
```

| Lo declara una persona (`_needs_human`) | Lo propone el perfilador a partir del CSV | Se deriva solo / es opcional |
|---|---|---|
| `application_domain` | `target_column` (Y) y `favorable_outcome` | Grupos comparados (referencia = mayor tasa, desprotegido = menor) |
| `intended_objective` (Y\*) | `sensitive_attribute` | `feature_columns` (todas salvo Y, verdad/predicción y PII) |
| `target_description` (qué es Y) | `true_outcome_column`, `predicted_outcome_column` | `proxy_feature_columns` |
| (opcional) `organizational_values` | `pii_text_columns`, `quasi_identifiers`, proxies (información mutua) | Metadatos de linaje, `expected_columns`, `model_path` |

- **Validación estricta** (`ethical_audit/audit_spec/`): `run` comprueba la especificación contra el CSV y,
  si algo no cuadra (columna inexistente, `favorable_outcome` que no es un valor de Y, un solo grupo, ...),
  se detiene listando TODOS los problemas antes de auditar.
- **Lo que no se puede evaluar se dice**, no se inventa: sin `true_outcome_column` y
  `predicted_outcome_column` no hay Equalized Odds; sin `pii_text_columns` o `quasi_identifiers` no hay
  PII / k-anonimidad. Aparece como `NO_EVALUADO` en `errors` y la dimensión no se marca como evaluada si
  no quedó ningún criterio.
- **El perfilador es heurístico y se revisa siempre**: nombres de columna (es/en) + estadística. Un
  atributo protegido numérico continuo (ej. `edad`) se advierte para que lo discretices.

## Explicable: el informe en palabras simples

Un resultado que solo entiende un especialista no se puede explicar a quien decide. Por eso cada
auditoría produce, además de las métricas, un informe **en lenguaje llano** (`final_report["plain_language"]`):

- **Veredicto** en una frase, con semáforo (🟢 sin señales · 🟡 vigilar · 🟠 corregir · 🔴 grave).
- **Lo más importante** y **resumen por área** (equidad, privacidad, calidad de datos, transparencia).
- **Cada revisión explicada** con cinco respuestas: qué se revisó, qué se encontró (con las cifras reales,
  p. ej. "74 de cada 100 personas del grupo M recibió el resultado favorable; en el grupo X, 51"),
  por qué importa, cómo se calculó y qué hacer. El nombre técnico y su valor van aparte, para verificar.
- **El contexto**: qué se quiere decidir frente a lo que realmente se registró, el nivel de riesgo y
  qué dice la normativa, sin jerga.
- **Lo que no se pudo evaluar** y por qué, y los **límites** de la herramienta.

Es **determinista**: las frases se arman con plantillas a partir de los números del hallazgo
(`ethical_audit/explain/`), sin un LLM, de modo que el mismo dato produce siempre el mismo texto y se
puede comprobar. Un test impide que aparezca jerga (VIF, SHAP, k-anonimidad, proxy, ...) en los textos
dirigidos al lector.

```
python -m ethical_audit.cli run datos.csv --spec spec.json --markdown informe.md   # informe para compartir
python -m ethical_audit.cli run datos.csv --spec spec.json --technical             # además, las métricas
```

## Agente de Contexto y Formulación del Problema

Antes de calcular cualquier métrica, `context_agent` audita **qué se está
tratando de medir**: la brecha entre la intención del negocio (Y\*) y la
variable objetivo registrada en el dataset (Y), según ISO/IEC TR 24027
(sesgo de encuadre), IEEE 7000-2021, el marco de Hoyos (2025) y la
clasificación de riesgo del Reglamento (UE) 2024/1689 (EU AI Act) / NIST AI RMF.

```
START -> supervisor -> context_agent -> {4 especialistas en paralelo} -> consolidator -> END
```

- **Entrada** (en `dataset_metadata`, ver `AuditConfig`): `application_domain`,
  `intended_objective` (Y\*), `target_column` (Y), `target_description`,
  `organizational_values`. Si falta `application_domain` el nodo se omite y
  la auditoría se comporta como antes.
- **Salida**: `final_report["context"]` con `framing_bias_detected`,
  `risk_level`, `affected_dimensions`, `domain_compliance_notes`,
  `instructions_for_data_profiler` y `grounding`. El riesgo de contexto entra
  en `overall_risk_level`, pero no es una quinta dimensión: no altera
  `risk_by_dimension`.

### Decisiones basadas en las normativas (RAG)

El agente **decide sobre pasajes recuperados de las normativas**, no sobre su
conocimiento previo. `base_de_conocimiento/` contiene las normativas
(`normativas/`, con su texto limpio en `texto_limpio/`) y dos síntesis
(`ISO_24027_Sintesis.md`, `IEEE_7000_2021.md`) con etiquetas de procedencia
(`[ISO-V]`/`[IEEE §x]` = norma; `[LIT]`/`[MAPEO]` = interpretación, no norma).

- **Piso de riesgo respaldado por la norma**: cada dominio apunta al apartado
  exacto del Anexo III del Reglamento (ej. crédito -> pto. 5(b)); el texto se
  cita en `domain_compliance_notes`. El Reglamento no tiene nivel CRITICAL:
  el piso normativo máximo es HIGH.
- **El LLM debe citar**: recibe los pasajes recuperados (ISO 24027, IEEE 7000,
  NIST, Reglamento) con su id y está obligado a citarlos en `citations`. Una
  respuesta **sin citas válidas** (ids que no estaban entre los pasajes
  entregados) **se rechaza** y se conserva el resultado determinista. Puede
  subir el riesgo, nunca bajarlo, ni "des-detectar" un antipatrón catalogado.
- **Trazabilidad**: `final_report["context"]["grounding"]` indica `status`
  (`grounded` / `partial` / `ungrounded`), `llm_status`, el backend de
  recuperación, las citas verificadas (con extracto) y los pasajes recuperados.
- **Recuperación**: ChromaDB con embeddings de Gemini (`gemini-embedding-001`,
  búsqueda semántica multilingüe). Sin clave, sin índice o si falla, usa un
  respaldo léxico local (TF-IDF, determinista); el agente nunca rompe la
  auditoría por esto.

Indexar las normativas (una vez; el nivel gratuito de Gemini limita a 100
textos/minuto, así que tarda unos 10 minutos; es reanudable):

```
python -m ethical_audit.knowledge.build_index
```

El índice se guarda en `base_de_conocimiento/.chroma/` (ignorado por git) y se
reconstruye solo lo que falte si cambian las fuentes. Para regenerar el texto
limpio a partir de los PDFs: `python scripts/clean_normativas.py`.

> Las normas de IEEE e ISO son documentos con licencia: no subir
> `base_de_conocimiento/` a un repositorio público.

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
