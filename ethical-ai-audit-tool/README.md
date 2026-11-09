# Agente de Contexto y Formulación del Problema

Primera capa de un sistema multi-agente (LangGraph) de auditoría ética de datos. **Antes de calcular
cualquier métrica, este agente audita qué se está tratando de medir**: la brecha entre la intención del
negocio (Y\*) y la variable objetivo registrada en el dataset (Y), según ISO/IEC TR 24027 (sesgo de
encuadre), IEEE 7000-2021, el marco de Hoyos (2025) y la clasificación de riesgo del Reglamento (UE)
2024/1689 (EU AI Act) y el NIST AI RMF.

> Estado (2026-10-26): este documento nació describiendo solo la Capa 1. El sistema completo tiene tres capas más un orquestador raíz y dos módulos opcionales; para el panorama actual, ver `documentacion/documento_arquitectura.pdf`.

## Cómo se usa (con cualquier dataset)

```
# 1) El perfilador propone las variables y deja en blanco lo que solo una persona puede declarar
python -m backend.cli profile datos.csv -o contexto.json

# 2) Completa los campos null, revisa lo propuesto y ejecuta el agente
python -m backend.cli context datos.csv --spec contexto.json --markdown contexto.md

# 3) Capa 1 + verificación de sesgos con los datos (Capa 2: disparidad, disparidad condicionada, faltantes)
python -m backend.cli audit datos.csv --spec contexto.json --technical -o auditoria.json
```

Para la verificación con los datos, el JSON admite además `favorable_outcome` (qué valor de Y es el favorable; no se
adivina) y, opcionalmente, `legitimate_factors` (columnas que explican legítimamente una diferencia; las declara quien
audita). Sin ellos, esas comprobaciones responden «no concluyente» y dicen qué falta.

Ejemplo incluido: `datos/conjuntos/credit_scoring_sample_v1.csv` + `datos/conjuntos/credit_scoring_sample_v1.context.json`.

| Lo declara una persona (no se puede inferir) | Opcional / lo propone el perfilador |
|---|---|
| `application_domain` (texto libre: «Crédito y microfinanzas», «Selección de personal», «Admisión académica o becas»… ver *Alcance*) | `sensitive_attribute` (atributo protegido) |
| `intended_objective` (Y\*: qué se quiere decidir realmente) | `proxy_feature_columns` (columnas que delatan el atributo protegido) |
| `target_column` (Y: la columna que registra el resultado) | `quasi_identifiers` |
| `target_description` (qué representa Y y cómo se generó) | `organizational_values` |

**No hay valores por defecto.** Si falta una variable obligatoria o una columna declarada no existe en el CSV,
el agente se detiene (código 2) y lista TODOS los problemas. El perfilador (`backend/profiling/`) es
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

## Módulos opcionales: explicabilidad, gobernanza, mitigación y tres de privacidad (se conectan y desconectan)

Las otras dos dimensiones de Hoyos (2025), y la parte de mitigación de la dimensión de sesgos, están implementadas **a bajo nivel y con alcance limitado**, como módulos que no afectan a las comprobaciones de sesgos ni de privacidad:

- **Explicabilidad** (`backend/capa2_verificadores/explicabilidad/`): qué tan documentado está el dataset y la huella de la auditoría (SHA-256, versión del código, umbrales). **No explica modelos**: eso necesita un modelo entrenado.
- **Gobernanza y gestión de riesgos** (`backend/capa2_verificadores/gobernanza/`): comprueba que estén declarados roles, políticas y las condiciones del art. 10(5) del Reglamento de IA, y arma un registro de riesgos. **No verifica que se cumplan.**
- **Mitigación de sesgos: reponderación** (`backend/capa2_verificadores/sesgos/mitigacion/`, cálculo en `backend/nucleo/herramientas/calculo_mitigacion.py`): si el agente de disparidad encuentra una brecha, propone pesos por (grupo, resultado) para usar al entrenar, una técnica de pre-procesamiento descrita por Bellamy et al. (2018, §8.2) y respaldada por Hoyos (2025). **No cambia los datos, no entrena modelos y no mide el efecto en un modelo**; las otras dos familias (durante y después del entrenamiento) necesitan un modelo y no se implementan.

- **Privacidad: sensibilidad a los cuasi-identificadores** (`backend/capa2_verificadores/privacidad/sensibilidad_qi/`): recalcula k quitando un cuasi-identificador por vez, para ver cuánto depende el riesgo del conjunto declarado (el dictamen WP216 del Grupo del Artículo 29, 2014, señala como error frecuente subir k reduciendo los cuasi-identificadores). **No detecta los que no se declararon.**
- **Privacidad: diversidad-l** (`.../privacidad/diversidad_l/`): grupos de registros que comparten el valor de un atributo sensible, de modo que se revela sin identificar a la persona (Machanavajjhala et al., 2007). Pide declarar `privacy_sensitive_attribute` (no es el atributo protegido de los sesgos); sin él, «no concluyente».
- **Privacidad: simulación de anonimización** (`.../privacidad/simulacion_anonimizacion/`): qué k se alcanzaría suprimiendo las clases pequeñas o agrupando columnas numéricas en rangos, y cuántos registros se pierden, sin cambiar los datos (Sweeney, 2002; NIST SP 800-188). Los rangos son de igual ancho: criterio de la autora, porque Sweeney exige una jerarquía por atributo.

Los tres de privacidad usan `l_threshold` (por defecto 2), `generalization_bins` (por defecto 5) y el k de quien audita, y quedan fuera del dictamen, del ICA y del TCD.

Cómo conectarlos o desconectarlos (por defecto están conectados):

```
AUDIT_OPTIONAL_MODULES=none                      # variable de entorno: all | none | explainability,governance,mitigation,qi_sensitivity,l_diversity,anonymization_simulation
python -m backend.cli audit datos.csv --spec contexto.json --disable governance mitigation l_diversity     # por corrida, en la línea de comandos
```
En la interfaz web, el panel «Módulos opcionales» (`PUT /api/sessions/{id}/modules`). Desconectado, un módulo no emite hallazgos y el orquestador raíz lo registra. **No tienen validación contra fuentes publicadas.** Detalle: `documentacion/documento_arquitectura.pdf`.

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

## Casos de estudio (`datos/conjuntos/casos_de_prueba/`)

Cada carpeta trae `datos.csv` (sintético, `python utilidades/generar_casos_de_prueba.py`) y `contexto.json` con su
resultado esperado en `_esperado`; los tests (`pruebas/test_casos_de_prueba.py`) lo comprueban.

| Caso | Y\* → Y | Esperado |
|---|---|---|
| `credito_microfinanzas` | capacidad real de pago → historial de crédito bancario tradicional | IN_SCOPE · alto · sesgo de encuadre |
| `seleccion_personal` | idoneidad para el cargo → coincidencia de palabras clave con perfiles contratados | IN_SCOPE · alto · sesgo de encuadre |
| `admision_becas` | mérito y potencial → puntaje en pruebas estandarizadas / colegio de procedencia | IN_SCOPE · alto · sesgo de encuadre |
| `credito_pago_observado` | **control**: capacidad de pago → pago observado en muestra aleatoria | IN_SCOPE · alto · **sin** sesgo de encuadre |
| `recomendador_contenido` | recomendar lo que interesa → clic | **OUT_OF_SCOPE** · sin riesgo · revisión humana |

## Cómo decide: Capa 1 con RAG (`backend/capa1_contexto/agente_capa1.py`)

El juicio semántico lo emite la **Capa 1**: recupera fragmentos de la base de conocimiento y devuelve un plan
(`OutputLayer1AuditPlan`) con la clasificación de riesgo del EU AI Act, el **IDC** (Índice de Divergencia del
Constructo, 0-100) entre Y\* e Y, los subtipos de sesgo, los atributos y proxies, y las pruebas que pide a la Capa 2.
`context/analyzer.py` lo traduce a la ficha de contexto (las tres hipótesis de sesgo) y **aplica las garantías en
código**, sin depender del LLM:

- **Piso de riesgo respaldado por la norma.** Cada dominio apunta al apartado exacto del Anexo III (ej. crédito →
  pto. 5(b)); el texto se cita. El LLM puede subir el riesgo, nunca bajarlo; `NO_DETERMINABLE` no lo mueve.
- **Jerarquía del conocimiento.** Una consulta por nivel: 1) *ley* (Reglamento UE), 2) *estándares* (NIST, ISO 24027,
  IEEE 7000), 3) *soporte académico* (Hoyos 2025; **nunca se cita como norma**). Así la ley siempre llega al prompt.
- **Citas verificadas.** El plan cita `[archivo · sección]`; cada cita debe corresponder a un fragmento realmente
  entregado, y el riesgo exige citar el Reglamento. Si no, se pide una corrección (1 reintento) y, si persiste, el
  plan se rechaza y se conserva el resultado determinista. (Se comprueba que la cita exista, no que respalde la afirmación.)
- **Evidencia textual literal.** Una sospecha de sesgo del LLM solo cuenta si cita fragmentos *literales* de lo
  declarado; si no, se descarta y queda en `decision_trace.llm_suspicions_dropped`. Las reglas por vocabulario nunca se "des-detectan".
- **Alcance.** Fuera de las 13 áreas del Anexo III la ficha es neutra (`OUT_OF_SCOPE`), con escalado humano y sin llamar al LLM.
- **Trazabilidad.** `grounding` (estado, citas con extracto, fragmentos recuperados), `decision_trace` (qué decidió cada
  componente) y `layer1_plan` (el plan completo, con `instrucciones_para_capa_2`).
- **Degradación.** Sin `GOOGLE_API_KEY`, con el índice sin construir, con cuota agotada o si el plan es incoherente, la
  ficha sale del análisis determinista y lo dice (`grounding.llm_status` / `llm_error`).

### Flujo

```
START -> context_agent -> ...

context_agent: valida las variables -> alcance (Anexo III) -> piso determinista citado
   -> Capa 1: RAG (ley / estándares / académico) -> plan estructurado (Gemini) -> validación de coherencia, citas y evidencia
   -> fusión (el LLM nunca baja el riesgo) -> plain_language
```

Las pruebas que pide la Capa 1 (`instrucciones_para_capa_2`) quedan en la ficha y se muestran en las instrucciones
para el perfilador; **la Capa 2 aún no las ejecuta automáticamente** (sus verificadores siguen planificándose con las tres hipótesis).

## Capa 2 cuantitativa (`backend/capa2_verificacion/cuantitativa/evaluador_cuantitativo.py`)

Ejecuta con los datos el plan de la Capa 1, **sin LLM** (determinista: el mismo DataFrame y el mismo plan dan siempre el mismo
reporte). Devuelve un `ReporteCapa2Cuantitativo` (Pydantic, `extra="forbid"`) que queda en `AuditState.layer2_report`.

| Prueba | Criterio (convención) |
|---|---|
| Disparate Impact Ratio (DIR) | `P(Y=1\|grupo) / P(Y=1\|referencia) >= 0.80` |
| Diferencia de paridad estadística (SPD) | `\|P(Y=1\|grupo) - P(Y=1\|referencia)\| <= 0.10` |
| Información mutua proxy-atributo | `I(X; A) < 0.10` nats |
| V de Cramér proxy-atributo | `V < 0.30` (Cohen; la especificación no fija umbral) |
| Disparidad de faltantes en Y | `\|P(nulo\|grupo) - P(nulo\|referencia)\| <= 0.05` |
| k-anonimato (atributos sensibles + proxies) | k=1 CRÍTICO; k<5 ALTO; k<10 MEDIO; si no, BAJO; sin cuasi-identificadores: `NO_EVALUABLE` |

- **Grupo de referencia:** el declarado; si no, el de **mayor tasa favorable** (el de menor tasa de nulos en faltantes) entre los
  grupos con n ≥ 30. La moda enmascara la disparidad cuando el grupo más frecuente es el desfavorecido.
- **Qué es «favorable»:** `Y=1` solo se asume en columnas 0/1 o True/False. Para otra `Y` se declara `favorable_outcome` o
  `favorable_threshold` (y, si se quiere, `reference_groups`) en el metadato. La Capa 1 los copia al plan **por código** con origen
  `DECLARADO`. Si no se declaran, el LLM puede *proponerlos* (`PROPUESTO_POR_LLM`, con justificación): la Capa 2 los usa, los marca en cada
  observación, los lista en `parametros_no_confirmados` y el estado general **no puede ser APROBADO**. Sin definición, DIR y SPD son
  **no concluyentes** (`concluyente=false`, `valor_calculado=null`): ni aprueban ni reprueban.
- **Estado general:** `REPROBADO` (alguna falla) · `INCOMPLETO` (algo no concluyente, no soportado o no confirmado) · `APROBADO` · `SIN_PRUEBAS`.
- Los nombres de prueba de la Capa 1 son texto libre: se traducen por palabras clave; lo que no se reconoce va a `pruebas_no_soportadas`.
- **En el grafo** es el nodo `quantitative_evaluator` (en paralelo con los verificadores existentes, que siguen corriendo). Solo se ejecuta si la
  Capa 1 produjo un plan; si cayó al modo determinista o el uso está fuera de alcance, se omite.
- La ficha técnica (datasheet, Gebru et al. 2021) incluye solo los campos **cuantitativos**; los cualitativos los declara quien audita.

## Capa 3: dictamen de gobernanza (`backend/capa3_gobernanza/reportero_capa3.py`)

Consolida `layer1_plan` + `layer2_report` + la latencia del pipeline en un `DictamenFinalGobernanza` (determinista, sin LLM, sin fechas
en el documento): estado global, resumen ejecutivo, métricas de la tesis, *Datasheet for Datasets* en Markdown y acciones recomendadas.
Exporta con `exportar_json` y `exportar_datasheet_markdown`. Ejemplo: `python -m backend.capa3_dictamen.reportero_capa3`.

- **ICA** (Índice de Coincidencia de Auditoría) = pruebas *concluyentes* reprobadas que la Capa 1 había previsto / reprobadas × 100 (100 si no hay).
  Previsión: DIR/SPD si IDC ≥ 50 o riesgo de medición ≠ BAJO; proxies si la columna estaba en `proxies_sospechosas`; faltantes si se detectó
  `MEDICION_DIFERENCIAL` o `RUI_ETIQUETA`. Una prueba no concluyente **no** es una reprobación (la Capa 2 le pone `cumple_criterio=false`).
- **TCD** (Tasa de Cobertura de Dimensiones) = dimensiones *realmente evaluadas* / 4 × 100: Equidad (≥1 prueba concluyente), Privacidad (k-anonimato evaluado),
  Transparencia (Y\*, Y y fundamentación definidos) y Responsabilidad (clasificación legal determinada + pruebas instruidas).
- **Estado global:** el más grave entre la Capa 2 (REPROBADO / INCOMPLETO / SIN_PRUEBAS), la privacidad (CRÍTICO → REPROBADO; ALTO o no evaluable → alertas) y la
  clasificación legal (NO_DETERMINABLE → alertas). Nunca es APROBADO con k = 1.
- **En el grafo** es el nodo `governance_reporter`, el último: espera a las tres ramas paralelas (verificadores de sesgo, privacidad y
  evaluador cuantitativo) y escribe `AuditState.governance_report`. La latencia es el tiempo desde que se creó el estado (`created_at`,
  al arrancar `invoke`) hasta que el nodo empieza. Se omite si falta el plan de la Capa 1 o el `layer2_report` (Capa 1 en modo determinista).
- Esas cuatro dimensiones (Equidad, Transparencia, Responsabilidad, Privacidad) **no equivalen** a las dos de Hoyos en las que se especializa el agente de contexto
  (ver «Especialización»): el `coverage_audit` sigue declarando que XAI y gobernanza no están cubiertas.

## Base de conocimiento (`datos/normas/`)

Normativas en `normativas/` (PDF) y su texto limpio en `texto_limpio/` (Markdown con encabezados por
artículo/anexo). `python utilidades/clean_normativas.py` regenera el texto limpio (requiere `pdftotext`).

- **Capa 1 (RAG):** `ReglamentoIAUE.md`, `NIST.AI.100-1.md`, `ISO_24027_Sintesis.md`, `IEEE_7000_2021.md` y
  `HOYOS_2025.md` se trocean (encabezados + 600 caracteres con solape de 100) en ~2 200 fragmentos, con embeddings de
  Gemini (`gemini-embedding-001`) en ChromaDB (`datos/indice_vectorial`, ignorado por git).
- **Construir el índice:** `python -m backend.capa1_contexto.agente_capa1 --indexar`. El nivel gratuito de Gemini limita
  los embeddings a 100 por minuto **y 1 000 por día**, así que la primera vez puede tardar varios días: es
  **reanudable** (cada lote queda guardado; si se agota la cuota se detiene con un aviso y la siguiente ejecución
  continúa). El flujo normal de auditoría **nunca indexa**: abre el índice en solo lectura y, si falta algo, degrada.
- **Ejemplo (becas):** `python -m backend.capa1_contexto.agente_capa1` (necesita el índice completo y `GOOGLE_API_KEY`).
- **Fuente académica:** el trabajo de grado de Hoyos (2025) se rotula como literatura que respalda criterios, **nunca como norma**.
- **Normas con licencia** (IEEE 7000, ISO/IEC TR 24027) y sus síntesis: se usan si están en disco, pero **no están
  en el repositorio** (`.gitignore`). Sin ellas el agente cita solo lo que haya.
- El índice anterior (`.chroma/`, `backend/knowledge/`) lo sigue usando la propuesta de variable objetivo (`target/`).

## Instalación y pruebas

```
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # opcional: GOOGLE_API_KEY
python -m pytest -q
```

**Qué trae un clon limpio y qué no.** El repositorio no incluye las fuentes con derechos de autor: IEEE 7000-2021, la síntesis de ISO/IEC TR 24027 y la tesis de Hoyos (2025) (ver `.gitignore`). Sin ellas la Capa 1 funciona con el Reglamento (UE) 2024/1689 y el NIST AI RMF, y por eso se saltan las pruebas que necesitan esas fuentes (ninguna falla). Para reproducir la ablación y la validación completas hay que colocarlas en `datos/normas/` (ver `evaluacion/REFERENCIAS.md`). Tampoco se incluye la interfaz compilada: `./iniciar.sh` la compila la primera vez y necesita Node. Los datos públicos de `evaluacion/fuentes/` se descargan aparte.

## Principios clave de la arquitectura

- **Privacidad de los datos por diseño.** El modelo de lenguaje nunca procesa filas individuales: solo analiza metadatos, declaraciones de la persona auditora y estadísticas agregadas calculadas por herramientas deterministas (Pandas, Fairlearn, SciPy). Los valores de columnas identificadoras ni siquiera se le muestran.
- **Resiliencia ante fallos de la API.** Si Gemini devuelve un error (por ejemplo, 503), la Capa 1 sigue con sus reglas deterministas (el piso de riesgo respaldado por el Anexo III y los antipatrones por vocabulario, en `capa1_contexto/analizador.py` y `fundamentacion.py`), la auditoría continúa y el informe deja registro visible de que se usó solo ese respaldo.
- **Trazabilidad y evidencia.** Cada hallazgo se clasifica como SUPPORTED, NOT_SUPPORTED o INCONCLUSIVE (esta última es una respuesta válida: nunca se rellena ni se adivina) e indica la fuente de cada umbral: una fuente leída, una convención o un criterio del autor (`backend/nucleo/procedencia.py`).
- **Gobernanza cuantitativa.** El dictamen reporta el Índice de Coincidencia de Auditoría (ICA, hoy provisional: es la coincidencia interna entre capas, no el acierto frente a expertos), la Tasa de Cobertura de Dimensiones (TCD, limitada al 50 % por cubrir 2 de las 4 dimensiones del marco de Hoyos) y la latencia.

## Estructura

Todo está nombrado en español y agrupado por función: **backend** (la aplicación), **frontend** (la interfaz), **datos** (lo que lee y escribe) y **evaluacion** (la evidencia). Todos los comandos se ejecutan desde la raíz del proyecto, sin variables de entorno.

```
ethical-ai-audit-tool/
├── README.md, requirements.txt, pytest.ini, iniciar.sh, .env.example
│
├── backend/                             LA APLICACIÓN (paquete Python `backend`)
│   ├── main.py                          servidor web: `uvicorn backend.main:app`
│   ├── cli.py                           profile / context / audit / chat
│   ├── nucleo/                          rutas.py (dónde está cada carpeta), enumeraciones, procedencia, guarda_nodos, llm/
│   ├── esquemas/                        contratos de datos (Pydantic): contexto.py (Capa 1) y hallazgos.py (verificadores)
│   ├── grafo/                           estado.py (estado de la auditoría) y construir_grafo.py: el ORQUESTADOR GENERAL (LangGraph)
│   ├── capa1_contexto/                  Capa 1: sospecha, con modelo de lenguaje y normas, sin mirar los datos
│   │   ├── agente.py                      nodo del grafo; valida variables y columnas
│   │   ├── agente_capa1.py                esquemas, RAG (ChromaDB + Gemini) y agente con salida estructurada
│   │   ├── analizador.py, fundamentacion.py, alcance.py, base_de_dominios.py, puente_capa1.py, presentacion.py
│   │   └── conocimiento/                  troceo, índice y recuperación de pasajes citables
│   ├── capa2_verificadores/             Capa 2: verificación con los datos (determinista)
│   │   ├── sesgos/                        orquestador de sesgos + un agente por carpeta
│   │   │   ├── orquestador.py               planifica y contrasta lo sospechado con lo medido
│   │   │   ├── disparidad_tasas/            sesgo histórico            (agente.py + verificador.py)
│   │   │   ├── condicionada/                disparidad condicionada por factores legítimos
│   │   │   ├── faltantes/                   valores faltantes (sesgo de selección)
│   │   │   ├── disparidad_errores/          errores entre grupos (sesgo de medición)
│   │   │   └── mitigacion/                  reponderación propuesta (módulo opcional)
│   │   ├── privacidad/
│   │   │   ├── reidentificacion/            k-anonimato
│   │   │   ├── minimizacion/                minimización de datos
│   │   │   ├── sensibilidad_qi/             k al quitar cada cuasi-identificador (módulo opcional)
│   │   │   ├── diversidad_l/                ataque de homogeneidad (módulo opcional)
│   │   │   └── simulacion_anonimizacion/    escenarios de generalización y supresión (módulo opcional)
│   │   ├── explicabilidad/                documentación y trazabilidad (módulo opcional)
│   │   ├── gobernanza/                    riesgos de gobernanza declarados (módulo opcional)
│   │   └── cuantitativa/                  evaluador cuantitativo del plan de la Capa 1
│   ├── capa3_dictamen/                  Capa 3: dictamen, ICA, TCD, latencia y datasheet
│   ├── orquestador_raiz/                coordinación entre dimensiones y cobertura del marco de Hoyos
│   ├── herramientas/                    cálculos compartidos (sesgos, privacidad, mitigación) y lectura de CSV
│   ├── interfaz/                        api/ (FastAPI), chat/, perfilado/, variable_objetivo/ (propuesta de la columna Y)
│   └── arnes_evaluacion/                evaluación de la Capa 1 contra casos etiquetados
│
├── frontend/                            LA INTERFAZ (React + Vite)
│   └── src/  componentes/  paginas/  servicios/  App.jsx  etiquetas.js  estilos.css
│
├── datos/                               LO QUE LA APLICACIÓN LEE Y ESCRIBE
│   ├── conjuntos/                       datasets, fichas y declaraciones (los de terceros no se versionan)
│   ├── normas/                          normas y textos que indexa la Capa 1
│   ├── pruebas_manuales/                entradas malas y casos sintéticos para probar a mano (ver su LEEME)
│   ├── indice_vectorial/                índice de la Capa 1 (se genera; no borrar: cuesta días de cuota de Gemini)
│   ├── cache_llm/                       respuestas guardadas del modelo (se genera; no se versiona)
│   └── auditorias_guardadas/            conversaciones y auditorías guardadas (se genera)
│
├── documentacion/                       documento de arquitectura y diseño técnico (HTML y PDF)
│
├── evaluacion/                          LA EVIDENCIA: casos, resultados e informes (índice en su README)
│   ├── validacion_publicada/            replicación de auditorías publicadas
│   ├── sensibilidad_umbrales/           sensibilidad de los umbrales sin fuente
│   ├── ablacion_capa1/                  experimento de la Capa 1: solo reglas, modelo sin normas, modelo con normas
│   ├── agente_conversacional/           evaluación del chat con el modelo real
│   └── resultados/                      salidas de las corridas (finales, citadas y histórico)
├── pruebas/                             766 pruebas, por capa: capa1_contexto, capa2_verificadores, capa3_dictamen, interfaz, nucleo, orquestador_raiz, validacion
└── utilidades/                          guiones: preparar y descargar datos, validar con auditorías publicadas
```

**Ya no quedan módulos que existan solo como nombre.** Los tres de la Capa 1 son fachadas (ver abajo); la Capa 3, la configuración, las declaraciones y las herramientas de cálculo tienen su lógica en su propio archivo (ver abajo).

**Comandos desde la raíz.** El servidor: `./iniciar.sh`. La línea de comandos: `python -m backend.cli ...`. Las pruebas: `python -m pytest`.


## Interfaz web (React)

Interfaz local para declarar el contexto (por chat o con formulario), ejecutar la auditoría y ver el informe con la procedencia de cada umbral.

```bash
# 1. Construir la interfaz (una vez; requiere Node 18+)
cd frontend && npm install && npm run build && cd ..

# 2. Levantar la API y la interfaz en http://127.0.0.1:8000
venv/bin/python -m uvicorn backend.interfaz.api.app:app --port 8000   # o simplemente: ./iniciar.sh
```

- Con `GOOGLE_API_KEY` en `.env` el chat con el asistente está activo; sin ella se declara con el formulario y la auditoría corre igual.
- Para desarrollar la interfaz con recarga en caliente: levantar la API como arriba y, en otra terminal, `cd frontend && npm run dev` (http://localhost:5173, reenvía `/api` al puerto 8000).
- Las conversaciones y auditorías se guardan en `datos/auditorias_guardadas/` (ignorada por git).


## Caché de respuestas del modelo (opcional, apagada por defecto)

Para no gastar cuota de Gemini al repetir una corrida y poder reproducir una respuesta exacta:

```
AUDIT_LLM_CACHE=on python -m backend.cli audit ...                  # cualquier ejecución
python -m backend.arnes_evaluacion --casos evaluacion/casos --repeticiones 2 --cache
```

Solo se guardan respuestas correctas (un 429 o un 503 se reintenta la próxima vez). La clave incluye el prompt, el modelo, la temperatura y el esquema de salida, así que cambiar cualquiera de ellos fuerza una consulta nueva. El arnés usa un espacio de nombres por repetición: repetir la misma entrada sigue midiendo la variabilidad del modelo. Los archivos quedan en `datos/cache_llm/` (no se versiona: contienen los prompts, que incluyen datos del dataset) y el resumen de la evaluación avisa cuando se usó la caché. Código en `backend/nucleo/llm/cache.py`.

## Preguntas frecuentes (respuestas fijas)

`backend/interfaz/preguntas_frecuentes.py` reúne diez respuestas sobre cómo funciona el sistema (qué hace, capas, quién decide, «no concluyente», umbrales, límites, módulos, validación, caché). **No pasan por el modelo**: no gastan cuota, no cambian de una vez a otra y cada una indica dónde está documentada. Se ven en la interfaz (panel «Cómo funciona»), con `/ayuda` en el chat de la línea de comandos, en `GET /api/faq`, y el asistente las usa con la herramienta `faq` en lugar de improvisar. Una prueba comprueba que los archivos que citan existen y que los umbrales mostrados salen del código.

**Fachadas de la Capa 1 (2026-10-26).** `capa1_contexto/buscador_normas.py`, `validador_citas.py` y `reglas_fallback.py` ya no son marcadores vacíos: son fachadas que reexportan, con nombres que dicen su función, las funciones que ya existían (no copian ni mueven lógica; una prueba comprueba que apuntan a los mismos objetos). Siguen coexistiendo dos bases de conocimiento (844 y 2.225), y `buscador_normas.py` las nombra por separado.

**Capa 3 modularizada (2026-10-26).** La lógica de `capa3_dictamen/reportero_capa3.py` se movió a su propio archivo, tal como indica la arquitectura: `metricas_ica_tcd.py` (ICA y TCD), `evaluador_dictamen.py` (estado global, resumen y acciones), `generador_datasheet.py` (datasheet), `formato.py` (utilidades compartidas) y `esquemas/dictamen.py` (contrato de salida y lectura de los planes). `reportero_capa3.py` conserva el orquestador `Capa3ReporteroGobernanza` y reexporta los nombres de siempre. El dictamen producido es **idéntico carácter por carácter** al anterior (comparado en 5 variantes de entrada) y las pruebas pasan. Es un cambio de organización en un componente de otra autoría: conviene que el director lo sepa.

**Cálculo, configuración y declaraciones separados (2026-10-26).**
- `herramientas/calculo_sesgos.py` y `calculo_privacidad.py` contienen la estadística pura (comparación entre grupos, modelo logístico y estandarización, faltantes de Y, clases de equivalencia, homogeneidad, identificadores directos, columnas redundantes). **No definen ningún umbral**: los reciben como argumentos; los valores y su procedencia siguen en los verificadores y en `nucleo/procedencia.py`. Una prueba lo comprueba.
- `nucleo/configuracion.py` es el único módulo que lee el entorno (`GOOGLE_API_KEY`, `AUDIT_OPTIONAL_MODULES`, `AUDIT_LLM_CACHE`, `NORMS_RETRIEVER`) y tiene el modelo por defecto; `VARIABLES_DE_ENTORNO` documenta cada una, y una prueba comprueba que ningún otro módulo lee el entorno.
- `esquemas/declaraciones.py` tiene el vocabulario de declaraciones (campos, tipos, normalización); `ChatSession` lo usa sin copiarlo y sigue validando contra los datos.
- **Comprobación:** antes y después se guardó el resultado completo de todos los verificadores sobre COMPAS, Berkeley, Adult y un conjunto sintético con faltantes; las dos fotos son idénticas byte a byte, y las 612 pruebas pasan. No se sabe nada nuevo sobre el sistema: cambió dónde vive el código, no lo que calcula.

**Mejoras del 2026-10-26.** Cronómetro de nodos (tiempo de la Capa 1 frente al de los verificadores), contraste del dictamen con los hallazgos y segunda lectura del TCD por criterios, plan previo de la auditoría (panel «Qué se puede evaluar con lo declarado», `GET /api/sessions/{id}/audit-plan`) e informe completo en Markdown (botón de la interfaz, `GET /api/sessions/{id}/report.md`, `python -m backend.cli audit ... --informe-md informe.md`). Detalle y límites en `documentacion/documento_arquitectura.pdf`.
