# Borrador de capítulos de la tesis

**Cómo usarlo.** Es un punto de partida para reescribir con tu voz, no texto final. Sale solo de lo que ya está documentado en el repositorio y en tus notas, y de fuentes leídas. Marcas:
- **[VERIFICAR]**: una afirmación o cita cuyo respaldo no está completo; no la dejes sin comprobar.
- **[COMPLETAR]**: falta un resultado, una lectura o una decisión del director.
- Las citas van como (Autor, año); el estilo de citación final lo decide el director.

**No incluye** resultados de la ablación, conclusiones ni nada que dependa de la respuesta del director.

---

## 1. Presentación del trabajo de grado

### 1.1 Planteamiento del problema o situación abordada

Los sistemas de inteligencia artificial aprenden de datos, y los riesgos éticos de esos sistemas nacen con frecuencia en los datos de entrenamiento: su calidad, su integridad y lo que registran sobre el mundo. [VERIFICAR: la propuesta apoya este punto en UNESCO (2021), que señala que los sesgos de los datos pueden causar discriminación estructural; confirmar la referencia completa.] Cuando los datos reflejan desigualdades pasadas o miden de forma distinta a distintos grupos, el modelo puede reproducirlas sin que ninguna métrica posterior lo advierta, porque esas métricas se calculan contra los mismos datos (Suresh y Guttag, 2021).

La evaluación ética de los datos se ha hecho, en buena medida, de forma manual, subjetiva y difícil de repetir o escalar. [VERIFICAR: la propuesta apoya esto en Raji et al. (2020) sobre auditoría algorítmica interna; confirmar que el DOI y la afirmación coinciden.] A la vez, el marco normativo europeo exige tratar este problema desde el entrenamiento: el Reglamento (UE) 2024/1689 pide, para los sistemas de alto riesgo, examinar los datos en busca de posibles sesgos y adoptar medidas para detectarlos y corregirlos (art. 10, apartado 2, letras f y g).

Existen marcos que dicen **qué** debe evaluarse (NIST, 2023; IEEE, 2021; Hoyos, 2025), pero ejecutar esa evaluación sigue dependiendo de una revisión humana que no escala. Este trabajo aborda esa brecha: construye una herramienta que **ejecuta**, sobre un dataset concreto y antes de entrenar un modelo, la evaluación que un marco ya existente describe, y que dice con claridad qué pudo y qué no pudo evaluar. No propone un marco ético nuevo.

La pregunta que orienta el trabajo es si una arquitectura multiagente (Agentic AI) —con una capa que razona sobre el contexto del problema, verificadores que miden con los datos y una capa que consolida el dictamen— puede dar una evaluación ética de datos **trazable**: en la que cada conclusión indique su fuente, sus límites y qué decisión corresponde a una persona.

### 1.2 Objetivo general
**[COPIAR LITERAL de la propuesta aprobada.]**

### 1.3 Objetivos específicos
**[COPIAR LITERAL los cuatro de la propuesta aprobada.]** En el capítulo 3 cada objetivo tiene su sección (3.1 a 3.4).

### 1.4 Metodología

El trabajo se desarrolló en las cinco fases de la propuesta, con las precisiones siguientes.

**Fase 1 — Arquitectura y ontología.** Se definieron tres capas y un orquestador raíz sobre un grafo de estado compartido, los roles de cada agente y los contratos de comunicación entre ellos (sección 3.1).

**Fase 2 — Protocolos de razonamiento y criterios.** Se fijó, para cada agente, cómo decide y con qué criterio; cada umbral y cada criterio lleva registrada su fuente y su grado de respaldo (leída, convención, criterio de la autora, sin leer) (sección 3.2).

**Fase 3 — Desarrollo técnico e integración.** Implementación en Python con LangGraph para el grafo, un modelo de lenguaje con recuperación de normas (RAG) en la primera capa y código determinista para todo cálculo; control de versiones con git (sección 3.3).

**Fase 4 — Visualización y reportes.** Una interfaz web y un informe que presentan el dictamen y las métricas ICA, TCD y latencia, junto con los límites de cada hallazgo (sección 3.4).

**Fase 5 — Prueba de concepto.** La propuesta prevé comparar el sistema con una auditoría manual de control. **No se hizo una auditoría manual propia.** Como estándar de comparación se usaron auditorías ya publicadas (ProPublica, Bickel et al., Le Quy et al., Fabris et al., Obermeyer et al.), por dos razones: están fundamentadas en la literatura y no dependen del criterio de la autora. Por eso lo que se evaluó es si el sistema **reproduce lo que esos auditores publicaron**, no si encuentra riesgos que ellos no vieron. Los criterios de aceptación se escribieron antes de ejecutar; los que fallaron se reportaron sin ajustar umbrales, con enmiendas fechadas que dejan visibles los criterios originales.

**Desviaciones respecto de la propuesta** [COMPLETAR con lo que acuerde el director]:
1. El alcance: dos dimensiones núcleo (sesgos y privacidad) con validación, y dos (explicabilidad y gobernanza) como módulos opcionales de alcance limitado, sin validación publicada.
2. La comparación con una auditoría manual no se hizo (ver arriba).
3. El ICA es provisional: mide la coincidencia entre capas, no el acierto frente a una validación experta.
4. El flujo del grafo es fijo; no hay planificación dinámica en sentido fuerte.

---

## 2. Revisión de literatura

### 2.1 Fuentes de sesgo en los datos

Suresh y Guttag (2021) proponen un marco de las fuentes de daño a lo largo del ciclo de vida del aprendizaje automático. Tres de ellas son centrales aquí. El **sesgo histórico** «surge incluso si los datos están perfectamente medidos y muestreados, si el mundo tal como es o fue lleva a un modelo que produce resultados dañinos» (§3.1). El **sesgo de medición** aparece cuando una característica o etiqueta es un *proxy* —una medición concreta— elegido para aproximar un *constructo* que no está codificado ni es observable directamente; los proxies son problemáticos cuando reflejan mal el constructo objetivo o se generan de forma distinta entre grupos (§3.3). El **sesgo de representación o de muestreo** se da cuando los datos disponibles proceden de una muestra no representativa (§3.2). Los propios autores advierten que sus categorías no son mutuamente excluyentes, lo que respalda tratar los sesgos como etiquetas independientes y no como una clasificación única. [VERIFICAR: el artículo tiene versiones con 6 y 7 categorías; citar una sola y decir cuál.]

Mehrabi et al. (2021), en su revisión de sesgo y equidad, recogen las mismas ideas con ejemplos: el sesgo histórico llega a los datos incluso con un muestreo perfecto; el caso COMPAS usó arrestos previos como *proxy* del nivel de «peligrosidad»; y la paradoja de Simpson explica que una asociación observada en datos agregados puede desaparecer o invertirse al desagregarlos, con el caso de admisiones de Berkeley como ejemplo.

Para el **sesgo de selección**, Lakkaraju et al. (2017) describen el problema de las *etiquetas selectivas*: los resultados observados son consecuencia de las decisiones previas de quienes decidieron, de modo que las instancias con resultado conocido no son una muestra aleatoria de la población. [VERIFICAR: la nota de lectura indica que se leyeron el resumen y la sección 3; confirmar si se leyó completo.]

**Sobre el nombre «sesgo de encuadre».** En este trabajo el tipo FRAMING se define como «la variable registrada (Y) mide un sustituto que no equivale a lo que realmente se quiere decidir (Y\*)». Esta definición operativa es **formulación propia** y corresponde, en la literatura leída, al sesgo de medición de Suresh y Guttag (§3.3). No debe atribuirse a Selbst et al. (2019): su *framing trap* es otra cosa, el fallo de modelar todo el sistema sobre el que se aplicará un criterio social como la equidad. Selbst et al. pueden citarse como contexto del enfoque sociotécnico, no como definición. [COMPLETAR: decidir con el director si se renombra a «sesgo de medición (proxy de un constructo)», como recomienda la nota 07 de Obsidian.]

### 2.2 Casos de referencia

La evaluación se apoya en casos que otros autores analizaron: **COMPAS** (ProPublica, 2016; la lectura crítica de los datos en Fabris et al., 2022, §4.2); **Berkeley 1973** (Bickel, Hammel y O'Connell, 1975), donde una brecha agregada en las admisiones se explica por el departamento; **Adult** (UCI), con un umbral de ingresos arbitrario que Fabris et al. (2022) y Ding et al. (2021) señalan; **German Credit**; y **Obermeyer et al. (2019)**, donde el gasto en salud actúa como sustituto de la necesidad de atención. [VERIFICAR: Obermeyer y Northpointe se leyeron solo en parte; Ding et al. (2021) se conoce por un resumen.]

### 2.3 Marcos normativos y técnicos

**Reglamento (UE) 2024/1689.** El Anexo III enumera las áreas de alto riesgo (empleo, solvencia, educación, justicia, entre otras); el artículo 6, apartado 3, establece que un sistema del Anexo III es siempre de alto riesgo si elabora perfiles de personas físicas; el artículo 5 prohíbe ciertas prácticas, como la puntuación ciudadana; y el artículo 10 regula la gobernanza de los datos, incluido el tratamiento excepcional de categorías especiales de datos «en la medida en que sea estrictamente necesario» para detectar y corregir sesgos, bajo las condiciones del apartado 5 (letras a a f). El texto completo del apartado 5 está leído; **los artículos 9 a 14 no se han leído completos** [COMPLETAR si se citan].

**NIST AI RMF 1.0 (NIST AI 100-1).** Organiza la gestión del riesgo en cuatro funciones: Govern, Map, Measure y Manage. La carátula del documento es de **enero de 2023** (la propuesta lo cita como 2024: corregir).

**IEEE Std 7000-2021.** Modelo de proceso para abordar preocupaciones éticas durante el diseño de sistemas, con cinco procesos: ConOps y exploración del contexto; elicitación y priorización de valores; requisitos éticos; diseño basado en riesgo ético; y gestión de la transparencia. Respalda que se describa el uso, las partes interesadas y la trazabilidad antes de medir. No trata el sesgo estadístico. Es una norma con licencia.

**ISO/IEC TR 24027:2021.** Solo se dispuso de una **vista previa** (12 páginas) del informe técnico; por eso solo se afirma lo visible: que un modelo puede aprender o amplificar sesgo presente en datos preexistentes, y la clasificación de fuentes de sesgo (cognitivas humanas, de datos y de decisiones de ingeniería). El contenido de las cláusulas 6.2 a 8 no estuvo disponible.

### 2.4 El marco de Hoyos (2025)

Hoyos Gómez (2025) es un trabajo de grado de la Universidad Nacional de Colombia (Manizales), una revisión sistemática de literatura (Web of Science; 45 artículos recopilados, 13 analizados) sobre evaluación ética y criterios de selección para la gestión de datos en proyectos de IA en educación. Su marco tiene **cuatro dimensiones**: (1) detección y mitigación de sesgos, (2) explicabilidad de la IA (XAI), (3) privacidad diferencial y anonimización, y (4) gobernanza y gestión de riesgos de IA; los principios que menciona su resumen son equidad, transparencia, rendición de cuentas y privacidad. Este proyecto toma las dimensiones (1) y (3) como núcleo y las (2) y (4) como módulos opcionales de alcance limitado, y trabaja con 17 criterios de ese marco. Hoyos (2025) sustenta la dimensión «sesgos» en general; **no nombra** los tres tipos de sesgo de la sección 2.1.

**[VERIFICAR con el director: la propuesta cita a Hoyos con otro título y con otras dimensiones («equidad, transparencia, responsabilidad y privacidad») que las que figuran en el documento disponible. Aclarar si son documentos distintos y citar con exactitud.]**

### 2.5 Privacidad y reidentificación

El **k-anonimato** exige que cada registro sea indistinguible de al menos k−1 otros respecto de un conjunto de cuasi-identificadores; el conjunto de registros que comparten esos valores es una *clase de equivalencia*, y k es el tamaño de la más pequeña. Las definiciones de k-anonimato, de clases de equivalencia, de l-diversidad y de t-closeness siguen el NIST SP 800-188 (2023). Según El Emam y Dankar (2008), un valor mínimo de k = 3 se sugiere con frecuencia y una recomendación habitual en la práctica es asegurar al menos cinco observaciones similares (k = 5), con riesgo máximo de reidentificación 1/k. NIST SP 800-188 señala que **el umbral de riesgo lo determina quien custodia los datos**, y que conviene elegir el más conservador compatible con los objetivos de utilidad; por eso el sistema usa k = 5 por defecto y permite declarar otro. [VERIFICAR: Sweeney (2002), origen del k-anonimato, **no está leído**; no usarlo como respaldo hasta leerlo.]

**Tensión entre privacidad y equidad.** Auditar equidad requiere atributos sensibles, que la minimización de datos desaconseja conservar. Veale y Binns (2017) plantean este conflicto; el artículo 10, apartado 5, del Reglamento ofrece una vía regulada. [VERIFICAR: Veale y Binns se leyeron solo en parte (resumen e introducción); Andrus et al. (2021) no se leyó.]

### 2.6 Métricas de equidad y umbrales

Las definiciones de equidad usadas siguen a Mehrabi et al. (2021): la **paridad demográfica** (definición 3), la **paridad estadística condicional** con «factores legítimos» (definición 10, que atribuyen a Corbett-Davies et al., 2017), la igualdad de oportunidades (definición 2) y las probabilidades igualadas (definición 1). [VERIFICAR: Corbett-Davies et al. y Dwork et al. se conocen solo por cómo los cita Mehrabi.]

El umbral de 0,8 sobre la razón de tasas procede de la **regla de los cuatro quintos** (29 CFR 1607.4(D), norma de empleo de EE. UU.). Feldman et al. (2015) adoptan una generalización de esa regla para datos de aprendizaje automático y aclaran que el impacto dispar, en sí mismo, no es ilegal. Aplicarla a otros usos es una extensión de este trabajo. Chouldechova (2017) muestra que, cuando las prevalencias difieren entre grupos, un clasificador con igual valor predictivo no puede tener tasas de error iguales, lo que justifica el aviso que acompaña a la comparación de errores.

Para la inferencia estadística se sigue a Kim (2017): la aproximación chi-cuadrado es válida si no más del 20 % de las celdas tiene frecuencia esperada menor que 5 y ninguna menor que 1, se usa la prueba exacta en caso contrario, la comparación por pares tras un chi-cuadrado global se corrige con Bonferroni, y la V de Cramér se interpreta con las referencias 0,10, 0,30 y 0,50. Wasserstein y Lazar (2016) advierten que las conclusiones no deben basarse solo en que un valor p supere un umbral; por eso el veredicto exige además la razón de tasas, y se muestran intervalos y tamaños.

**Varios umbrales son convención o criterio de la autora** (nueve, sin fuente); su efecto se estudió con un análisis de sensibilidad (sección 3.5). Rubin (1976), Heckman, Firth, Krinsky–Robb, Katz y Cohen (1988) se usan como método pero **no se han leído**: marcarlas así o leerlas antes de citarlas.

### 2.7 Documentación de datasets

Gebru et al. (2021) proponen los *datasheets for datasets*, un cuestionario para documentar la motivación, la composición, la recolección y los usos de un conjunto de datos. El sistema genera un datasheet descargable y mide qué tan completa está la documentación declarada.

### 2.8 Agentic AI y sistemas multiagente

[COMPLETAR. Esta sección no se puede escribir con respaldo hoy: la fuente que cita la propuesta no coincide con el artículo real. La nota 07 de Obsidian indica que el artículo que sustenta la idea es Sapkota, Roumeliotis y Karkee (2025), «AI Agents vs. Agentic AI: A Conceptual Taxonomy, Applications and Challenges», arXiv:2505.10468, **que no se ha leído en este proyecto**. Hay que leerlo, y la documentación de LangGraph y la literatura de Chain-of-Thought si se mencionan. Preguntar al director cómo se materializa en el sistema lo que la propuesta llama Chain-of-Thought.]

---

## 3. Desarrollo (borrador de 3.1 a 3.4; la evaluación, 3.5, depende de la ablación)

### 3.1 Arquitectura y ontología de comunicación (objetivo específico 1)

El sistema se organiza en tres capas y un orquestador raíz, sobre un grafo de estado compartido (LangGraph) en el que cada nodo lee y escribe un estado único. La **Capa 1** recibe lo que declara quien audita (uso, objetivo Y\*, columna Y, atributo protegido) y, con recuperación de normas y un modelo de lenguaje, clasifica el uso frente al Anexo III del Reglamento y plantea, para cada tipo de sesgo, una hipótesis con evidencia textual literal y citas validadas. La **Capa 2** reúne verificadores deterministas que miden con los datos: cuatro comprobaciones de sesgos (disparidad, disparidad condicionada, faltantes y disparidad de errores), dos de privacidad (reidentificación y minimización) y un evaluador cuantitativo que ejecuta el plan de pruebas de la Capa 1. Dos **módulos opcionales** —explicabilidad y gobernanza— se pueden conectar o desconectar. El **orquestador raíz** reúne lo que dicen las dimensiones, calcula la cobertura por criterios de Hoyos y aplica una regla de coordinación entre privacidad y sesgos. La **Capa 3** emite el dictamen, las métricas y el informe.

Todo número lo calcula código determinista; el modelo de lenguaje interviene en la Capa 1 y en el agente conversacional. La ontología de comunicación se concreta en un contrato por capa: cada hallazgo tiene agente, dimensión, estado (respaldado, no respaldado o no concluyente), resumen, mediciones, umbrales, límites y procedencia. [Figuras: `documentacion/diagramas/fig1` a `fig4`.]

### 3.2 Protocolos de razonamiento y criterios técnicos (objetivo específico 2)

La Capa 1 razona sobre el texto declarado, sin mirar las filas, y debe sustentar cada hipótesis con una cita literal de lo declarado y con pasajes normativos; las citas se validan contra los fragmentos que se le entregaron, y una cita que no existe se descarta y se informa. Los verificadores de la Capa 2 aplican las pruebas de la sección 2.6 y devuelven «no concluyente», con el motivo, cuando faltan datos o declaraciones; el sistema no elige por cuenta propia columnas, grupos ni valores favorables. El **consolidador** contrasta, para cada tipo de sesgo, la sospecha de la Capa 1 con lo medido y asigna un veredicto. La **regla del orquestador raíz** se apoya en el artículo 10, apartado 5, del Reglamento y en Veale y Binns (2017) y se aplica por analogía, porque el artículo obliga a proveedores de sistemas de alto riesgo y aquí se audita un dataset. La definición de cada resultado es explícita: *respaldado* significa que se observa la brecha o el riesgo, *no respaldado* que no se observa, y *no concluyente* que faltan datos.

### 3.3 Núcleo de ejecución y orquestación (objetivo específico 3)

El grafo ejecuta en paralelo las comprobaciones de sesgos, la privacidad, el evaluador cuantitativo y el módulo de explicabilidad; las ramas confluyen en el módulo de gobernanza, luego en el orquestador raíz y por último en la Capa 3. Un decorador aísla los fallos: si un nodo falla, se registra el error y el grafo continúa. Si el modelo de lenguaje no responde, la Capa 1 cae a reglas deterministas y los verificadores corren igual; el sistema lo dice. Otras decisiones: un interruptor de módulos opcionales; la configuración centralizada en un único módulo; una caché opcional de respuestas del modelo, para repetir corridas sin gastar cuota; un umbral k de privacidad declarable por quien custodia los datos; y un cronómetro por nodo que separa el tiempo del modelo del de los verificadores. La Capa 1 usa **dos bases de conocimiento** sobre las mismas fuentes con troceo distinto (844 pasajes para las reglas y 2 225 fragmentos para el agente con modelo). **Límites:** no hay planificación dinámica en sentido fuerte; el estado del dictamen no se calcula con los hallazgos de los verificadores (los contrasta y señala discrepancias); y la Capa 1 y la Capa 3 son de otra autoría [COMPLETAR: declarar quién hizo qué].

### 3.4 Visualización, reportes e indicadores (objetivo específico 4)

La interfaz web (FastAPI y React) guía la declaración del contexto, muestra antes de ejecutar qué se puede evaluar con lo declarado y qué falta, y presenta el informe: categoría de riesgo, un bloque por sesgo con la sospecha de la Capa 1 frente a lo medido, privacidad, coordinación entre dimensiones, módulos opcionales, tiempos por nodo, dictamen y métricas, con el datasheet y el informe completo descargables. Las métricas son tres. El **ICA** (índice de coincidencia de auditoría) es hoy provisional: pruebas reprobadas que la Capa 1 había previsto sobre el total de reprobadas; no es el acierto frente a una validación experta, que no existe. El **TCD** (tasa de cobertura de dimensiones) cuenta dimensiones realmente evaluadas sobre cuatro, con un máximo de 50 % en este alcance; el dictamen añade una segunda lectura por criterios de Hoyos [COMPLETAR: cuál adopta el director]. La **latencia** es el tiempo total de la auditoría y está dominada por las llamadas al modelo; no se midió una auditoría manual, por lo que no se puede afirmar eficiencia frente a procesos manuales.

---

## Antes de entregar: correcciones a la propuesta y a la bibliografía

Estas diferencias entre la propuesta y las fuentes reales están en la nota 07 de Obsidian y conviene resolverlas con el director **antes** de armar la bibliografía.

| Referencia en la propuesta | Problema | Qué hacer |
|---|---|---|
| Hoyos (2025) | Título y dimensiones distintos a los del documento disponible | Aclarar si son documentos distintos; citar con exactitud |
| Sapkota, Thapa y Paudel (2025), *Int. J. Intell. Syst. Appl. Eng.* | No se encontró con esos datos | Probable: Sapkota, Roumeliotis y Karkee (2025), arXiv:2505.10468; **leerlo** y corregir autores y título |
| Mökander et al. (2023), *Nature Machine Intelligence* | No se encontró en esa revista | Probable: Mökander y Floridi (2023), *AI and Ethics* 3, 451–468, DOI 10.1007/s43681-022-00171-7; verificar que la afirmación atribuida coincida |
| Cheng, Zhang y Xu (2024) | No se pudo localizar | No citar hasta encontrarla; si no existe, retirarla |
| NIST (2024), *AI RMF 1.0* | La carátula dice enero de 2023 | Corregir el año |
| IEEE (2021), 7000-2021 | Título oficial distinto | Usar «IEEE Standard Model Process for Addressing Ethical Concerns during System Design» |
| Raji et al. (2020); Mitchell (2019) | Verificar DOI y editorial | Comprobar |

> Una búsqueda que no encuentra una referencia **no prueba** que no exista: comprobar con DOI, Google Scholar o la página de la revista.
