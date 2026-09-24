# Documentación Técnica Detallada — Herramienta de Auditoría Ética de IA

> Este documento explica, con el máximo nivel de detalle razonable, **cómo funciona** cada pieza del sistema, **por qué se construyó así** (y no de otra manera), **qué librería/método se usa** en cada punto y **qué significa matemática/conceptualmente** cada cálculo. Está pensado como referencia técnica citable para el documento de tesis.

---

## Índice

1. [Filosofía de diseño y por qué determina todo lo demás](#1-filosofía-de-diseño)
2. [El flujo de punta a punta](#2-el-flujo-de-punta-a-punta)
3. [La ontología: cómo se modelan los datos que viajan por el sistema](#3-la-ontología)
4. [El orquestador: LangGraph y el patrón Supervisor-Workers](#4-el-orquestador)
5. [Nivel 1 — Diagnóstico de calidad de datos](#5-nivel-1--diagnóstico-de-calidad-de-datos)
6. [Nivel 2 — Los 4 pilares éticos, en detalle método por método](#6-nivel-2--los-4-pilares-éticos)
7. [Clasificación de riesgo: cómo se decide LOW/MEDIUM/HIGH/CRITICAL](#7-clasificación-de-riesgo)
8. [Configuración centralizada](#8-configuración-centralizada)
9. [La capa de LLM opcional](#9-la-capa-de-llm-opcional)
10. [Las tres interfaces: CLI, Streamlit, FastAPI+React](#10-las-tres-interfaces)
11. [Por qué esta librería y no otra — tabla resumen](#11-por-qué-esta-librería-y-no-otra)
12. [Pruebas](#12-pruebas)

---

## 1. Filosofía de diseño

Todo el sistema se rige por un principio único, del cual se derivan casi todas las decisiones de arquitectura: **"Auditor, no Corrector"**.

El software **diagnostica y explica** riesgos éticos en un dataset (y opcionalmente un modelo), pero **nunca ejecuta ninguna acción correctiva sobre los datos por sí mismo**. Cuando detecta un problema, genera una *receta de mitigación* (texto/código) para que un humano la revise y la ejecute — nunca la aplica automáticamente.

Esto se traduce en decisiones concretas de código que verás repetidas en todo el proyecto:

- Los "motores de prescripción" (`generate_fairness_prescription`, `generate_privacy_prescription`, etc.) **reciben resultados ya calculados** y solo deciden si hay que prescribir una receta — nunca recalculan ni tocan el dataset.
- El `risk_level` de cada hallazgo **siempre** lo calcula una función determinista (`classify_risk_level`), nunca un LLM — incluso cuando el LLM está disponible y activo.
- El módulo de calidad de datos (Nivel 1) tiene un método `.analyze(df)` que es **de solo lectura**: no existe ningún método en `DataCleaningAdvisor` que modifique un DataFrame.

Por qué importa esto para la arquitectura: significa que el "núcleo" del sistema (orquestador + 4 agentes + motor de calidad) es **100% determinista y no depende de ningún servicio externo** (no necesita internet, no necesita una API key, no tiene coste variable, es perfectamente reproducible byte a byte dado el mismo CSV). El LLM es una capa **estrictamente aditiva** encima de ese núcleo — se explica en la sección 9.

---

## 2. El flujo de punta a punta

```
                     ┌─────────────────────────────────────┐
                     │   ENTRADA: CSV + dataset_metadata     │
                     └───────────────────┬───────────────────┘
                                          │
                     ┌────────────────────▼────────────────────┐
                     │  NIVEL 1 (opcional, independiente):       │
                     │  DataCleaningAdvisor -- diagnóstico de    │
                     │  calidad (nulos, outliers, asimetría)     │
                     └────────────────────────────────────────┘
                                          │
                     ┌────────────────────▼────────────────────┐
                     │  NIVEL 2: build_audit_graph().invoke(...) │
                     │                                            │
                     │   START → supervisor_node                 │
                     │              │ (fan-out paralelo)          │
                     │   ┌──────────┼──────────┬───────────┐     │
                     │ fairness  privacy  accountability transp. │
                     │   └──────────┴──────────┴───────────┘     │
                     │              │ (fan-in automático)         │
                     │        consolidate_results_node → END      │
                     └────────────────────┬────────────────────┘
                                          │
                     ┌────────────────────▼────────────────────┐
                     │        final_report (dict/JSON)           │
                     └────────────────────┬────────────────────┘
                                          │
              ┌───────────────────────────┼───────────────────────────┐
              ▼                           ▼                           ▼
      CLI (main.py):              Streamlit (app.py):          FastAPI + React:
      print(json)                 chat-first dashboard          API + SPA
                                          │                           │
                                          └─────────┬─────────────────┘
                                                     ▼
                                     NIVEL 3 (opcional): capa LLM
                                     (ethical_audit/llm/) — narrativa,
                                     resumen ejecutivo, chat sobre el
                                     reporte. Nunca decide risk_level.
```

**Por qué esta separación en niveles**: cada nivel puede funcionar sin el siguiente. Puedes usar solo Nivel 1 (limpieza de datos genérica, sin saber nada de ética de IA). Puedes correr Nivel 1+2 sin ninguna clave de API (100% determinista). Solo si quieres narrativa en lenguaje natural o un chat conversacional necesitas el Nivel 3, y si falla o no está configurado, los Niveles 1 y 2 siguen funcionando exactamente igual — es un requisito de diseño explícito, no un accidente.

---

## 3. La ontología

Todo el "lenguaje común" que usan los distintos componentes vive en `ethical_audit/ontology/`, modelado con **Pydantic v2**. Se eligió Pydantic (y no simplemente dicts o `dataclasses`) porque:

1. **Validación en tiempo de ejecución**: un `AgentCommunicationMessage` mal formado falla inmediatamente al construirse, no silenciosamente más adelante en el pipeline.
2. **Serialización JSON nativa** (`model_dump(mode="json")`) — necesaria porque el `final_report` termina viajando por HTTP (FastAPI) y por la UI de Streamlit/React.
3. Es la dependencia que **LangGraph mismo** usa para tipar el estado del grafo (`StateGraph(AuditState)`), así que no se introduce una librería adicional solo para esto.

### `AgentCommunicationMessage` (`ontology/messages.py`)

Es el **único** formato válido en el que un agente puede reportar un hallazgo. Dos decisiones de diseño clave:

```python
model_config = ConfigDict(frozen=True, extra="forbid")
```

- `frozen=True`: una vez creado, un hallazgo **no se puede mutar**. Es un registro de auditoría — si se pudiera cambiar después de emitido, se rompería la trazabilidad (¿fue este el valor que realmente calculó el agente, o alguien lo modificó después?).
- `extra="forbid"`: si un agente intenta agregar un campo no declarado en el esquema, Pydantic **lanza un error** en vez de aceptarlo silenciosamente. Esto fuerza a que cualquier cambio de esquema sea intencional y coordinado entre los 4 agentes (que corren en paralelo y son código independiente).

Campos y su razón de ser:

| Campo | Por qué existe |
|---|---|
| `header: MessageHeader` | Separa el "quién/cuándo" (enrutamiento) del "qué" (contenido ético) — permite auditar la traza de comunicación sin acoplarse al esquema del hallazgo. |
| `risk_level` | Siempre viene de `classify_risk_level`, nunca de un LLM (ver sección 7). |
| `reasoning_chain: list[str]` | Obligatorio y **validado como no-vacío** (`@field_validator`) — todo hallazgo debe ser explicable paso a paso, sin excepción. Un hallazgo sin razonamiento no es auditable por un humano. |
| `remediation_recipe: Optional[str]` | `None` para hallazgos de medición pura; texto/código solo cuando lo produce un motor de *prescripción*. Es un campo explícito (no texto libre dentro de `description`) para que `extra="forbid"` lo siga validando. |

### `AuditState` (`ontology/state.py`)

Es el estado compartido que fluye por todos los nodos del grafo de LangGraph. La decisión más importante aquí son los **reducers**:

```python
messages: Annotated[list[AgentCommunicationMessage], operator.add] = Field(default_factory=list)
completed_dimensions: Annotated[list[EthicalDimension], _merge_unique_dimensions] = Field(default_factory=list)
error_log: Annotated[list[str], operator.add] = Field(default_factory=list)
```

**Por qué son necesarios**: LangGraph ejecuta los 4 agentes en el **mismo superstep** (paralelismo real, no secuencial — ver sección 4). Sin un reducer declarado, un campo del estado solo admite **una** escritura por superstep (semántica "last write wins"); con 4 agentes escribiendo simultáneamente a `messages`, LangGraph lanzaría `InvalidUpdateError`. `operator.add` (la función suma de Python, que en listas concatena) le dice a LangGraph "cuando lleguen 4 escrituras a este campo en el mismo paso, concaténalas en vez de fallar".

`completed_dimensions` usa un reducer *custom* (`_merge_unique_dimensions`) en vez de `operator.add` puro, porque si un nodo se reintenta (a futuro), `operator.add` duplicaría la dimensión en la lista — el merge por conjunto lo evita.

---

## 4. El orquestador

**Archivos**: `ethical_audit/graph/build_graph.py` (topología) + `ethical_audit/agents/supervisor.py` (lógica de supervisor y consolidación).

**Librería**: [LangGraph](https://github.com/langchain-ai/langgraph).

### ¿Por qué LangGraph y no, por ejemplo, simplemente 4 llamadas a función en un `for`?

Porque el problema tiene 3 requisitos que un `for` secuencial no resuelve limpiamente:

1. **Paralelismo real**: los 4 agentes son independientes entre sí (Fairness no necesita el resultado de Privacy para nada) — correrlos en paralelo reduce la latencia total a "el más lento de los 4", no a la suma de los 4.
2. **Sincronización automática (fan-in)**: el Consolidador necesita esperar a que los 4 terminen antes de calcular el riesgo global — sin un framework de orquestación, esto hay que implementarlo a mano con locks/futures.
3. **Aislamiento de fallos por nodo**: si Privacy falla (ej. falta el modelo de spaCy), los otros 3 deben poder terminar igual.

LangGraph resuelve los 3 puntos con primitivas nativas: `add_conditional_edges` (fan-out), el modelo de ejecución **Pregel/BSP** (Bulk Synchronous Parallel — el mismo modelo que usa Apache Giraph/Spark GraphX para grafos distribuidos: todos los nodos de un "superstep" corren en paralelo, y el siguiente superstep no empieza hasta que todos terminan) para el fan-in automático, y el propio decorador `audit_node_guard` (construido sobre el patrón estándar de Python try/except) para el aislamiento.

### Topología exacta (`build_audit_graph`)

```python
graph = StateGraph(AuditState)
graph.add_node("supervisor", supervisor_node)
graph.add_node("fairness_agent", fairness_agent_node)
graph.add_node("transparency_agent", transparency_agent_node)
graph.add_node("accountability_agent", accountability_agent_node)
graph.add_node("privacy_agent", privacy_agent_node)
graph.add_node("consolidator", consolidate_results_node)

graph.add_edge(START, "supervisor")
graph.add_conditional_edges("supervisor", route_to_specialists, list(SPECIALIST_NODES))
for node_name in SPECIALIST_NODES:
    graph.add_edge(node_name, "consolidator")
graph.add_edge("consolidator", END)
```

**Por qué `add_conditional_edges` y no 4 `add_edge` fijos**: `route_to_specialists` devuelve una `list[str]` con los nombres de los nodos a los que despachar. LangGraph interpreta una lista devuelta por una conditional edge como "despacha a TODOS estos en el mismo superstep" (fan-out paralelo real). Si en el futuro se quiere una auditoría parcial (ej. solo Privacy), basta con que el Supervisor decida `pending_dimensions = [PRIVACY]` — la topología del grafo **no cambia**, porque el ruteo está gobernado por una decisión de negocio (`state.pending_dimensions`), no hardcodeado en el grafo.

### `supervisor_node` — qué hace y qué NO hace

```python
def supervisor_node(state: AuditState) -> dict:
    return {
        "status": AuditStatus.IN_PROGRESS,
        "pending_dimensions": ALL_DIMENSIONS,
    }
```

No calcula ninguna métrica. Su única responsabilidad es **decisión de negocio** (qué auditar), separada de **decisión de topología** (`route_to_specialists`, que traduce esa decisión a nombres de nodo) y de **conocimiento de dominio** (que vive exclusivamente en cada agente especialista). Esta separación (principio de responsabilidad única) es lo que permite testear/reemplazar cada pieza de forma independiente.

### `consolidate_results_node` — el fan-in

```python
def consolidate_results_node(state: AuditState) -> dict:
    overall_risk = _determine_overall_risk(state.messages)
    risk_by_dimension = _group_risk_by_dimension(state.messages)
    report = {
        "audit_id": str(state.audit_id),
        "dataset_reference": state.dataset_reference,
        "dimensions_evaluated": [d.value for d in state.completed_dimensions],
        "overall_risk_level": overall_risk.value,
        "risk_by_dimension": risk_by_dimension,
        "findings": [m.model_dump(mode="json") for m in state.messages],
        "errors": list(state.error_log),
    }
    return {"status": AuditStatus.COMPLETED, "final_report": report}
```

LangGraph **solo ejecuta este nodo cuando todos los nodos conectados a él (los 4 agentes) terminaron su superstep** — es una garantía del modelo de ejecución, no algo que el código tenga que verificar manualmente (no hay ningún `if all_agents_done`).

`_determine_overall_risk` toma el **máximo** entre las 4 dimensiones (`RiskLevel` es una escala ordinal LOW < MEDIUM < HIGH < CRITICAL): una sola dimensión CRITICAL invalida el dataset completo aunque las otras 3 sean LOW. Es una decisión conservadora deliberada — el riesgo global no es un promedio, porque promediar escondería un problema crítico aislado.

### `audit_node_guard` — aislamiento de fallos (`agents/common.py`)

```python
def decorator(node_fn):
    @functools.wraps(node_fn)
    def wrapper(state: AuditState) -> dict:
        try:
            return node_fn(state)
        except Exception as exc:
            logger.exception(...)
            return {"error_log": [f"[{role.value}] {type(exc).__name__}: {exc}"]}
    return decorator
```

Cada uno de los 4 agentes está decorado con esto. Si Privacy lanza una excepción (por ejemplo, porque falta el modelo de spaCy), la excepción **no se propaga** — se captura, se registra en `error_log` (que tiene reducer `operator.add`, así que es seguro que los 4 agentes escriban ahí concurrentemente), y el grafo sigue su curso normal hasta el Consolidador, que reportará ese error dentro de `final_report["errors"]` sin que el resto de la auditoría se pierda.

**Límite conocido de este mecanismo** (documentado durante el desarrollo): `except Exception` no captura `SystemExit` ni `BaseException` en general. Se descubrió que, si falta el modelo de spaCy, la ruta interna de auto-descarga de spaCy/Presidio puede llamar a `sys.exit(1)`, lo cual **sí** tumbaría el proceso completo pese a este decorador. Es una vulnerabilidad de aislamiento conocida y documentada, no corregida en el motor (se mitigó únicamente en el script de benchmarking con un monkeypatch local).

---

## 5. Nivel 1 — Diagnóstico de calidad de datos

**Archivo**: `ethical_audit/quality/data_cleaning_advisor.py`. **Clase**: `DataCleaningAdvisor`.

Es deliberadamente **independiente del grafo de LangGraph** — no necesita `dataset_metadata`, no le importa qué columna es "sensible" o "PII", solo aplica estadística descriptiva a **todas** las columnas del DataFrame, sin importar su significado semántico.

### Método `.analyze(df)` — por qué es de solo lectura

No existe, en toda la clase, ningún método que reciba un DataFrame y devuelva uno modificado. `.analyze()` recibe `df`, lo inspecciona, y devuelve una lista de `ColumnHealthReport` (objetos inmutables, `@dataclass(frozen=True)`, mismo patrón que `AgentCommunicationMessage`). Esto materializa Human-in-the-Loop a nivel de tipo: es **imposible**, por la forma en que está escrita la clase, que el motor limpie datos por accidente.

### Asimetría (Skewness) — `scipy.stats.skew`

```python
skewness = float(stats.skew(non_null))
```

Mide el grado y dirección de la cola de una distribución. Un valor cercano a 0 indica simetría; positivo indica cola larga a la derecha (ej. ingresos); negativo, cola larga a la izquierda.

**Por qué determina Media vs. Mediana** (`SKEWNESS_SYMMETRIC_THRESHOLD = 0.5`):

- Bajo simetría (`|skew| < 0.5`), la media es un estimador insesgado y eficiente.
- Bajo asimetría (`|skew| >= 0.5`), la media se distorsiona por la cola larga; la mediana es robusta porque tiene un **punto de ruptura del 50%** (hasta la mitad de los datos pueden ser outliers extremos sin que la mediana se mueva arbitrariamente, propiedad que la media no tiene).

El umbral 0.5 es una convención de estadística descriptiva (Bulmer, 1979: <0.5 "aproximadamente simétrico", 0.5–1.0 "moderado", >1.0 "alto") adoptada aquí como frontera operativa binaria — se documenta explícitamente en el código como una simplificación de un espectro continuo.

### Outliers: IQR vs. Z-Score, y por qué IQR es el criterio por defecto

```python
q1, q3 = non_null.quantile(0.25), non_null.quantile(0.75)
iqr = q3 - q1
lower_bound = q1 - 1.5 * iqr
upper_bound = q3 + 1.5 * iqr
```

**IQR (Rango Intercuartílico)**: un outlier es un valor fuera de `[Q1 - 1.5·IQR, Q3 + 1.5·IQR]`. Es robusto porque **los cuartiles no se distorsionan por los propios outliers** que se están buscando.

```python
z_scores = np.abs(stats.zscore(non_null, ddof=0))
```

**Z-Score**: outlier si `|z| = |(x - media) / desviación_estándar| > 3`. El problema es el **"enmascaramiento"**: tanto la media como la desviación estándar son sensibles a los propios outliers, así que un outlier extremo puede inflar la desviación estándar lo suficiente como para que él mismo (y otros) dejen de superar el umbral de 3 — el criterio se "ciega" a sí mismo.

Por esto, **IQR es el criterio recomendado por defecto** (usado siempre que la distribución no sea claramente simétrica); Z-Score solo se prefiere cuando `|skew| < 0.5` (distribución aproximadamente normal, donde media/desviación son estimadores confiables).

### Winsorización vs. retención (`OUTLIER_WINSORIZE_MAX_RATIO = 0.05`)

- **< 5% de la columna son outliers**: se sugiere **Winsorización** (acotar al límite de tolerancia en vez de eliminar filas) — proporción baja y dispersa, probablemente ruido.
- **≥ 5%**: se sugiere **retener y marcar para revisión de dominio**, no tratar automáticamente — una proporción alta puede reflejar un **subgrupo real** de la población, no un error de captura (ejemplo real encontrado durante el desarrollo: en el dataset Titanic, `SibSp`/`Parch` son conteos discretos de familiares a bordo, no variables continuas; el motor los marca correctamente como "asimetría alta + outliers", pero un valor como `Parch=6` es un dato legítimo, no un error — el motor da la señal estadística correcta, pero el analista humano debe reconocer el contexto de dominio).

### Bug real encontrado y corregido durante el desarrollo

La regla "cardinalidad casi-única → posible identificador" se aplicaba también a columnas **numéricas continuas** (una estatura o ingreso tiene ~100% de valores distintos por naturaleza, sin ser un ID). Se corrigió limitando esa regla exclusivamente a columnas no numéricas — documentado en el código como comentario permanente para que no se reintroduzca.

---

## 6. Nivel 2 — Los 4 pilares éticos

Cada pilar sigue el mismo patrón arquitectónico: el **agente** (`agents/*_agent.py`) orquesta llamadas a **tools** (`tools/*_tools.py`, funciones decoradas con `@tool` de `langchain_core` — esto las hace invocables tanto directamente como, a futuro, por un LLM con function-calling si se quisiera, aunque hoy se invocan siempre de forma determinista vía `.invoke({...})`), cada tool hace `load_dataset()` (que es literalmente `pd.read_csv`, centralizado en `common/data_loading.py` para que el día que se soporte Parquet/una base de datos, solo haya que tocar ese único punto) y calcula una métrica con una librería especializada.

### 6.1 Fairness (`fairness_agent.py` + `fairness_tools.py`)

#### Disparate Impact Ratio — `pandas` + `scipy.stats.chi2_contingency`

$$DI = \frac{P(\text{favorable} \mid \text{grupo desprotegido})}{P(\text{favorable} \mid \text{grupo privilegiado})}$$

Es la fórmula estándar de la **EEOC** (Equal Employment Opportunity Commission, EE. UU.) — la "regla del 80%" (four-fifths rule): si $DI < 0.80$, hay indicio de impacto adverso.

**Por qué el cálculo del riesgo NO usa `classify_risk_level` directamente sobre el DI crudo**: el DI no es monótono respecto al riesgo — tanto $DI=0.5$ (el grupo desprotegido es favorecido la mitad de veces) como $DI=1.8$ (el grupo desprotegido es favorecido casi el doble) son **igual de graves**, solo que en direcciones opuestas. Un umbral único "mientras más alto, peor" clasificaría mal $DI=1.8$ como "bueno". La solución implementada:

```python
log_deviation = abs(math.log(disparate_impact))
log_upper_bound = math.log(1.25)  # 1/0.80 = 1.25 exactamente
return classify_risk_level(log_deviation, log_upper_bound, higher_is_worse=True)
```

Se mide la **distancia logarítmica a la paridad perfecta** ($DI=1.0 \Rightarrow \log(DI)=0$). En escala logarítmica, $DI=0.80$ y $DI=1.25$ están a la misma distancia de 0 ($\log(0.80) = -0.223$, $\log(1.25) = +0.223$) — la banda de tolerancia se vuelve simétrica, y ahora sí se puede reutilizar `classify_risk_level` sobre el valor absoluto de esa desviación.

**Prueba chi-cuadrado complementaria** (`scipy.stats.chi2_contingency`): el DI mide significancia **práctica** (¿la brecha es grande?); el p-valor de independencia mide significancia **estadística** (¿la brecha es sistemática dado el tamaño de la muestra, o podría ser producto del azar?). Se reportan ambas porque son preguntas distintas — un DI bajo con un p-valor alto podría ser ruido de una muestra pequeña.

#### VIF del atributo sensible — `statsmodels.stats.outliers_influence.variance_inflation_factor`

El **Variance Inflation Factor** mide cuánto se "infla" la varianza de un coeficiente de regresión por colinealidad con otras variables — en términos prácticos, **qué tan bien se puede predecir una variable a partir de las demás**. Aquí se usa al revés de su uso clásico (diagnosticar modelos de regresión): se calcula el VIF del **atributo sensible** (convertido a variables dummy con `pd.get_dummies`) respecto a columnas candidatas a *proxy* (ej. código postal, historial crediticio).

**Por qué importa**: si el código postal predice el género con VIF alto, un modelo que use código postal está, indirectamente, discriminando por género aunque nunca reciba la columna de género — es la forma clásica en que la discriminación "se cuela" por la puerta trasera. `VIF_THRESHOLD = 5.0` es el umbral conservador estándar de la literatura estadística de multicolinealidad (>5 moderado, >10 severo — se usa 5 para ser sensible a indicios moderados).

#### Equalized Odds Difference — `fairlearn.metrics.equalized_odds_difference`

Mide la mayor diferencia, entre subgrupos, de **tasa de verdaderos positivos (TPR)** o **tasa de falsos positivos (FPR)**. A diferencia del Disparate Impact (que solo mira si el resultado final es favorable), Equalized Odds exige que el modelo **acierte y se equivoque por igual** en ambos grupos — por eso necesita tanto la columna de verdad (`true_outcome_column`) como la de predicción (`predicted_outcome_column`), auditando **decisiones históricas ya registradas**, sin necesidad de cargar ni reentrenar ningún modelo en vivo.

#### Por qué Fairlearn y no AIF360

Ambas son librerías de fairness en ML. Se documentó explícitamente en el código un error de una versión anterior del proyecto: se había referenciado "Reweighing", que **no existe en Fairlearn** (es de AIF360, `aif360.algorithms.preprocessing.Reweighing`). Se corrigió usando `fairlearn.preprocessing.CorrelationRemover`, que sí es nativo de Fairlearn y ataca el mismo problema (reduce la correlación entre el atributo sensible y el resto de features antes de entrenar). Fairlearn se eligió como la librería principal del proyecto por integrarse de forma más directa con scikit-learn y por tener `ThresholdOptimizer`/`equalized_odds_difference` con una API estable y bien documentada.

---

### 6.2 Privacy (`privacy_agent.py` + `privacy_tools.py`)

#### Detección de PII — `presidio-analyzer` + spaCy (`es_core_news_lg`)

Presidio (de Microsoft) es un motor de detección de información personal identificable. Necesita un motor de NLP subyacente para reconocer entidades como nombres de persona dentro de texto libre — aquí se configura con **spaCy en español** (`es_core_news_lg`), porque el reconocimiento de `PERSON` depende del idioma (un modelo en inglés no reconocería bien nombres/contexto en español).

```python
_TARGET_PII_ENTITIES = ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "DOCUMENT_ID"]
```

Se restringe explícitamente a 4 tipos de entidad (no se dejan correr todos los reconocedores de Presidio, que incluyen `LOCATION`, `DATE_TIME`, `NRP`, etc.) para no introducir ruido de detecciones no solicitadas.

`DOCUMENT_ID` **no es una entidad nativa de Presidio** (no existe un formato universal de "número de documento" — varía por país: cédula colombiana, CURP mexicano, DNI español). Se registra un `PatternRecognizer` propio con una expresión regular genérica (`\b\d{7,10}\b`) como punto de partida, documentado explícitamente como algo que debe ajustarse al país objetivo real.

`metric_value` es la **tasa** de exposición (proporción de filas con al menos una entidad detectada), no un conteo crudo — para ser comparable entre datasets de distinto tamaño y compatible con `classify_risk_level` (que opera sobre razones/proporciones, no conteos absolutos).

#### k-Anonimidad — `pandas.DataFrame.groupby`

```python
group_sizes = df.groupby(quasi_identifiers).size()
k_min = int(group_sizes.min())
```

El modelo de **k-anonimidad** (Sweeney, 2002) dice: un registro es reidentificable con alta probabilidad si su combinación de cuasi-identificadores (edad + género + código postal, por ejemplo — atributos que individualmente no identifican a nadie, pero combinados sí) es compartida por **menos de k** registros en el dataset. Se agrupa por esas columnas (`groupby`) y se reporta el tamaño del grupo más pequeño (`k_min`); si `k_min < 5` (umbral por defecto), hay riesgo de reidentificación.

**Por qué la regla de PII es "tolerancia cero" pero la de Fairness admite una banda**: la exposición de PII sin enmascarar es un incumplimiento **binario** de privacidad por diseño (GDPR Art. 25) — cualquier entidad detectada ya es una violación, no hay un "nivel aceptable" de datos personales expuestos. Fairness, en cambio, admite bandas estadísticas de tolerancia porque está midiendo una tendencia poblacional, no la presencia/ausencia de un dato concreto.

---

### 6.3 Accountability (`accountability_agent.py` + `accountability_tools.py`)

#### Completitud e integridad — `pandas` puro (`isna`, `duplicated`, `select_dtypes`)

Cálculos directos: `df.isna().mean()` por columna (tasa de nulos), `df.duplicated().sum()` (filas exactamente duplicadas), detección de tipos mezclados dentro de una misma columna, y valores infinitos en columnas numéricas. Todo con pandas puro — no se necesita ninguna librería especializada porque son operaciones tabulares directas.

#### Great Expectations — validación declarativa de esquema

```python
ge_df.expect_column_to_exist(column)
ge_df.expect_column_values_to_not_be_null(column, mostly=0.95)
ge_df.expect_compound_columns_to_be_unique(list(df.columns))
```

**Por qué esto es distinto de `check_data_completeness`/`check_data_integrity`** (que ya calculan tasas de nulos/duplicados con pandas puro): Great Expectations expresa el chequeo como una **suite declarativa de expectativas** — el estándar de facto de la industria para *data contracts*/*data lineage* (documentar explícitamente qué se espera de un dataset, de forma que la validación sea versionable, reutilizable y legible por humanos no técnicos, no solo un script imperativo). Es una capa de **trazabilidad de contrato**, redundante en el cálculo pero distinta en el propósito: una cosa es "cuántos nulos hay" (tasa cruda) y otra es "¿este dataset cumple el contrato de esquema que se prometió?" (validación de conformidad).

Nota técnica del código: se usa deliberadamente la API **legacy** (`great_expectations.from_pandas`, `PandasDataset`) y se fija `great-expectations<1.0` en `requirements.txt`, porque la reescritura GX Core 1.0 (Fluent Data Context) cambió esa API — fijar la versión evita que una actualización mayor rompa la integración sin aviso.

---

### 6.4 Transparency (`transparency_agent.py` + `transparency_tools.py`)

#### Linaje de metadatos — validación de diccionario, sin librería externa

```python
_REQUIRED_METADATA_FIELDS = ("data_source", "collection_date", "dataset_owner", "informed_consent")
```

No es un cálculo estadístico: simplemente verifica que estos 4 campos de gobierno de datos estén presentes y no vacíos en `dataset_metadata`. Es la forma más simple de operacionalizar el requisito de trazabilidad documental que exigen tanto el EU AI Act (Art. 13) como el NIST AI RMF (función *Govern*).

#### VIF global — mismo método que Fairness, aplicado a TODAS las features

Reutiliza `variance_inflation_factor` de statsmodels, pero aquí mide la multicolinealidad **general** entre todas las features numéricas del dataset (no solo del atributo sensible) — es un chequeo de calidad de modelado: features altamente colineales entre sí (VIF > 10, el umbral clásico de multicolinealidad "severa") dificultan interpretar la contribución individual de cada una a una predicción.

#### Explicabilidad — SHAP (`shap.TreeExplainer`) sobre un Random Forest subrogado

```python
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X, y)
shap_values = shap.TreeExplainer(model).shap_values(X)
```

**SHAP** (SHapley Additive exPlanations) es un método de explicabilidad basado en teoría de juegos (valores de Shapley): reparte, de forma matemáticamente justa, la contribución de cada feature a cada predicción individual. `TreeExplainer` es la variante optimizada de SHAP para modelos basados en árboles (mucho más rápida que el `KernelExplainer` genérico, que es agnóstico al modelo pero computacionalmente costoso).

**Por qué un "modelo subrogado" (surrogate) y no el modelo real del usuario**: la herramienta no siempre recibe un modelo entrenado (`model_path` es opcional). Cuando no hay uno, se entrena un `RandomForestClassifier` **solo para poder auditar explicabilidad** — no para usarlo en producción. Es un modelo desechable cuyo único propósito es generar una superficie de decisión razonable sobre la cual calcular SHAP, permitiendo auditar transparencia incluso cuando el usuario todavía no tiene (o no quiere compartir) su modelo real.

**Métrica de concentración** (`SHAP_CONCENTRATION_THRESHOLD = 0.80`): si las 2 features más importantes concentran más del 80% de la importancia total, se marca como riesgo de transparencia — un modelo que depende casi enteramente de 1-2 variables es más frágil y menos explicable en la práctica (su comportamiento en producción depende excesivamente de la calidad de esas pocas señales) que uno con importancia distribuida.

---

## 7. Clasificación de riesgo

**Archivo**: `ethical_audit/common/risk_classification.py`. **Función única**: `classify_risk_level(metric_value, reference_threshold, *, higher_is_worse=True)`.

Se centraliza en **una sola función**, usada (directa o indirectamente, como en el caso logarítmico de Disparate Impact) por los 4 agentes, para garantizar que las 4 dimensiones éticas —que miden cosas completamente distintas (una razón de probabilidades, una tasa de exposición de PII, un porcentaje de completitud, una concentración SHAP)— se clasifiquen bajo el **mismo criterio ordinal**, y que sus niveles de riesgo sean comparables entre sí. Esto es lo que permite que `consolidate_results_node` pueda tomar "el máximo entre 4 dimensiones heterogéneas" de forma coherente — sin esta centralización, "CRITICAL" podría significar cosas distintas según qué agente lo haya dicho.

El parámetro `higher_is_worse` resuelve la polaridad de cada métrica sin necesitar una función distinta por dimensión: `True` cuando el umbral es un **techo** (ej. sesgo, exposición de PII — superarlo es malo); `False` cuando el umbral es un **piso** (ej. completitud de datos — no alcanzarlo es malo).

**Regla explícita del proyecto**: esta función es la **única** fuente de verdad para `risk_level` en todo el sistema. Ningún LLM, en ningún punto del código (ni siquiera en la capa opcional de la sección 9), tiene permitido sobrescribir o recalcular un `risk_level` ya emitido por esta función.

---

## 8. Configuración centralizada

**Archivo**: `config/audit_config.py`. **Modelo**: `AuditConfig` (Pydantic), instancia singleton `DEFAULT_CONFIG`.

Antes de este módulo (ver historial de commits), tanto `main.py` como el antiguo script de QA (`test_pipeline.py`) tenían **cada uno su propio diccionario `DATASET_METADATA` hardcodeado**, duplicado y con riesgo de desincronizarse. `AuditConfig` centraliza:

- Rutas por defecto del dataset.
- Variables de mapeo de columnas (todo lo explicado en la sección de "cómo se separan los datos" — `sensitive_attribute`, `outcome_column`, `pii_text_columns`, etc.).
- Metadata de linaje.
- **Todos los umbrales numéricos** usados por los 4 pilares (regla EEOC 0.80/1.25, VIF 5.0 y 10.0, k-anonimidad 5, SHAP 0.80, Great Expectations 0.95, etc.) — documentados en un único lugar con sus valores reales, aunque cada tool sigue teniendo su propia constante de módulo por razones de acoplamiento mínimo (los umbrales en `config/` sirven como referencia auditable centralizada y como fuente para el script de benchmarking, no reemplazan las constantes locales de cada tool salvo que se decida cablearlas explícitamente).

`DEFAULT_CONFIG.to_dataset_metadata()` genera el dict exacto que consume `AuditState`/`build_audit_graph()`, de forma que `main.py` (CLI) ya no construye ese diccionario a mano.

---

## 9. La capa de LLM opcional

**Directorio**: `ethical_audit/llm/`. **Proveedor**: Google Gemini (`langchain-google-genai`, modelo `gemini-3.6-flash`).

### Por qué Gemini y no Anthropic/OpenAI

Decisión explícita del usuario: Gemini ofrece un nivel gratuito sin necesidad de tarjeta de crédito (a diferencia de la API de Anthropic, que es un servicio de pago por uso separado de una eventual suscripción a Claude.ai). El proyecto originalmente usó Anthropic y se migró completamente — es un cambio de **un solo punto de integración** (`ethical_audit/llm/client.py`) gracias a que toda la capa está aislada detrás de `get_llm()`/`is_llm_available()`.

### Dos patrones de degradación distintos, y por qué

1. **Silenciosa** (`generate_llm_narrative`, `generate_report_summary`): si no hay `GOOGLE_API_KEY` o la llamada falla, la función devuelve un valor de respaldo (`None`, o un resumen plantillado determinista) y **nunca lanza**. Se aplica a funciones que enriquecen un pipeline que **debe seguir funcionando sin LLM** — el resumen ejecutivo del chat, por ejemplo, tiene que aparecer sí o sí después de una auditoría, con o sin clave configurada.
2. **Explícita** (`ReportChatAgent.ask`, `ask_about_report`): si no hay clave, **lanza `RuntimeError`** con un mensaje accionable. Se aplica a funciones que el usuario invoca **a propósito** (preguntar algo en el chat) — aquí fingir que funcionó sería peor que fallar claramente.

### `_extract_text` — un bug real de compatibilidad, documentado como código

```python
def _extract_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [block.get("text", "") for block in content if isinstance(block, dict) and block.get("type") == "text"]
        if parts:
            return "".join(parts)
    return str(content)
```

Se descubrió en desarrollo que Gemini 3.x, vía `langchain-google-genai`, devuelve `AIMessage.content` como una **lista de bloques estructurados** (con metadata de firma/razonamiento interno en un campo `extras` que no es texto de respuesta) en vez de un string plano — un cambio de formato entre versiones de modelo que rompía silenciosamente el chat (mostraba el objeto crudo en vez del texto). Esta función normaliza ambos formatos y se usa en **todos** los puntos donde se lee la respuesta del LLM.

### `ask_about_report` — por qué existe además de `ReportChatAgent`

`ReportChatAgent` es una clase con estado (mantiene el historial de mensajes como atributo de instancia) — funciona bien en Streamlit, donde la instancia vive en `st.session_state` entre reruns. Pero una API HTTP (FastAPI) es **sin estado** por diseño: cada request es independiente, no hay una instancia de Python "viva" entre una petición y la siguiente. `ask_about_report(final_report, question, history)` es la versión *stateless* del mismo comportamiento: recibe el historial completo como parámetro (lista de `{"role", "content"}`, el formato estándar de frontends de chat) en cada llamada, reconstruye los mensajes de LangChain, y devuelve la respuesta — es el **frontend** (React) quien conserva el historial entre peticiones, no el backend.

---

## 10. Las tres interfaces

El mismo `final_report` (y el mismo motor determinista detrás) se expone de tres formas, todas construidas **encima** del núcleo sin tocarlo:

| Interfaz | Archivo(s) | Cuándo usarla |
|---|---|---|
| **CLI** | `main.py` → `ethical_audit/main.py::run_demo_audit()` | Scripting, CI, o correr la demo rápido sin ninguna UI. |
| **Streamlit** | `app.py` + `dashboard/` | Prototipo rápido, todo en un proceso Python, sin separar frontend/backend — bueno para iterar rápido pero con menos control fino de CSS/UX. |
| **FastAPI + React** | `backend/` + `frontend/` | Arquitectura "profesional" estándar (API JSON + SPA independiente), con control total de la interfaz visual — es la versión más cercana al mockup de referencia (colores exactos, tarjetas, píldoras) porque React da control CSS completo, algo que Streamlit no permite sin trucos de CSS inyectado. |

**Por qué existen las 3 y no se eliminó ninguna**: cada una se agregó de forma **aditiva** (nunca se borró la anterior), siguiendo el mismo principio de no-destrucción del resto del proyecto — permite comparar enfoques y tener respaldo si una falla.

**Diseño stateless del backend FastAPI**: a diferencia de Streamlit (que usa `st.session_state`, un estado de sesión persistente en el servidor), el backend FastAPI **no guarda el reporte de auditoría en el servidor** entre peticiones — el único estado server-side es un diccionario en memoria `{dataset_id: ruta_del_archivo}` para los CSVs subidos. El `final_report`, el historial de chat y los reportes de calidad viven **en el estado de React** (el navegador) y se reenvían al backend en cada petición que los necesita (ej. `/api/chat/report` recibe `final_report` completo en el body). Esta decisión evita construir una capa de sesión/base de datos que no aporta nada al alcance de un proyecto de tesis, y refleja el mismo modelo mental que tenía `st.session_state` en Streamlit, solo que ahora el "estado" vive explícitamente en el cliente en vez de en el servidor.

---

## 11. Por qué esta librería y no otra

| Necesidad | Librería elegida | Alternativa considerada / descartada | Por qué |
|---|---|---|---|
| Orquestación multi-agente con paralelismo y estado compartido | **LangGraph** | Un `for` secuencial a mano; Celery/Airflow | LangGraph da fan-out/fan-in y aislamiento de fallos como primitivas nativas del framework, sin construir infraestructura de coordinación desde cero; Celery/Airflow son para pipelines de datos batch/production, sobredimensionados para un grafo de 6 nodos en un solo proceso. |
| Modelado de datos tipado y validado | **Pydantic v2** | `dataclasses`, TypedDict | Pydantic valida en tiempo de ejecución (no solo en linting estático) y serializa a JSON nativamente — necesario porque el `final_report` cruza fronteras de proceso (HTTP) y de librería (LangGraph state). |
| Métricas de fairness | **Fairlearn** | AIF360 | Se identificó y corrigió un error real (Reweighing no existe en Fairlearn) — Fairlearn se mantuvo por su integración directa con scikit-learn y su API estable para `equalized_odds_difference`/`ThresholdOptimizer`/`CorrelationRemover`. |
| Multicolinealidad (VIF) | **statsmodels** | Cálculo manual con `numpy.linalg` | `variance_inflation_factor` ya maneja la construcción de la matriz de diseño y es el estándar de facto en el ecosistema de estadística de Python. |
| Detección de PII | **Presidio + spaCy** | Expresiones regulares a mano | Regex detecta patrones fijos (email, teléfono) pero no nombres de persona en contexto libre — Presidio combina reconocedores de patrón con NER (spaCy) para eso. |
| Contratos de calidad de datos | **Great Expectations** | Validación manual con pandas | GE es el estándar de la industria para *data contracts* versionables y legibles, no solo un script de validación imperativo. |
| Explicabilidad de modelos | **SHAP (TreeExplainer)** | LIME | SHAP tiene fundamento teórico más sólido (valores de Shapley, teoría de juegos cooperativos) y `TreeExplainer` es exacto y rápido para modelos de árboles, mientras que LIME es una aproximación local menos estable entre ejecuciones. |
| LLM opcional | **Google Gemini** (`langchain-google-genai`) | Anthropic Claude, OpenAI | Nivel gratuito real sin tarjeta de crédito — la única razón fue de costo/accesibilidad, no técnica; el resto del sistema es agnóstico al proveedor gracias al aislamiento en `ethical_audit/llm/client.py`. |
| Dashboard rápido | **Streamlit** | Flask + HTML a mano | Cero JS/HTML necesario, componentes de chat nativos (`st.chat_message`) — ideal para iterar rápido en Python puro. |
| API + SPA "profesional" | **FastAPI + React (Vite)** | Django, Streamlit como único frontend | FastAPI es async-first y genera OpenAPI/Swagger automáticamente (usado para verificar el contrato real durante el desarrollo); React da control total de CSS que Streamlit no ofrece sin CSS inyectado como parche. |

---

## 12. Pruebas

`tests/` — pytest, un archivo por pilar (`test_fairness.py`, `test_privacy.py`, `test_accountability_tools.py`, `test_transparency.py`), más `test_graph_integration.py` (end-to-end del grafo completo), `test_data_cleaning_advisor.py` (Nivel 1), `test_llm_narrative.py`/`test_llm_chat.py` (capa LLM, **con mocks** — nunca llaman a la API real de Gemini, para no generar costo ni depender de red en CI) y `test_evaluate_metrics.py` (helpers del script de benchmarking).

**Patrón consistente en todo el proyecto**: `pytest.importorskip("great_expectations")` y chequeos de disponibilidad del modelo de spaCy (`spacy.util.is_package(...)`) — los tests se saltan explícitamente (no fallan) cuando una dependencia pesada/opcional no está instalada en el entorno, en vez de forzar que todo el entorno de CI tenga todo instalado.

`scripts/evaluate_metrics.py` calcula, sobre datasets sintéticos con riesgo ético **conocido de antemano** (inyectado deliberadamente y documentado su diseño en comentarios), 4 métricas para el documento de tesis:
- **ICA** (Índice de Coincidencia de Auditoría): accuracy del sistema contra el riesgo esperado, en una bucketización binaria {riesgo detectado (HIGH/CRITICAL) vs. sin riesgo relevante (LOW/MEDIUM)} — una decisión de modelado explícita y documentada, porque los 4 niveles ordinales no se prestan a una métrica de "coincidencia exacta" sin perder granularidad de forma poco defendible.
- **TCD** (Tasa de Cobertura de Dimensiones): proporción de las 4 dimensiones que completan sin terminar en `error_log`.
- **Latencia**: tiempo real de pared (`time.perf_counter`) por auditoría completa.
- **Precisión/Recall/F1**: sobre la misma bucketización binaria, vía `sklearn.metrics`.
