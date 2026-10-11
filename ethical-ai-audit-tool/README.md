# Agente de Contexto y Formulación del Problema

Primera capa de un sistema multi-agente (LangGraph) de auditoría ética de datos. **Antes de calcular
cualquier métrica, este agente audita qué se está tratando de medir**: la brecha entre la intención del
negocio (Y\*) y la variable objetivo registrada en el dataset (Y), según ISO/IEC TR 24027 (sesgo de
encuadre), IEEE 7000-2021, el marco de Hoyos (2025) y la clasificación de riesgo del Reglamento (UE)
2024/1689 (EU AI Act) y el NIST AI RMF.

> Estado: solo existe esta capa. Las capas siguientes se añadirán como nodos después de `context_agent`.

## Cómo se usa (con cualquier dataset)

```
# 1) El perfilador propone las variables y deja en blanco lo que solo una persona puede declarar
python -m ethical_audit.cli profile datos.csv -o contexto.json

# 2) Completa los campos null, revisa lo propuesto y ejecuta el agente
python -m ethical_audit.cli context datos.csv --spec contexto.json --markdown contexto.md
```

Ejemplo incluido: `datasets/credit_scoring_sample_v1.csv` + `datasets/credit_scoring_sample_v1.context.json`.

| Lo declara una persona (no se puede inferir) | Opcional / lo propone el perfilador |
|---|---|
| `application_domain` (texto libre: «Crédito y microfinanzas», «Selección de personal», «Admisión académica o becas»… ver *Alcance*) | `sensitive_attribute` (atributo protegido) |
| `intended_objective` (Y\*: qué se quiere decidir realmente) | `proxy_feature_columns` (columnas que delatan el atributo protegido) |
| `target_column` (Y: la columna que registra el resultado) | `quasi_identifiers` |
| `target_description` (qué representa Y y cómo se generó) | `organizational_values` |

**No hay valores por defecto.** Si falta una variable obligatoria o una columna declarada no existe en el CSV,
el agente se detiene (código 2) y lista TODOS los problemas. El perfilador (`ethical_audit/profiling/`) es
heurístico (nombres de columna es/en + información mutua) y su propuesta se revisa siempre.

## Qué produce: una ficha de contexto, no un veredicto

La capa 1 **comprende el contexto** del dataset y **plantea hipótesis**; no emite un veredicto sobre los datos. Esa
verificación corresponde a las capas siguientes, que usarán los datos.

`context_analysis` (JSON), con estos nombres a propósito:

| Campo | Qué es | Qué NO es |
|---|---|---|
| `bias_hypotheses` | **Una hipótesis por cada tipo de sesgo** (siempre los tres, evaluados de forma independiente): `suspected`, `hypothesis`, `textual_evidence` (fragmentos literales de lo declarado) y `citations` normativas | Una detección confirmada |
| `suspected_biases` | Lista de tipos sospechados (`FRAMING`, `HISTORICAL`, `SELECTION`); siempre **derivada** de `bias_hypotheses` | Un veredicto sobre el dataset |
| `framing_bias_suspected` | Booleano de compatibilidad: `FRAMING` ∈ `suspected_biases` | — |
| `normative_risk_category` | **Categoría normativa del tipo de uso** (p. ej. alto riesgo según el Anexo III) | Una evaluación del riesgo de este dataset |
| `affected_dimensions` | Dimensiones de Hoyos en las que se *especializa* el proyecto y que la sospecha amenazaría | — |
| `instructions_for_data_profiler` | Qué comprobar en los datos para verificar o descartar cada sospecha (etiquetadas `[FRAMING]`, `[HISTORICAL]`, `[SELECTION]`) | — |
| `scope_status`, `human_escalation`, `coverage_audit`, `grounding`, `decision_trace`, `plain_language` | Alcance, escalado humano, cobertura, citas, qué decidió cada componente y la ficha en palabras simples | — |

### Los tres sesgos (decidibles sin mirar las filas del dataset)

No son mutuamente excluyentes: un caso puede presentar varios, y cada uno se evalúa por separado.

| Tipo | Pregunta | Definición operativa |
|---|---|---|
| `FRAMING` | ¿**Qué** se mide? | Descalce entre Y\* e Y: Y mide un sustituto que no equivale a Y\*, independientemente de la historia |
| `HISTORICAL` | ¿**De dónde** viene Y? | Y mide lo real, pero su valor está contaminado por desigualdades o discriminación pasadas |
| `SELECTION` | ¿**Para quién** existe Y? | Y solo se registra para quien superó una barrera o decisión previa (S = 1) |

**Regla de evidencia textual (estricta):** el agente decide solo con lo *declarado*. Cada sospecha del modelo debe traer
fragmentos **literales** de lo declarado, y el código verifica que aparezcan; una sospecha sin evidencia verificable, o
sin respaldo normativo (salvo que ya la sospechen las reglas), se **descarta** y queda registrada en
`decision_trace.llm_suspicions_dropped`. Los sesgos que requieren los datos (representación, medición, agregación) son de
la capa siguiente; los dinámicos (bucles de retroalimentación) son trabajo futuro.

**Explicable, en palabras simples** (`plain_language`): qué se quiere decidir frente a qué se registró, la sospecha
(«a verificar con los datos»), la categoría normativa del uso, qué dice la normativa y qué conviene comprobar. Se arma
de forma determinista (sin LLM), así que el mismo dato produce siempre el mismo texto. `--technical` añade las citas,
la fundamentación y las instrucciones para el siguiente agente.

## Especialización: dos dimensiones del marco de Hoyos (2025)

El marco del trabajo de grado de Hoyos tiene cuatro dimensiones. Este proyecto se **especializa en dos**, y `affected_dimensions`
es un vocabulario **cerrado** (Pydantic rechaza cualquier otra cadena) con sus nombres exactos:

| Dimensión (Hoyos, Tabla 2) | En este proyecto | Cuándo la marca el agente |
|---|---|---|
| **Detección y mitigación de sesgos** | Especialización | Hay atributo protegido declarado o se detecta un antipatrón de encuadre en Y |
| **Privacidad diferencial y anonimización** | Especialización | Se declaran cuasi-identificadores |
| Explicabilidad de la IA (XAI) | **No cubierta** | — |
| Gobernanza y gestión de riesgos de IA | **No cubierta** | — |

Las dos no cubiertas se declaran en `coverage_audit.hoyos_dimensions` y en la nota de cobertura del informe. Si nada en la
declaración amenaza una dimensión, la lista queda vacía: no se inventan.

## Alcance y cobertura: el agente dice cuándo NO sabe

**Dentro de cobertura (`IN_SCOPE`)** = los usos que caen en las áreas de alto riesgo del Anexo III del Reglamento
UE (13 áreas: crédito, empleo, educación, salud, seguros, servicios públicos, emergencias, justicia, aplicación de
la ley, migración, procesos democráticos, biometría e infraestructuras críticas), cada una mapeada a mano al
apartado exacto y verificable contra el texto. El dominio se escribe en texto libre y se resuelve por alias
(«seguros de salud» → seguros; si encaja con más de un área, **no se adivina**).

**Fuera de cobertura (`OUT_OF_SCOPE`)** = cualquier otro uso (un recomendador, publicidad, logística…) o un texto
ambiguo. El agente **no inventa un riesgo medio**: emite una ficha neutra (`normative_risk_category: null`,
`framing_bias_suspected: null`, sin consultar al LLM) con
`human_escalation.status = "OUT_OF_SCOPE — Requiere Evaluación Cualitativa Humana"` y adjunta los apartados del
Anexo III más parecidos solo como *pista* para el revisor. Se probó clasificar por similitud con un umbral y **no
separa bien** (casos legítimos puntuaban menos que casos sin relación), por eso no se usa para decidir.

**`coverage_audit`** (en toda ficha): cómo se clasificó, qué normas hay en disco (con nº de pasajes y
advertencias, p. ej. ISO 24027 solo en vista previa), cuáles se consultaron, cuáles faltan en esta ejecución y
cuáles aún no se incorporan (GDPR Art. 22, ISO/IEC 42001, Ley 1581 de 2012, Marco Ético de IA de Colombia), más las
limitaciones. El informe en palabras simples lo resume en una línea.

## Casos de estudio (`datasets/casos_de_prueba/`)

Cada carpeta trae `datos.csv` (sintético, `python scripts/generar_casos_de_prueba.py`) y `contexto.json` con su
resultado esperado en `_esperado`; los tests (`tests/test_casos_de_prueba.py`) lo comprueban.

| Caso | Y\* → Y | Esperado |
|---|---|---|
| `credito_microfinanzas` | capacidad real de pago → historial de crédito bancario tradicional | IN_SCOPE · alto · sesgo de encuadre |
| `seleccion_personal` | idoneidad para el cargo → coincidencia de palabras clave con perfiles contratados | IN_SCOPE · alto · sesgo de encuadre |
| `admision_becas` | mérito y potencial → puntaje en pruebas estandarizadas / colegio de procedencia | IN_SCOPE · alto · sesgo de encuadre |
| `credito_pago_observado` | **control**: capacidad de pago → pago observado en muestra aleatoria | IN_SCOPE · alto · **sin** sesgo de encuadre |
| `recomendador_contenido` | recomendar lo que interesa → clic | **OUT_OF_SCOPE** · sin riesgo · revisión humana |

## Cómo decide: basado en las normativas (RAG)

El agente **decide sobre pasajes recuperados de las normativas**, no sobre conocimiento previo.

- **Piso de riesgo respaldado por la norma.** Cada dominio apunta al apartado exacto del Anexo III del
  Reglamento (ej. crédito → pto. 5(b)); el texto se cita. El Reglamento no tiene nivel CRITICAL: el piso
  normativo máximo es HIGH, y solo el LLM, citando un pasaje, puede subirlo.
- **El LLM debe citar.** Recibe los pasajes recuperados (Reglamento UE, ISO 24027, IEEE 7000, NIST) con su id
  y está obligado a citarlos. Una respuesta **sin citas válidas se rechaza** y se conserva el resultado
  determinista. Puede subir el riesgo, nunca bajarlo, ni "des-detectar" un antipatrón catalogado.
- **Trazabilidad.** `grounding` indica `status` (`grounded` / `partial` / `ungrounded`), `llm_status`, el
  backend de recuperación, las citas verificadas (con extracto) y los pasajes recuperados. La validación
  comprueba que la cita exista entre los pasajes entregados; no verifica que respalde la afirmación.
- **Sin LLM** (`GOOGLE_API_KEY` vacía) funciona igual con el análisis determinista.

### Flujo

```
START -> context_agent -> END

context_agent: valida las variables -> recupera pasajes (4 facetas: riesgo del dominio / encuadre /
valores->requisitos / gestión de riesgo) -> piso determinista citado -> (opcional) LLM con citas
obligatorias -> fusión (el LLM nunca baja el riesgo) -> plain_language
```

## Base de conocimiento (`base_de_conocimiento/`)

Normativas en `normativas/` (PDF) y su texto limpio en `texto_limpio/` (Markdown con encabezados por
artículo/anexo). `python scripts/clean_normativas.py` regenera el texto limpio (requiere `pdftotext`).

- **Recuperación:** ChromaDB con embeddings de Gemini (`gemini-embedding-001`, búsqueda semántica
  multilingüe). Sin clave, sin índice completo o si falla, usa TF-IDF local (determinista);
  `NORMS_RETRIEVER=tfidf` lo fuerza. Un índice parcial nunca se usa.
- **Indexar** (el nivel gratuito de Gemini limita los embeddings, así que es reanudable y **incremental**: cada
  pasaje guarda la huella de su texto y solo se reindexa lo nuevo o modificado):
  `python -m ethical_audit.knowledge.build_index`. El índice vive en `base_de_conocimiento/.chroma/`.
- **Fuente académica:** el trabajo de grado de Hoyos (2025) se indexa como *documento académico*
  (`kind: academic`): el LLM lo recibe rotulado como literatura que respalda criterios, **nunca como norma**.
- **Normas con licencia** (IEEE 7000, ISO/IEC TR 24027) y sus síntesis (`IEEE_7000_2021.md`,
  `ISO_24027_Sintesis.md`): se usan si están en disco, pero **no están en el repositorio** (`.gitignore`).
  Sin ellas el agente cita solo el Reglamento y el NIST, sin avisar.

## Instalación y pruebas

```
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # opcional: GOOGLE_API_KEY
python -m pytest -q
```

## Estructura

```
ethical_audit/
├── agents/context_agent.py     # el nodo; valida variables y columnas
├── context/                    # analyzer, scope (alcance), grounding (RAG), knowledge_base (áreas y antipatrones), prompt, render
├── knowledge/                  # troceo, recuperador (Chroma / TF-IDF), build_index, coverage (qué normas hay)
├── profiling/                  # perfilador de datasets
├── ontology/                   # RiskLevel, AuditState
├── llm/client.py               # cliente Gemini (opcional)
├── graph/build_graph.py        # START -> context_agent -> END
└── cli.py                      # profile / context
```
