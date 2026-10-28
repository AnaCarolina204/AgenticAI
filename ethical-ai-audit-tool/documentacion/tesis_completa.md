# Implementación de una herramienta de software utilizando Agentic AI para la evaluación ética de datos en proyectos de Inteligencia Artificial

**Ana Carolina Henao Villota**

**Director propuesto:** Jheimer Julián Sepúlveda López

Universidad Nacional de Colombia, sede Manizales
Facultad de Administración · Departamento de Informática y Computación
Programa curricular: Administración de Sistemas Informáticos
Modalidad: Trabajos investigativos, proyecto final (Acuerdo 006 de 2022 del Consejo de Facultad de Administración)

Manizales, 2026

[PENDIENTE: confirmar con el director el grupo de investigación y el texto exacto de la portada que pide la plantilla.]

---

## Resumen

La evaluación ética de los datos de entrenamiento suele hacerse de forma manual y subjetiva, y es difícil de repetir y de escalar. Este trabajo implementa una herramienta de software basada en Agentic AI, un grafo multiagente en LangGraph con tres capas y un orquestador raíz, que evalúa un conjunto de datos tabular antes de entrenar un modelo. Evalúa dos dimensiones del marco de Hoyos (2025), la detección de sesgos y la privacidad, y, como módulos opcionales de alcance limitado, la explicabilidad, la gobernanza, la mitigación y tres módulos más de privacidad. Una primera capa con modelo de lenguaje y recuperación de normas clasifica el uso frente al Reglamento (UE) 2024/1689 y plantea hipótesis de sesgo; verificadores deterministas las contrastan con los datos; y una tercera capa emite un dictamen con tres métricas. La evaluación se hizo contra auditorías publicadas, no contra una auditoría manual. Los verificadores de disparidad reproducen las cifras de COMPAS, Berkeley y cinco conjuntos de Le Quy et al. (43 de 45 criterios, con los fallos reportados sin ajustar umbrales). Una ablación exploratoria de cinco casos muestra que el modelo recupera los seis sesgos documentados frente a uno que recuperan las reglas, sin casos negativos con los que medir falsos positivos. El sistema corre de punta a punta en 22 a 28 segundos. No se evaluó la eficiencia frente a una auditoría manual, el índice de coincidencia es provisional y la mitigación solo propone una reponderación sin medir su efecto en un modelo.

**Palabras clave:** Agentic AI, evaluación ética de datos, sesgos algorítmicos, privacidad de datos, sistemas multiagente, auditoría de IA, Reglamento de IA de la Unión Europea.

## Abstract

The ethical assessment of training data is usually manual, subjective and hard to repeat or scale. This work implements a software tool based on Agentic AI, a multi-agent graph built with LangGraph with three layers and a root orchestrator, that assesses a tabular dataset before a model is trained. It evaluates two dimensions of the framework of Hoyos (2025), bias detection and privacy, and, as optional modules of limited scope, explainability, governance, mitigation and three further privacy modules. A first layer, using a language model and retrieval of norms, classifies the use case under Regulation (EU) 2024/1689 and raises bias hypotheses; deterministic verifiers test them against the data; and a third layer issues a verdict with three metrics. The evaluation was carried out against published audits, not against a manual audit. The disparity verifiers reproduce the figures of COMPAS, Berkeley and five datasets from Le Quy et al. (43 of 45 criteria, with failures reported without adjusting thresholds). An exploratory ablation with five cases shows that the language model recovers all six documented biases, against one recovered by rules alone, with no negative cases to measure false positives. The system runs end to end in 22 to 28 seconds. Efficiency against a manual audit was not evaluated, the audit coincidence index is provisional, and the mitigation module only proposes a reweighing without measuring its effect on a model.

**Keywords:** Agentic AI, ethical data assessment, algorithmic bias, data privacy, multi-agent systems, AI auditing, EU AI Act.

---

## Lista de abreviaturas

| Sigla | Significado |
|---|---|
| ICA | Índice de Coincidencia de Auditoría |
| TCD | Tasa de Cobertura de Dimensiones |
| DIR | *Disparate Impact Ratio*, razón de impacto dispar (razón entre la tasa favorable de un grupo y la del grupo de referencia) |
| SPD | *Statistical Parity Difference*, diferencia de paridad estadística |
| TPR, FPR | Tasas de verdaderos y de falsos positivos |
| XAI | *Explainable AI*, explicabilidad de la IA |
| RAG | *Retrieval-Augmented Generation*, generación aumentada por recuperación |
| LLM | *Large Language Model*, modelo de lenguaje de gran escala |
| SDLC | *Software Development Life Cycle*, ciclo de vida de desarrollo de software |
| EU AI Act | Reglamento (UE) 2024/1689 sobre inteligencia artificial |
| k-anonimato | Propiedad de un conjunto de datos en la que cada registro es indistinguible de al menos k−1 otros respecto de un conjunto de cuasi-identificadores |
| Y, Y\* | Y es la variable que el dataset registra; Y\* es lo que realmente se quiere decidir |

---

## Introducción

Los sistemas de inteligencia artificial aprenden de datos, y buena parte de los riesgos éticos de esos sistemas nace antes del entrenamiento: en lo que los datos registran, en lo que omiten y en cómo lo miden para cada grupo de personas. Cuando un modelo aprende de datos que reflejan desigualdades pasadas, puede reproducirlas sin que ninguna métrica posterior lo advierta, porque esas métricas se calculan contra los mismos datos. Existen marcos que dicen qué debería evaluarse en esos datos, pero ejecutar la evaluación sigue dependiendo de una revisión humana que no escala ni se repite fácilmente.

Este trabajo construye una herramienta de software que ejecuta esa evaluación. Parte de un marco ya existente, el de Hoyos (2025), y no propone uno nuevo. Recibe un conjunto de datos tabular y las declaraciones de la persona que audita (qué se quiere decidir, qué columna lo registra, qué atributo es protegido), y devuelve indicios medidos con los datos, un dictamen, tres métricas y una ficha del conjunto. La herramienta se organiza como un sistema multiagente (Agentic AI): una capa que razona sobre el contexto del problema con apoyo de un modelo de lenguaje y de normas publicadas, una capa de verificadores que miden con los datos, y una capa que consolida el dictamen. Un principio atraviesa todo el diseño: el modelo de lenguaje propone y redacta, y el código calcula y valida; ningún número lo produce el modelo.

El trabajo declara con la misma claridad lo que hace y lo que no hace. Evalúa con validación dos dimensiones del marco de Hoyos, sesgos y privacidad, y ofrece otras seis piezas (explicabilidad, gobernanza, mitigación y tres de privacidad) como módulos opcionales de alcance limitado y sin validación publicada. La comparación con una auditoría manual que prevé la propuesta no se realizó; en su lugar, el sistema se contrastó con auditorías ya publicadas. Cuando un resultado no se puede afirmar, el documento lo dice y explica por qué.

El documento se organiza así. El capítulo 1 presenta el problema, los objetivos, la metodología con lo propuesto y lo realizado en cada fase, las desviaciones respecto de la propuesta y los resultados esperados. El capítulo 2 revisa la literatura que fundamenta cada decisión. El capítulo 3 describe el desarrollo, un objetivo específico por sección (3.1 a 3.4), y la evaluación de la prueba de concepto (3.5). El capítulo 4 recoge las conclusiones y el trabajo futuro. Los anexos remiten a los documentos y al código que permiten reproducir los resultados.

---

# 1. Presentación del trabajo de grado

Este capítulo toma los elementos de la propuesta de trabajo de grado (formato de registro del 6 de mayo de 2026): el problema, los objetivos y la metodología. Donde el trabajo realizado difiere de la propuesta, la sección 1.4 lo dice y señala la página de la propuesta.

## 1.1 Planteamiento del problema o situación abordada

El rápido avance de la inteligencia artificial en múltiples sectores sociales y culturales la ha convertido en una herramienta para la toma de decisiones y la automatización de procesos complejos. Esa adopción ha dejado en evidencia riesgos éticos críticos, causados en buena medida por la falta de calidad e integridad de los datos con que se entrenan los modelos. Como señala la UNESCO (2021), los sesgos inherentes a los conjuntos de datos pueden causar discriminaciones estructurales y vulnerar derechos fundamentales, lo que exige mecanismos de supervisión técnica más robustos en la fase de preparación de los datos. [VERIFICAR: la propuesta apoya este punto en UNESCO (2021); confirmar la cita completa y el pasaje.] Cuando los datos reflejan desigualdades pasadas o miden de forma distinta a distintos grupos, el modelo puede reproducirlas sin que ninguna métrica posterior lo advierta, porque esas métricas se calculan contra los mismos datos (Suresh y Guttag, 2021).

En la administración de sistemas informáticos, la gobernanza de datos es el pilar para asegurar que los modelos sean confiables y transparentes. Sin embargo, la evaluación ética de los datos ha sido tradicionalmente un proceso manual, subjetivo y difícil de escalar: Raji et al. (2020) señalan que la supervisión interna suele ser reactiva y carecer de estructuras que faciliten la rendición de cuentas. [VERIFICAR: la propuesta cita a Raji et al. (2020) con título y autores incompletos; confirmar la cita y que el pasaje coincida.] A la vez, el marco normativo europeo exige tratar el problema desde el entrenamiento: el Reglamento (UE) 2024/1689 pide, para los sistemas de alto riesgo, examinar los datos en busca de posibles sesgos y adoptar medidas adecuadas para detectarlos, prevenirlos y mitigarlos (art. 10, apartado 2, letras f y g).

Ante este escenario surge la inteligencia artificial basada en agentes (Agentic AI), que se distingue por componerse de varios agentes especializados que coordinan sus tareas, las descomponen de forma dinámica y actúan con autonomía coordinada dentro de un flujo de trabajo común (Sapkota et al., 2026). La propuesta plantea que este paradigma permitiría que el análisis ético sea un proceso dinámico y no una simple lista de chequeo, y que la auditoría ética se integre como un proceso automatizado, continuo y escalable dentro del ciclo de vida del desarrollo de software.

El proyecto propone una herramienta de software que automatiza la auditoría ética de los datos de entrenamiento mediante una arquitectura basada en Agentic AI, con módulos de razonamiento especializado bajo un marco de gobernanza técnica. La propuesta lo enuncia en cuatro dimensiones (equidad, transparencia, responsabilidad y privacidad) definidas a partir de Hoyos (2025); la sección 1.4 explica cuáles se implementaron y con qué alcance. No propone un marco ético nuevo: resuelve la carencia de herramientas de implementación para uno ya existente. Los marcos (NIST, 2023; IEEE, 2021; Hoyos, 2025) dicen **qué** debe evaluarse; este trabajo construye la infraestructura para que esa evaluación se **ejecute** sobre un conjunto de datos concreto y antes de entrenar un modelo.

La importancia del trabajo está en cerrar la brecha entre los principios éticos y su implementación técnica en la administración de sistemas informáticos, y en dotar al profesional de herramientas que operacionalicen conceptos abstractos en métricas técnicas verificables. Lo que el trabajo evalúa es si la herramienta es **trazable** (cada conclusión indica su fuente, sus límites y qué decisión corresponde a una persona) y si reproduce lo que auditorías ya publicadas encontraron. No evalúa si es más eficiente que una auditoría manual, comparación que la propuesta sugiere y que no se hizo (sección 1.4).

La pregunta que orienta el trabajo es si una arquitectura multiagente (Agentic AI), con una capa que razona sobre el contexto del problema, verificadores que miden con los datos y una capa que consolida el dictamen, puede dar una evaluación ética de datos trazable.

## 1.2 Objetivo general

Implementación de una herramienta de software utilizando Agentic AI para la evaluación ética de datos en proyectos de Inteligencia Artificial.

## 1.3 Objetivos específicos

1. Definir la arquitectura del sistema basado en un modelo de Agentic AI, estableciendo los roles funcionales del sistema y la ontología de comunicación interna, fundamentado en las dimensiones éticas de equidad, transparencia, responsabilidad y privacidad.
2. Diseñar los protocolos de razonamiento y planificación de agentes, estableciendo los criterios técnicos de evaluación que permitan al sistema identificar de forma autónoma riesgos éticos dentro de los conjuntos de datos.
3. Desarrollar el núcleo de ejecución autónoma y la lógica de orquestación central, permitiendo que el software ejecute procesos coordinados de auditoría y validación según los patrones identificados en los datos.
4. Implementar un módulo de visualización de reportes que traduzca el razonamiento técnico de los agentes en indicadores de cumplimiento ético, facilitando la interpretación de resultados para la toma de decisiones en la gobernanza de datos.

(Los objetivos se transcriben literalmente de la propuesta de trabajo de grado. En el capítulo 3 cada uno tiene su sección: 3.1 a 3.4.)

## 1.4 Metodología

El trabajo se desarrolló bajo un enfoque de investigación aplicada, con una metodología de ingeniería de software orientada a sistemas inteligentes. Siguió las cinco fases secuenciales de la propuesta (págs. 4 y 5). Para cada una se indica lo propuesto y lo realizado.

**Definición de la arquitectura y ontología de comunicación.** *Propuesto:* diseñar la estructura lógica del sistema con técnicas de descomposición dinámica de tareas, asignar las tareas de evaluación especializadas según las dimensiones y establecer una ontología de comunicación que permita el intercambio de metadatos entre los componentes evaluadores y la unidad orquestadora, garantizando la trazabilidad del razonamiento. *Realizado:* tres capas y un orquestador raíz sobre un estado compartido (LangGraph), 20 roles funcionales, contratos explícitos para los hallazgos y para la primera capa, vocabularios cerrados y una matriz que indica qué agente escribe y qué agente lee cada campo (sección 3.1).

**Diseño de protocolos de razonamiento y flujos de trabajo.** *Propuesto:* definir las cadenas de pensamiento (Chain-of-Thought) y la lógica de decisión para identificar riesgos éticos, con criterios técnicos fundamentados en la concordancia con los estándares del marco, y diseñar flujos de trabajo (workflows) en los que la unidad central de razonamiento valida y contrasta los hallazgos de los módulos especialistas, en lugar de procesos evolutivos. *Realizado:* una lógica de decisión determinista y documentada por agente; cada umbral y cada criterio con su fuente y su grado de respaldo (fuente leída, convención, criterio de la autora o fuente sin leer); y un flujo de trabajo en el que el consolidador de sesgos y el orquestador raíz contrastan lo que la primera capa sospechaba con lo que midieron los verificadores. Lo más cercano a las cadenas de pensamiento es el resumen del razonamiento que produce el modelo, validado por código (sección 3.2).

**Desarrollo técnico e integración del sistema.** *Propuesto:* codificar el núcleo en Python con marcos de trabajo para sistemas de Agentic AI e integrar las herramientas de análisis de datos y detección de sesgos con modelos de lenguaje de gran escala, bajo control de versiones. *Realizado:* Python con LangGraph para el grafo; un modelo de lenguaje (Gemini) con recuperación de normas (RAG) en la primera capa; pandas, SciPy, scikit-learn y Fairlearn para todo cálculo, que es determinista; y un repositorio con historial completo en GitHub (sección 3.3).

**Implementación del módulo de visualización y reportes.** *Propuesto:* un panel que transforme los registros técnicos y el razonamiento del sistema en indicadores de cumplimiento ético accionables, con tres métricas: el Índice de Coincidencia de Auditoría (ICA), la Tasa de Cobertura de Dimensiones (TCD) y la latencia de evaluación. *Realizado:* una interfaz web y un informe descargable en Markdown con el dictamen, las tres métricas y los límites y la procedencia de cada hallazgo (sección 3.4). Las diferencias en cada métrica están en las desviaciones 4, 5 y 2.

**Evaluación mediante prueba de concepto controlada.** *Propuesto:* usar conjuntos de datos con riesgos éticos documentados y medir la precisión, la exhaustividad (recall) y la puntuación F1 del sistema frente a una auditoría de control manual, comparando los reportes con los estándares de Hoyos (2025) y de los marcos internacionales. *Realizado:* nueve conjuntos de datos; los verificadores se compararon con auditorías ya publicadas (ProPublica, Bickel et al., Le Quy et al., Fabris et al., Obermeyer et al.), con criterios de aceptación escritos antes de ejecutar y los fallos reportados sin ajustar umbrales (43 de 45 criterios); y una ablación de la primera capa con exhaustividad y F1. No se hizo una auditoría manual propia (sección 3.5).

**Reglas de trabajo.** Tres reglas guiaron las decisiones y explican varias de las desviaciones de abajo: (1) todo umbral, criterio o etiqueta se respalda en literatura, normas o auditorías publicadas, y lo que no tiene respaldo se rotula como criterio de la autora; (2) el modelo de lenguaje propone y redacta, y el código calcula y valida; (3) una conclusión de «no se pudo evaluar» es una respuesta válida y nunca se rellena.

### Desviaciones respecto de la propuesta

1. **Alcance de las dimensiones** (propuesta, págs. 3 y 6). La propuesta enuncia cuatro dimensiones (equidad, transparencia, responsabilidad y privacidad). Con validación se implementaron dos, que corresponden a la detección de sesgos y a la privacidad en el marco de Hoyos (2025); este alcance se definió de común acuerdo con el director en la última reunión de seguimiento. La explicabilidad y la gobernanza existen como módulos opcionales de alcance limitado, sin validación publicada. La correspondencia entre los nombres de la propuesta y los de Hoyos (2025) es una interpretación de la autora (sección 3.1).
2. **Auditoría de control manual** (pág. 5: «en comparación con una auditoría de control manual»; pág. 6: «en comparación con estándares de auditoría manual»). No se hizo una auditoría propia; se usaron auditorías manuales ya publicadas como estándar, porque están fundamentadas en la literatura y no dependen del criterio de la autora. Lo que se evaluó es si el sistema reproduce lo que esos auditores publicaron, no si encuentra riesgos que ellos no vieron. Por tanto, tampoco se evaluó la eficiencia frente a procesos manuales que la propuesta asocia a la latencia (pág. 5).
3. **Precisión, exhaustividad y F1** (pág. 5). En la ablación de la primera capa se midieron la exhaustividad y la F1, pero no la precisión: no hay casos negativos publicados, es decir, auditores que afirmen que no hay sesgo, con los cuales medir los falsos positivos.
4. **Índice de Coincidencia de Auditoría** (pág. 5: «en comparación con una validación experta»). Esa validación no existe. El ICA que calcula el sistema es la coincidencia entre lo que la primera capa previó y lo que la segunda reprobó, y se rotula como provisional.
5. **Tasa de Cobertura de Dimensiones** (pág. 5: «proporción de criterios del marco de Hoyos (2025) efectivamente evaluados por el software sobre el total de la taxonomía»). La definición de la propuesta es por criterios; el dictamen calcula como cifra principal la cobertura por dimensiones (dos de cuatro, 50 %) y ofrece la lectura por criterios como segunda: 13 o 14 de 17 criterios evaluados (76 % a 82 %) si se cuentan los parciales, y 3 o 4 de 17 (18 % a 24 %) si solo se cuentan los completos. [PENDIENTE: el director elige cuál adoptar y qué cuenta como «evaluado».]
6. **Cadenas de pensamiento y planificación dinámica** (págs. 2, 4 y 5). La propuesta presenta la definición de las cadenas de pensamiento como la actividad principal de la segunda fase y menciona la planificación dinámica y la descomposición dinámica de tareas. El flujo del grafo es fijo, como los flujos de trabajo (workflows) que describe la misma fase; un plan previo anticipa qué se podrá evaluar con lo declarado, pero no decide qué agentes corren. El modelo produce un resumen de su razonamiento, y la lógica de decisión que sigue el sistema es determinista y está documentada (sección 3.2). [PENDIENTE: acordar con el director cómo se nombra lo que la propuesta llama Chain-of-Thought.]
7. **Autonomía de la identificación de riesgos** (pág. 3, objetivo 2: «de forma autónoma»). El sistema pide a la persona auditora declarar lo que no se puede inferir de los datos (qué se quiere decidir, qué columna lo registra, qué atributo es protegido) y no lo adivina; propone, calcula y consolida, y la decisión final es de una persona. [PENDIENTE: confirmar con el director que esto satisface «de forma autónoma».]
8. **Módulos que la propuesta no menciona.** Se agregaron módulos opcionales de alcance limitado y sin validación publicada: la mitigación por reponderación y tres de privacidad (sensibilidad a los cuasi-identificadores, diversidad-l y simulación de anonimización). No sustituyen nada de lo propuesto.
9. **Fuentes de la propuesta que no se pudieron usar tal como están citadas** (págs. 6 y 7). Varias referencias de la propuesta no coinciden con las fuentes reales (por ejemplo, Sapkota et al. y Hoyos aparecen con otro título y otros autores); se corrigieron o se retiraron (sección «Bibliografía»).

## 1.5 Resultados esperados y aporte específico

La propuesta (pág. 6) prevé cinco resultados. Esta es su correspondencia con lo entregado.

1. **Prototipo de software funcional** basado en una arquitectura de Agentic AI, para auditorías automatizadas sobre la integridad ética de conjuntos de datos. *Entregado:* el sistema descrito en el capítulo 3, con 733 pruebas automáticas y corridas sobre nueve conjuntos de datos. El alcance de la autonomía está en la desviación 7.
2. **Documento de diseño técnico** que detalle la arquitectura, la ontología de comunicación y la especialización de funciones por dimensión. *Entregado:* el capítulo 3 y el documento de diseño técnico del repositorio. La especialización cubre dos dimensiones con validación y módulos de alcance limitado para las demás (desviación 1).
3. **Módulo de visualización y reportes técnicos** con indicadores cuantitativos y métricas de cumplimiento. *Entregado:* la interfaz web y el informe con el dictamen, el ICA, el TCD y la latencia (sección 3.4; desviaciones 4 y 5).
4. **Informe de evaluación de la prueba de concepto**, con el desempeño del sistema y su efectividad en la detección de riesgos éticos «en comparación con estándares de auditoría manual». *Entregado:* el informe de evaluación y la sección 3.5, con la comparación contra auditorías manuales ya publicadas (desviaciones 2 y 3).
5. **Repositorio de código fuente** documentado y bajo control de versiones. *Entregado:* el repositorio en GitHub (rama arquitectura-nueva), con historial completo (Anexos).

El aporte específico que plantea la propuesta es la integración de la Agentic AI con protocolos de razonamiento para resolver un problema de ingeniería: ejecutar un marco ético existente sobre los datos, en lugar de depender solo de procesos manuales. Lo que el trabajo demuestra es que esa ejecución es posible, trazable y honesta sobre sus límites; no demuestra que sea más rápida ni mejor que una auditoría manual (capítulo 4).

---

# 2. Revisión de literatura

Este capítulo reúne las fuentes que fundamentan cada decisión del sistema. Para cada una se indica el uso que se le dio, y cuando una fuente se leyó solo en parte o no se leyó, se dice. El inventario completo, con el grado de lectura de cada fuente, está en el anexo F.

## 2.1 Fuentes de sesgo en los datos

Suresh y Guttag (2021) proponen un marco de las fuentes de daño a lo largo del ciclo de vida del aprendizaje automático. Tres de ellas son centrales aquí. El **sesgo histórico** «surge incluso si los datos están perfectamente medidos y muestreados, si el mundo tal como es o fue lleva a un modelo que produce resultados dañinos» (§3.1). El **sesgo de medición** aparece cuando una característica o etiqueta es un *proxy*, una medición concreta elegida para aproximar un *constructo* que no está codificado ni es observable directamente; los proxies son problemáticos cuando reflejan mal el constructo objetivo o se generan de forma distinta entre grupos (§3.3). El **sesgo de representación o de muestreo** se da cuando los datos disponibles proceden de una muestra no representativa (§3.2). Los propios autores advierten que sus categorías no son mutuamente excluyentes, lo que respalda tratar los sesgos como etiquetas independientes y no como una clasificación única. [VERIFICAR: el artículo tiene versiones con distinto número de categorías; se usó la v5 (arXiv:1901.10002) y debe citarse esa.]

Mehrabi et al. (2021), en su revisión de sesgo y equidad, recogen las mismas ideas con ejemplos: el sesgo histórico llega a los datos incluso con un muestreo perfecto; el caso COMPAS usó arrestos previos como *proxy* del nivel de peligrosidad; y la paradoja de Simpson explica que una asociación observada en datos agregados puede desaparecer o invertirse al desagregarlos, con el caso de admisiones de Berkeley como ejemplo.

Para el **sesgo de selección**, Lakkaraju et al. (2017) describen el problema de las *etiquetas selectivas*: los resultados observados son consecuencia de las decisiones previas de quienes decidieron, de modo que las instancias con resultado conocido no son una muestra aleatoria de la población.

**Sobre el nombre «sesgo de encuadre».** En este trabajo el tipo FRAMING se define como «la variable registrada (Y) mide un sustituto que no equivale a lo que realmente se quiere decidir (Y\*)». Esta definición operativa es **formulación propia** y corresponde, en la literatura leída, al sesgo de medición de Suresh y Guttag (§3.3). No debe atribuirse a Selbst et al. (2019): su *framing trap* es otra cosa, el fallo de modelar todo el sistema sobre el que se aplicará un criterio social como la equidad. Selbst et al. se citan como contexto del enfoque sociotécnico, no como definición. [PENDIENTE: decidir con el director si se renombra a «sesgo de medición (proxy de un constructo)».]

## 2.2 Casos de referencia

La evaluación se apoya en casos que otros autores analizaron. **COMPAS** (ProPublica, 2016), cuyas etiquetas, según la lectura crítica de Fabris et al. (2022, §4.2), codifican re-arresto y no re-ofensa; el análisis de ProPublica y la respuesta de Northpointe (Dieterich et al., 2016) discrepan sobre si el sistema es sesgado, y Chouldechova (2016) muestra por qué las dos posturas pueden ser correctas a la vez: cuando las prevalencias difieren entre grupos, un clasificador con igual valor predictivo no puede tener tasas de error iguales. **Berkeley 1973** (Bickel, Hammel y O'Connell, 1975), donde una brecha agregada en las admisiones se explica por el departamento. **Adult** (UCI), cuyo umbral de ingresos arbitrario señalan Fabris et al. (2022) y Ding et al. (2021). **German Credit**. Y **Obermeyer et al. (2019)**, donde el gasto en salud actúa como sustituto de la necesidad de atención.

Esos autores auditan, en la mayoría de los casos, la **documentación y la validez** de los conjuntos, o una decisión concreta, pero no publican un valor de referencia contra el cual comparar un sistema automático para todos ellos. Esto condiciona qué se puede validar y cómo (sección 3.5).

## 2.3 Marcos normativos y técnicos

**Reglamento (UE) 2024/1689.** El Anexo III enumera las áreas de alto riesgo (empleo, solvencia, educación, justicia, entre otras); el artículo 6, apartado 3, establece que un sistema del Anexo III es siempre de alto riesgo si elabora perfiles de personas físicas; el artículo 5 prohíbe ciertas prácticas, como la puntuación ciudadana; y el artículo 10 regula la gobernanza de los datos, incluido el tratamiento excepcional de categorías especiales de datos «en la medida en que sea estrictamente necesario» para detectar y corregir sesgos, bajo las condiciones del apartado 5 (letras a a f). El texto completo del apartado 5 está leído; los artículos 9 a 14 no se leyeron completos, y solo se usan en lo que se leyó.

**NIST AI RMF 1.0 (NIST AI 100-1).** Organiza la gestión del riesgo en cuatro funciones: Govern, Map, Measure y Manage. La carátula del documento es de enero de 2023.

**IEEE Std 7000-2021.** Modelo de proceso para abordar preocupaciones éticas durante el diseño de sistemas, con cinco procesos: ConOps y exploración del contexto; elicitación y priorización de valores; requisitos éticos; diseño basado en riesgo ético; y gestión de la transparencia. Respalda que se describa el uso, las partes interesadas y la trazabilidad antes de medir. No trata el sesgo estadístico. Es una norma con licencia.

**ISO/IEC TR 24027:2021.** Solo se dispuso de una vista previa (12 páginas) del informe técnico; por eso solo se afirma lo visible: que un modelo puede aprender o amplificar sesgo presente en datos preexistentes, y la clasificación de fuentes de sesgo (cognitivas humanas, de datos y de decisiones de ingeniería). El contenido de las cláusulas 6.2 a 8 no estuvo disponible.

## 2.4 El marco de Hoyos (2025)

Hoyos Gómez (2025) es un trabajo de grado de la Universidad Nacional de Colombia (Manizales), una revisión sistemática de literatura (Web of Science; 45 artículos recopilados, 13 analizados) sobre evaluación ética y criterios de selección para la gestión de datos en proyectos de IA en educación. Su marco tiene **cuatro dimensiones**: (1) detección y mitigación de sesgos, (2) explicabilidad de la IA (XAI), (3) privacidad diferencial y anonimización, y (4) gobernanza y gestión de riesgos de IA. Los principios que menciona su resumen son equidad, transparencia, rendición de cuentas y privacidad. Dentro de cada dimensión describe criterios (por ejemplo, equidad, no discriminación, reducción de prejuicios y justicia algorítmica para la primera) y herramientas sugeridas, como AI Fairness 360, Aequitas y la What-If Tool. En total son 17 criterios, con los que este trabajo construye su taxonomía de cobertura.

Para la dimensión de sesgos, Hoyos (2025) distingue la mitigación en tres momentos, siguiendo a AI Fairness 360: preprocesamiento (modificar los datos antes de que el modelo los use), procesamiento durante el entrenamiento y posprocesamiento (ajustar las predicciones). Menciona además que, a veces, es necesario «ajustar los datos de entrenamiento mediante técnicas de re-muestreo o ponderación para que los resultados de la IA no dependan de esos atributos protegidos». Esa es la base del módulo de mitigación de este trabajo (sección 3.3).

Este proyecto toma las dimensiones (1) y (3) como núcleo, por acuerdo con el director, y las (2) y (4) como módulos opcionales de alcance limitado. Hoyos (2025) sustenta la dimensión «sesgos» en general; **no nombra** los tres tipos de sesgo de la sección 2.1.

**[PENDIENTE: la propuesta cita a Hoyos con otro título y con otras dimensiones («equidad, transparencia, responsabilidad y privacidad») que las del documento disponible. Aclarar con el director si son documentos distintos y citar con exactitud. La correspondencia entre ambos juegos de nombres usada aquí (equidad con sesgos, transparencia con explicabilidad, responsabilidad con gobernanza, privacidad con privacidad) es interpretación de la autora.]**

## 2.5 Privacidad y reidentificación

El **k-anonimato** exige que cada registro sea indistinguible de al menos k−1 otros respecto de un conjunto de cuasi-identificadores; el conjunto de registros que comparten esos valores es una *clase de equivalencia*, y k es el tamaño de la más pequeña. Las definiciones de k-anonimato, de clases de equivalencia, de l-diversidad y de t-closeness siguen el NIST SP 800-188 (2023). Según El Emam y Dankar (2008), un valor mínimo de k = 3 se sugiere con frecuencia y una recomendación habitual en la práctica es asegurar al menos cinco observaciones similares (k = 5), con riesgo máximo de reidentificación 1/k. NIST SP 800-188 señala que **el umbral de riesgo lo determina quien custodia los datos**, y que conviene elegir el más conservador compatible con los objetivos de utilidad; por eso el sistema usa k = 5 por defecto, como convención, y permite declarar otro. Sweeney (2002a), origen del k-anonimato, se leyó en parte (las definiciones de cuasi-identificador y de k-anonimato). Machanavajjhala et al. (2007) muestran que un conjunto k-anónimo puede revelar el atributo sensible de una persona, sin identificarla, si todos los de su grupo lo comparten (ataque de homogeneidad), y proponen la ℓ-diversidad; el dictamen del Grupo del Artículo 29 (Article 29 Data Protection Working Party, 2014) dice lo mismo (el k-anonimato no previene ninguna inferencia) y señala como error frecuente subir k reduciendo los cuasi-identificadores. La generalización y la supresión son las operaciones de Sweeney (2002b).

**Tensión entre privacidad y equidad.** Auditar equidad requiere atributos sensibles, que la minimización de datos desaconseja conservar. Veale y Binns (2017) plantean este conflicto («fairness-aware machine learning seems to require organisations to do exactly that») y no lo resuelven; el artículo 10, apartado 5, del Reglamento ofrece una vía regulada. De Veale y Binns se leyeron el resumen y la introducción.

## 2.6 Métricas de equidad y umbrales

Las definiciones de equidad usadas siguen a Mehrabi et al. (2021): la **paridad demográfica** (definición 3), la **paridad estadística condicional** con «factores legítimos» (definición 10, que atribuyen a Corbett-Davies et al., 2017), la igualdad de oportunidades (definición 2) y las probabilidades igualadas (definición 1).

El umbral de 0,8 sobre la razón de tasas procede de la **regla de los cuatro quintos** (29 CFR 1607.4(D), norma de empleo de EE. UU.). Feldman et al. (2015) adoptan una generalización de esa regla para datos de aprendizaje automático y aclaran que el impacto dispar, en sí mismo, no es ilegal. Aplicarla a otros usos es una extensión de este trabajo. Para la inferencia estadística se sigue a Kim (2017): la aproximación chi-cuadrado es válida si no más del 20 % de las celdas tiene frecuencia esperada menor que 5 y ninguna menor que 1, se usa una prueba exacta en caso contrario, la comparación por pares tras un chi-cuadrado global se corrige con Bonferroni, y la V de Cramér se interpreta con las referencias 0,10, 0,30 y 0,50. Wasserstein y Lazar (2016) advierten que las conclusiones no deben basarse solo en que un valor p supere un umbral; por eso el veredicto exige además la razón de tasas, y se muestran intervalos y tamaños.

**Varios umbrales son convención o criterio de la autora** (19 elementos del registro de procedencia, sin fuente); su efecto se estudió con un análisis de sensibilidad (sección 3.5). Rubin (1976), Heckman, Firth, Krinsky–Robb, Katz y Cohen (1988) se usan como método, pero no se leyeron: están rotulados así en el registro de procedencia del sistema y no se citan como respaldo.

## 2.7 Documentación de datasets

Gebru et al. (2021) proponen los *datasheets for datasets*, un cuestionario para documentar la motivación, la composición, la recolección y los usos de un conjunto de datos. El sistema genera una ficha descargable en ese espíritu y mide qué tan completa está la documentación declarada.

## 2.8 Agentic AI y sistemas multiagente

Sapkota, Roumeliotis y Karkee (2026) distinguen dos paradigmas. Los **agentes de IA** son, típicamente, sistemas de una sola entidad que realizan tareas dirigidas por una meta usando herramientas externas, razonamiento secuencial e información en tiempo real. La **Agentic AI**, en cambio, se compone de «múltiples agentes especializados que coordinan, se comunican y asignan dinámicamente subtareas dentro de un flujo de trabajo más amplio para lograr una meta común» (traducción de la autora; texto original en la introducción del artículo). Los autores resumen la diferencia con cuatro rasgos de la segunda: colaboración entre varios agentes, descomposición dinámica de tareas, memoria persistente y autonomía coordinada. Describen además que estos sistemas suelen incluir un agente orquestador que supervisa las dependencias y el avance de la tarea, y que los agentes se comunican mediante memoria compartida.

El mismo artículo señala desafíos propios de cada paradigma, como la alucinación, la fragilidad, el comportamiento emergente y los fallos de coordinación, y propone soluciones como los ciclos de razonamiento ReAct, la generación aumentada por recuperación (RAG), capas de coordinación y el modelado causal.

Esto sirve para ubicar el sistema construido en este trabajo con honestidad. Coincide con el paradigma en que hay **varios agentes especializados** (verificadores de sesgos, de privacidad, un evaluador cuantitativo, módulos opcionales), que **no se comunican entre sí sino a través de un estado compartido**, y que un **orquestador raíz** reúne lo que dice cada dimensión. Usa **RAG** en su primera capa, que es una de las soluciones que el artículo propone contra la alucinación, y valida por código las citas que produce el modelo. No coincide, en cambio, en dos rasgos: el flujo del grafo es **fijo** (no hay descomposición dinámica de tareas en sentido fuerte; solo el orden de las comprobaciones de sesgos depende de la primera capa) y no hay **memoria persistente** que el sistema use para razonar entre corridas. Es, por tanto, un sistema multiagente orquestado con autonomía deliberadamente acotada, decisión coherente con el objeto que audita: un dictamen ético debe poder rastrearse, y un flujo que cambia sin control de una corrida a otra lo dificulta.

[PENDIENTE: la propuesta cita esta fuente como «Sapkota, Thapa y Paudel (2025), *International Journal of Intelligent Systems and Applications in Engineering*». El artículo con ese contenido es el de Sapkota, Roumeliotis y Karkee, publicado en *Information Fusion* 126 (2026), 103599 (preprint arXiv:2505.10468). La bibliografía de esta tesis usa la referencia correcta; corregirlo con el director. Los ciclos ReAct y Chain-of-Thought solo se mencionan según ese artículo; sus fuentes originales no se leyeron.]

## 2.9 Síntesis: lo que la literatura deja sin resolver

La literatura revisada define qué fuentes de sesgo existen (Suresh y Guttag, 2021), cómo se miden las brechas (Mehrabi et al., 2021; Feldman et al., 2015), qué exige la norma (Reglamento (UE) 2024/1689; NIST, 2023; IEEE, 2021) y qué dimensiones debería cubrir una evaluación (Hoyos, 2025). Documenta también casos donde esas evaluaciones se hicieron a mano (ProPublica, 2016; Bickel et al., 1975; Obermeyer et al., 2019). Lo que no ofrece es una herramienta que **ejecute** esa evaluación sobre un conjunto de datos arbitrario, con trazabilidad de cada conclusión y con una declaración explícita de lo que no pudo evaluar. Ese es el hueco que este trabajo aborda, y se evalúa, por esa razón, contra lo que los mismos autores publicaron (capítulo 3.5).

---

# 3. Desarrollo

Este capítulo describe lo que existe en el código, no lo planeado. Donde algo está pendiente, incompleto o sin fuente, se dice. Cada objetivo específico tiene su sección (3.1 a 3.4); la evaluación de la prueba de concepto está en la sección 3.5.

## 3.1 Arquitectura y ontología de comunicación (objetivo específico 1)

### 3.1.1 Visión general

La herramienta audita, **antes del entrenamiento**, un conjunto de datos tabular (CSV) con el que se quiere construir un modelo. Recibe una declaración de la persona que audita (qué quiere predecir, qué columna lo registra, qué atributo es sensible, qué factores son legítimos) y devuelve indicios verificados con los datos, un dictamen, métricas y una ficha del conjunto.

El sistema se organiza en **tres capas y un orquestador raíz**, sobre un **grafo de estado compartido** construido con LangGraph (Figura 1):

- **Capa 1, contexto.** Un agente que no ve las filas del dataset: lee solo lo declarado y los metadatos, clasifica el uso frente al Anexo III del Reglamento (UE) 2024/1689 y plantea tres hipótesis de sesgo con evidencia textual y citas a normas.
- **Capa 2, verificadores.** Agentes deterministas que miden con los datos: cuatro comprobaciones de sesgos, dos de privacidad y un evaluador cuantitativo que ejecuta el plan de pruebas de la primera capa. Seis **módulos opcionales** (explicabilidad, gobernanza, mitigación y tres de privacidad) se conectan o desconectan.
- **Orquestador raíz.** Reúne lo que dicen las dimensiones, calcula la cobertura por criterios de Hoyos y aplica una regla de coordinación entre privacidad y sesgos.
- **Capa 3, dictamen.** Emite el estado global, las tres métricas, la ficha del dataset y el informe.

![Figura 1. Arquitectura del sistema: capas, agentes y orquestador raíz.](img/fig1_arquitectura.png)


### 3.1.2 Principios de diseño

Siete principios, que se verifican en el código y en las pruebas, ordenan el diseño:

1. **El modelo de lenguaje propone y redacta; el código calcula y valida.** Las cifras de los hallazgos salen de pandas, SciPy, scikit-learn y Fairlearn. El agente conversacional no puede afirmar cifras que no estén en la evidencia: las cifras que no estén en la evidencia se detectan.
2. **Privacidad por diseño.** El modelo de lenguaje nunca ve filas del dataset: solo declaraciones, metadatos (nombres y tipos de columna) y agregados.
3. **Fundamentación en literatura y normas.** Cada umbral y cada criterio se registra con su fuente y su estado de respaldo: leída, convención, criterio de la autora o sin leer. «Leída» se usa solo si el texto se leyó.
4. **Una conclusión honesta es una conclusión válida.** Un hallazgo puede ser «no concluyente» y debe decir por qué. Nunca se rellena ni se supone un valor que falte.
5. **Las decisiones que solo una persona puede tomar las declara una persona.** Qué factores son legítimos, qué es un resultado favorable, qué columnas necesita el modelo, cuál es el grupo de referencia: el sistema no los elige por su cuenta.
6. **Tolerancia a fallos.** Cada nodo está envuelto en una guarda: un fallo se registra y no tumba el grafo. Sin la primera capa (modelo caído), los verificadores corren igual y el sistema lo dice.
7. **Trazabilidad.** Cada hallazgo lleva su estado, cifras, umbrales, límites y motivo; el dictamen y el orquestador raíz dejan constancia de qué se ejecutó.

### 3.1.3 Roles funcionales

<!-- tabla: Roles funcionales de los agentes del sistema -->
| Agente | Rol | Usa modelo de lenguaje |
|---|---|---|
| Planificador de la auditoría | Plan previo: qué se podrá evaluar con lo declarado y qué falta; no decide qué agentes corren | No |
| Agente de contexto (Capa 1) | Entiende el caso, clasifica el uso, plantea tres hipótesis de sesgo con evidencia textual y arma el plan de auditoría | Sí (con RAG) |
| Planificador de sesgos | Ordena las comprobaciones, con las que la Capa 1 sospechaba primero | No |
| Disparidad de tasas | Reparto del resultado favorable entre grupos (sesgo histórico) | No |
| Disparidad condicionada | La misma disparidad controlando por los factores legítimos declarados | No |
| Valores faltantes | ¿De qué depende que Y exista? (sesgo de selección) | No |
| Disparidad de errores | Tasas de error por grupo frente a un resultado real declarado (sesgo de medición o encuadre) | No |
| Consolidador de sesgos | Contrasta, tipo por tipo, la sospecha de la Capa 1 con lo medido | No |
| Reidentificación | k-anonimato sobre cuasi-identificadores e identificadores directos | No |
| Minimización | Columnas sin necesidad declarada; indicios de dato personal | No |
| Evaluador cuantitativo | Ejecuta con los datos el plan de la Capa 1 | No |
| Explicabilidad (módulo opcional) | Documentación del dataset y huella de la auditoría; no explica modelos | No |
| Gobernanza (módulo opcional) | Comprueba que existan las declaraciones de gobernanza y arma el registro de riesgos | No |
| Mitigación (módulo opcional) | Si hay brecha, propone reponderar los registros; no los cambia ni mide su efecto en un modelo | No |
| Sensibilidad a los cuasi-identificadores (módulo opcional) | Recalcula k quitando de a un cuasi-identificador; no detecta los no declarados | No |
| Diversidad-l (módulo opcional) | Grupos que comparten el valor de un atributo sensible (ataque de homogeneidad); pide declararlo | No |
| Simulación de anonimización (módulo opcional) | Qué k se alcanzaría suprimiendo o agrupando en rangos, y a qué costo; no cambia los datos | No |
| Orquestador raíz | Registra qué corrió, calcula la cobertura por criterios y aplica la regla del atributo protegido | No |
| Reportero de la Capa 3 | Estado global, ICA, TCD, latencia y ficha del dataset | No |
| Agente conversacional | Conversa con la persona y usa las capas como herramientas | Sí |

El modelo de lenguaje interviene solo en dos sitios: la primera capa y el agente conversacional. Todo número lo calcula código determinista.

**Autoría de los componentes.** [PENDIENTE: declarar quién hizo qué. El agente de la Capa 1 (`agente_capa1.py`), el evaluador cuantitativo (`evaluador_cuantitativo.py`) y el reportero de la Capa 3 (`reportero_capa3.py`) tienen una autoría distinta de los verificadores de sesgos y privacidad, del orquestador raíz, de los módulos opcionales y de la interfaz. Esta sección debe nombrar a cada autor y su aporte.]

### 3.1.4 Ontología de comunicación interna

Los agentes **no se hablan entre sí**: escriben en un estado común y leen de él. Esto hace la comunicación trazable, porque todo lo que un agente produce queda en un único objeto tipado (con Pydantic) que se puede inspeccionar. La ontología se concreta en tres contratos.

**El estado compartido.** Cada campo lo escribe un agente concreto: las declaraciones y la ruta del dataset, quien invoca; el análisis de contexto, el agente de la Capa 1; la lista de hallazgos, cada verificador, que añade los suyos; el plan y el informe de sesgos, el planificador y el consolidador; el informe cuantitativo, el evaluador; el informe de coordinación, el orquestador raíz; el dictamen, el reportero de la Capa 3; y el registro de errores, la guarda de cada nodo. Otros campos guardan qué módulos opcionales están conectados (los fija quien invoca), el plan previo de la auditoría (lo escribe el planificador de la auditoría) y los tiempos de cada nodo (los escribe el cronómetro que envuelve a cada nodo); estos dos últimos solo los lee la interfaz.

**El contrato de un hallazgo.** Un hallazgo es una **medición con un estado**, no un veredicto de discriminación. Sus campos son el agente, la dimensión, el tipo de sesgo que verifica, el estado, un resumen en palabras simples generado de forma determinista, las mediciones, los umbrales, los límites (lo que ese cálculo no puede decir), el motivo si no fue concluyente y si la Capa 1 lo sospechaba. El estado tiene tres valores con significado fijo:

- *respaldado* (`SUPPORTED`): se observa la brecha o el riesgo, con los umbrales declarados;
- *no respaldado* (`NOT_SUPPORTED`): no se observa, lo cual **no** equivale a descartar el sesgo;
- *no concluyente* (`INCONCLUSIVE`): faltan datos, declaraciones o potencia estadística; el hallazgo dice cuáles.

**El contrato de la Capa 1.** Su entrada es lo que la persona declara antes de ver los datos: dominio, qué se quiere decidir de verdad (Y\*), cuál es la columna (Y), su descripción, el atributo sensible, proxies, cuasi-identificadores, valores de la organización y los parámetros que solo una persona puede declarar. Su salida contiene **una hipótesis por cada tipo de sesgo**, siempre las tres y evaluadas de forma independiente: **FRAMING** (¿Y mide un sustituto que no equivale a Y\*?), **HISTORICAL** (¿el valor de Y está contaminado por desigualdades pasadas?) y **SELECTION** (¿Y solo existe para quien pasó un filtro previo?). Cada hipótesis lleva evidencia textual literal y citas a pasajes normativos; una sospecha sin evidencia textual verificable se descarta.

Los vocabularios son cerrados (dimensiones, tipos de sesgo, estados, roles y veredictos del consolidador), y Pydantic rechaza cualquier otro texto.

![Figura 2. Matriz de la ontología de comunicación: qué agente escribe y qué agente lee cada campo.](img/fig2_ontologia_matriz.png)

![Figura 3. Contratos entre capas.](img/fig3_contratos.png)

### 3.1.5 Cobertura de las dimensiones del marco de Hoyos

El marco de Hoyos (2025) tiene 17 criterios en cuatro dimensiones. Cada uno se valoró según lo que el sistema evalúa hoy con datos o con la traza de la auditoría (valoración de la autora, pendiente de revisión del director):

<!-- tabla: Cobertura de los 17 criterios del marco de Hoyos (2025) por dimensión -->
| Dimensión | Implementado | Parcial | Diseñado | No cubierto |
|---|---|---|---|---|
| Detección y mitigación de sesgos | Equidad | No discriminación; reducción de prejuicios | — | Justicia algorítmica |
| Explicabilidad (XAI) | Auditabilidad | Transparencia | Confianza del usuario; explicabilidad propia | — |
| Privacidad | Minimización; no reidentificación | Protección de la privacidad; anonimización | — | — |
| Gobernanza | — | Rendición de cuentas; cumplimiento normativo; gestión de riesgos éticos; gestión de políticas; auditoría de IA | — | — |
| **Total (17)** | **4** | **10** | **2** | **1** |

«Diseñado» significa que el criterio necesita un modelo entrenado que esta herramienta, por su propósito, no tiene (por ejemplo, la explicabilidad con SHAP o LIME). El máximo de criterios evaluables con los módulos conectados y todas las declaraciones hechas es 14 de 17.

![Figura 4. Cobertura de los criterios de Hoyos.](img/fig4_cobertura_hoyos.png)

**Correspondencia de nombres.** La propuesta nombra las dimensiones «equidad, transparencia, responsabilidad y privacidad». Hoyos (2025) nombra las suyas «detección y mitigación de sesgos, explicabilidad de la IA (XAI), privacidad diferencial y anonimización, y gobernanza y gestión de riesgos de IA». La correspondencia usada (equidad con sesgos, transparencia con explicabilidad, responsabilidad con gobernanza, privacidad con privacidad) es interpretación de la autora: entre los criterios de explicabilidad figura «Transparencia», y entre los de gobernanza, «Rendición de cuentas». [PENDIENTE: confirmarla con el director.]

## 3.2 Protocolos de razonamiento y criterios técnicos (objetivo específico 2)

### 3.2.1 Capa 1: contexto con recuperación de normas

El razonamiento de la primera capa sigue seis pasos:

1. **Jerarquía de conocimiento**, respetada al recuperar y en las instrucciones del modelo: (1) la ley obligatoria, el Reglamento (UE) 2024/1689; (2) los estándares técnicos, NIST AI RMF, ISO/IEC TR 24027 e IEEE 7000-2021; (3) el soporte académico, Hoyos (2025), que **nunca se cita como norma o ley**.
2. **Recuperación.** El agente con modelo recupera de un índice vectorial (Chroma, con el modelo de embeddings `gemini-embedding-001`) de 2 225 fragmentos de 600 caracteres. La parte determinista (reglas, piso de riesgo del Anexo III, línea base) usa otro índice sobre las mismas fuentes con otro troceo, de 844 pasajes. Son dos bases distintas; unificarlas queda como trabajo futuro.
3. **Razonamiento.** El modelo (`gemini-3.6-flash`, temperatura 0) produce el análisis estructurado con un resumen de su razonamiento y las tres hipótesis.
4. **Validación por código, no por el modelo.** Las citas deben corresponder a pasajes realmente recuperados: un identificador inexistente rechaza la decisión; la coherencia de las hipótesis se revisa; y la lista de sesgos sospechados se recalcula siempre desde las hipótesis, de modo que no puede contradecirlas.
5. **Respaldo sin modelo.** Si el modelo no responde, reglas deterministas producen el análisis y el resultado queda marcado como tal.
6. **Salida hacia la Capa 2:** un *plan de auditoría* con las pruebas solicitadas, los atributos y proxies identificados y los parámetros declarados.

### 3.2.2 Planificación y consolidación de sesgos

El planificador lanza **todas** las comprobaciones de sesgos, porque cuestan poco y cada una explica por qué no puede ejecutarse; ordena primero las que la Capa 1 sospechaba y justifica cada prioridad. El consolidador contrasta, por tipo de sesgo, la sospecha con la medición y asigna un veredicto de un vocabulario cerrado: *confirmado* (la Capa 1 lo sospechaba y los datos lo respaldan), *encontrado solo por los datos* (la sospecha por texto se quedó corta), *no confirmado*, *sin señal*, *explicado por factores* (los datos muestran la brecha, pero desaparece al controlar por los factores legítimos declarados), *no verificable* y *falló la verificación*. Es determinista.

### 3.2.3 Criterios de cada verificador y su fuente

<!-- tabla: Criterios de cada verificador y su fuente -->
| Verificador | Qué mide | Fuente principal y estado |
|---|---|---|
| Disparidad | Razón de tasas del resultado favorable; chi-cuadrado o prueba exacta; intervalo para la razón; cada grupo frente a la referencia con corrección de Bonferroni | Umbral 0,8: 29 CFR 1607.4(D) y Feldman et al. (2015), leídas. Paridad demográfica: Mehrabi et al. (2021), def. 3, leída. Supuesto del chi-cuadrado: Kim (2017), leída. Mínimo de 30 casos por grupo: criterio de la autora |
| Condicionada | La disparidad tras controlar por los factores legítimos declarados (modelo logístico y estandarización) | Paridad estadística condicional: Mehrabi et al. def. 10 y Corbett-Davies et al. (2017), leídas. Paradoja de Simpson: caso Berkeley. Correcciones de Firth y de Krinsky–Robb: fuentes sin leer |
| Faltantes | Si la ausencia de Y depende del grupo o de lo observado | Suresh y Guttag §3.2 y Lakkaraju et al., leídas. Tipos MCAR, MAR y MNAR (Rubin): sin leer. Umbrales (AUC 0,60; razón 1,25): sin fuente |
| Disparidad de errores | TPR y FPR por grupo frente a un resultado real declarado; aviso de incompatibilidad con la paridad predictiva | Igualdad de oportunidades y probabilidades igualadas: Mehrabi et al. def. 1 y 2; Chouldechova (2016), leídas. Umbral 0,8 sobre tasas de error: criterio de la autora |
| Reidentificación | k-anonimato sobre cuasi-identificadores; k ≥ 5 por defecto, declarable por quien audita (entero ≥ 2) | NIST SP 800-188 y El Emam y Dankar (2008), leídas; Sweeney (2002a), leída en parte |
| Minimización | Columnas sin necesidad declarada; indicios de dato personal | Hoyos (2025) y Reglamento de IA, considerando 69, leídos. Lista de nombres de identificadores: criterio de la autora |

### 3.2.4 Coordinación entre dimensiones: una regla con fuente

El orquestador raíz aplica una sola regla de coordinación, con fuente: el **artículo 10, apartado 5, del Reglamento (UE) 2024/1689** permite tratar categorías especiales de datos «en la medida en que sea estrictamente necesario» para detectar y corregir sesgos, con las condiciones de las letras a) a f). Veale y Binns (2017) plantean el choque con la minimización del RGPD y no lo resuelven.

- Si la dimensión de sesgos **usó** el atributo protegido para comparar grupos, la decisión es «conservar», con la cita y las condiciones a) a f) listadas **como obligaciones de quien audita** (el sistema no las verifica).
- Si ninguna comprobación pudo compararlo, la decisión es «necesidad no demostrada», porque el artículo exige que sea estrictamente necesario.
- Si además el atributo es un cuasi-identificador declarado, se registra una **tensión** y no se resuelve sola.

**Límites.** La regla se aplica por analogía: el artículo obliga a proveedores de sistemas de alto riesgo que entrenan modelos, y aquí se audita un dataset. No es planificación dinámica, y el nodo registra y no decide qué verificadores corren.

### 3.2.5 Procedencia de cada umbral y sensibilidad

Cada criterio y cada umbral figura en un registro de procedencia con uno de cuatro estados: *leída* (la fuente se leyó), *convención* (práctica aceptada, no prueba), *criterio de la autora* (decisión sin fuente) y *sin leer* (referencia usada sin haberla leído). El registro se muestra en el informe, junto a cada hallazgo. **19 umbrales o criterios del registro son decisión de la autora sin fuente** (12 del núcleo y de los módulos de explicabilidad, gobernanza y mitigación, y 7 de los tres módulos de privacidad); para saber cuánto condicionan los resultados, se hizo un análisis de sensibilidad (sección 3.5.5).

### 3.2.6 Agente conversacional

El agente conversacional guía a la persona una pregunta a la vez. Parte de lo que quiere predecir y no de elegir una columna: propone candidatas a Y con su razón, registra las declaraciones que la persona confirma, ejecuta la auditoría, explica los hallazgos y responde un conjunto de preguntas frecuentes con respuestas fijas, redactadas de antemano, que no pasan por el modelo. Las declaraciones por chat exigen una cita literal de lo dicho por la persona: el agente conversa y la persona declara.

### 3.2.7 Qué materializa lo que la propuesta llama «cadenas de pensamiento»

La propuesta prevé definir cadenas de pensamiento (Chain-of-Thought) y la lógica de decisión que sigue el sistema. En el sistema construido eso se concreta de dos maneras. En la primera capa, el modelo produce un resumen de su razonamiento junto con las tres hipótesis, y esa salida se valida por código (3.2.1). En todo lo demás, la lógica de decisión no es un prompt sino código determinista, documentado y con su procedencia: los criterios de 3.2.3, los veredictos de 3.2.2 y la regla de 3.2.4. [PENDIENTE: acordar con el director si esto satisface lo que la propuesta pide o si debe reformularse el objetivo.]

## 3.3 Núcleo de ejecución y orquestación (objetivo específico 3)

### 3.3.1 El grafo

El grafo se construye con LangGraph. Tras un nodo que arranca el cronómetro y otro que arma el plan previo, corre la Capa 1. A continuación, **en paralelo**, corren las comprobaciones de sesgos (que confluyen en el consolidador), la reidentificación, la minimización, el evaluador cuantitativo y el módulo de explicabilidad; el módulo de mitigación corre después del consolidador, porque necesita saber si la brecha se explica por factores legítimos. Todas las ramas confluyen en el módulo de gobernanza, luego en el orquestador raíz y por último en la Capa 3. La confluencia espera a todas las ramas, de modo que la latencia que se mide cubre toda la auditoría.

Los verificadores corren aunque la Capa 1 falle: no dependen de que acierte. Sin el plan de la Capa 1 no hay dictamen, y el sistema lo indica con el motivo.

### 3.3.2 Tolerancia a fallos y modo sin modelo

Una guarda envuelve cada nodo: si falla, el error se registra y el grafo continúa. Si el modelo de lenguaje no responde (cuota agotada, error de servicio), la primera capa cae a reglas deterministas, el resultado se marca como tal y los verificadores corren igual. Esto se observó en la práctica: durante la evaluación, Gemini devolvió errores 503 y 429; el sistema lo informó y siguió, y esos intentos se guardaron aparte y no se usaron como evidencia (sección 3.5).

### 3.3.3 Módulos opcionales

Seis módulos se conectan y desconectan sin tocar el resto: explicabilidad, gobernanza, mitigación y tres de privacidad. Por defecto están conectados; la variable de entorno `AUDIT_OPTIONAL_MODULES`, el panel de la interfaz y la opción `--disable` de la línea de comandos los cambian. Desconectado, un módulo no emite hallazgos y el orquestador raíz lo registra, de modo que la cobertura baja en consecuencia.

- **Explicabilidad (alcance limitado).** Mide qué tan completa está la documentación del dataset (cuatro secciones: motivación, composición, origen y recolección, limitaciones; selección de la autora basada en Gebru et al., 2021) y deja la huella de la auditoría (SHA-256 del archivo, filas, columnas, versión del código y los umbrales usados con su procedencia). **No explica modelos**: la explicabilidad propia y la confianza del usuario necesitan un modelo entrenado y se informan como no evaluables.
- **Gobernanza (alcance limitado).** Comprueba que estén declarados el responsable, las políticas, la supervisión humana, el alcance interno o externo de la auditoría y, si hay atributo protegido, las condiciones del artículo 10(5); arma un registro de riesgos con los hallazgos con brecha. **Comprueba que la declaración existe, no que sea cierta ni que se cumpla.**
- **Mitigación por reponderación (alcance limitado).** La dimensión de Hoyos se llama «detección y mitigación de sesgos», y el sistema detectaba sin proponer nada. Si el agente de disparidad encuentra una brecha, este módulo calcula un peso para cada combinación de grupo y resultado, w(g, y) = n_g · n_y / (N · n_gy), para usar al entrenar. Con esos pesos la tasa favorable ponderada es la misma en todos los grupos. La técnica la describe Bellamy et al. (2018, §8.2), que atribuye el método a Kamiran y Calders (2012), y la respalda Hoyos (2025). El módulo informa el rango de pesos y el tamaño efectivo de la muestra. Usa el mismo umbral, los mismos grupos y la misma medición que el agente de disparidad, y lee la disparidad condicionada: si la brecha desaparece al controlar por los factores legítimos declarados, antepone una advertencia, porque reponderar eliminaría también una diferencia que esos factores explican. **No cambia los datos, no entrena modelos y no mide cuánto mejora la equidad de un modelo**: que las tasas ponderadas queden iguales es cierto por construcción y no prueba que un modelo entrenado con ellos sea justo. Las otras dos familias de mitigación (durante el entrenamiento y posterior a él) necesitan un modelo y no se implementan. El artículo original de Kamiran y Calders (2012) no se leyó y no se cita como respaldo de la fórmula, que es la definición de independencia estadística y se comprueba con una prueba automática.
- **Sensibilidad a los cuasi-identificadores (privacidad, alcance limitado).** Recalcula k quitando de a uno los cuasi-identificadores que declaró la persona auditora, para ver cuánto del riesgo se concentra en cada columna. Existe porque el k depende de qué columnas se declaran, y el dictamen WP216 del Grupo del Artículo 29 (Article 29 Data Protection Working Party, 2014) señala como error frecuente subir k reduciendo los cuasi-identificadores. **No detecta los que no se declararon.** No agrega umbrales: usa el k de quien audita.
- **Diversidad-l (privacidad, alcance limitado).** Busca grupos de registros que comparten el mismo valor de un atributo sensible, de modo que ese valor se revela sin identificar a la persona (ataque de homogeneidad; Machanavajjhala et al., 2007). Pide declarar cuál es el atributo sensible de privacidad, que no es el atributo protegido de los sesgos; sin esa declaración el hallazgo es no concluyente. El veredicto cuenta los registros en grupos de dos o más registros con menos de ℓ valores distintos (ℓ = 2 por defecto, el mínimo que fija el principio); la ℓ efectiva por entropía se informa aparte, porque contar valores distintos es una condición necesaria y no suficiente (Machanavajjhala et al., 2007; Article 29 Data Protection Working Party, 2014). No trata atributos sensibles continuos.
- **Simulación de anonimización (privacidad, alcance limitado).** Calcula qué k se alcanzaría suprimiendo los registros de las clases menores que k, agrupando las columnas numéricas en rangos, o con ambas operaciones, y a qué costo en registros suprimidos, sin cambiar los datos (generalización y supresión según Sweeney, 2002b, y NIST SP 800-188). Sweeney define la generalización con una jerarquía por atributo, que aquí no existe: los rangos son de igual ancho (cinco por defecto) y ese número es criterio de la autora.

Los tres módulos de privacidad quedan fuera del dictamen, del ICA, del TCD, del contraste con los hallazgos, de la cobertura de Hoyos y del registro de riesgos, como la mitigación: aparecen en el informe, pero no cambian las cifras del núcleo. Una corrida sobre COMPAS con el modelo de lenguaje dio el mismo dictamen, ICA, TCD y cobertura con ellos conectados que sin ellos.

### 3.3.4 Otras decisiones de ejecución

- **Configuración centralizada.** Un único módulo lee el entorno (clave del modelo, módulos opcionales, caché, recuperador de normas); una prueba comprueba que ningún otro lo haga.
- **Caché opcional de respuestas del modelo**, apagada por defecto, para repetir corridas sin gastar cuota; guarda solo respuestas exitosas. Se usó para la ablación (sección 3.5).
- **Umbral k declarable.** El umbral de k-anonimato lo puede declarar quien custodia los datos (entero ≥ 2); sin declaración rige k = 5, una convención. Se agregó porque NIST SP 800-188 indica que el umbral lo fija el custodio.
- **El k se mide sobre los valores exactos.** Una discrepancia encontrada en la evaluación (sección 3.5.7) llevó a que el evaluador cuantitativo deje de agrupar en cuartiles los cuasi-identificadores numéricos: agrupar es una generalización, es decir, una mitigación, y haría ver un riesgo menor que el de los datos tal como se entregan. La decisión fue de la autora.
- **Cronómetro por nodo**, que separa el tiempo del modelo del de los verificadores deterministas. Los nodos corren en paralelo, así que la suma de sus tiempos no es la latencia total.
- **Plan previo de la auditoría.** Antes de ejecutar, dice para cada verificador si está lista, limitada, bloqueada, desconectada o depende del modelo, y qué declaración falta. Es una anticipación: todos los agentes siguen corriendo y explicando por qué no pueden. Una prueba comprueba que el plan no se desfase de las declaraciones que cada agente lee, y encontró un hueco real al escribirla.
- **Estructura del repositorio.** La lógica de cada capa vive en su propio módulo (los cálculos estadísticos en `herramientas/`, la Capa 3 en cinco módulos, la configuración en uno solo). Se comprobó que reorganizar no cambió ningún resultado: la salida completa de todos los verificadores sobre COMPAS, Berkeley, Adult y un conjunto sintético con faltantes es idéntica byte a byte antes y después.

### 3.3.5 Tecnologías y pruebas

Python 3.12; LangGraph para el grafo; Pydantic para los contratos; pandas, SciPy, scikit-learn y Fairlearn para los cálculos; Chroma como índice vectorial; Gemini como modelo de lenguaje y de embeddings; FastAPI y React 18 con Vite para la interfaz; git para el control de versiones. Hay **733 pruebas automáticas** herméticas (no llegan a Gemini ni a la red), organizadas por capa. Comprueban que el código se comporta como está especificado; no prueban que las conclusiones sean correctas, y para eso sirve la evaluación de 3.5.

### 3.3.6 Límites del núcleo

- **No hay planificación dinámica en sentido fuerte:** el flujo es fijo, y el plan previo informa pero no decide qué agentes corren.
- **El estado del dictamen no se calcula con los hallazgos de los verificadores** sino con el plan de la Capa 1 y el informe cuantitativo; el dictamen los contrasta y señala discrepancias, sin cambiar el estado.
- **Dos bases de conocimiento** (844 pasajes y 2 225 fragmentos) en lugar de una.
- **Dependencia de Gemini**, con cuota diaria limitada en el nivel gratuito (20 solicitudes por día por proyecto y modelo, medido), lo que afectó la evaluación (sección 3.5.6).
- **Datos limpios:** los datasets se asumen ya limpios; la selección y la limpieza de datos quedan fuera.

## 3.4 Visualización, reportes e indicadores (objetivo específico 4)

### 3.4.1 La interfaz

La interfaz web (FastAPI y React) guía a la persona en cuatro pasos: elegir o cargar un CSV (hasta 50 MB), declarar el contexto (por chat o por formulario), ver **antes de ejecutar** qué se podrá evaluar con lo declarado y qué falta (el plan previo), y ejecutar la auditoría. Un panel permite conectar o desconectar los módulos opcionales y otro, «Cómo funciona», responde preguntas frecuentes con respuestas fijas.

![Figura 5. Pantalla inicial de la interfaz: elección o carga de un conjunto de datos.](img/fig5_inicio.png)

![Figura 6. Pantalla de declaración con el caso COMPAS: resumen del conjunto de datos y conversación con el asistente.](img/fig6_declarar.png)

![Figura 7. Plan previo «Qué se puede evaluar con lo declarado», con el caso COMPAS.](img/fig7_plan_previo.png)

### 3.4.2 El informe

El informe presenta, por secciones: la categoría de riesgo normativo del uso; un bloque por tipo de sesgo, con la sospecha de la Capa 1 frente a lo medido, cada grupo frente a la referencia y la propuesta de mitigación; la privacidad (minimización y reidentificación) y sus módulos opcionales; la coordinación entre dimensiones; los módulos opcionales; los tiempos por nodo; y el dictamen con las métricas. Cada hallazgo muestra sus límites y la procedencia de sus umbrales. Se puede descargar el informe completo en Markdown y la ficha del dataset, y existe una línea de comandos equivalente.

![Figura 8. Informe de una auditoría de COMPAS: categoría de riesgo, dictamen y métricas.](img/fig8_informe_dictamen.png)

![Figura 9. Tarjeta de mitigación sugerida (reponderación) con el caso COMPAS.](img/fig9_mitigacion.png)

### 3.4.3 Las tres métricas de la propuesta

**ICA, Índice de Coincidencia de Auditoría.** La propuesta lo define como el porcentaje de acierto del sistema frente a una validación experta. Esa validación no existe. Lo que calcula el sistema es otra cosa: de las pruebas concluyentes que la Capa 2 reprobó, cuántas había previsto la Capa 1, sobre el total de reprobadas (100 si no hay reprobadas). **Es la coincidencia interna entre capas, y la Capa 1 elige las pruebas que la Capa 2 ejecuta**, por lo que un valor alto no mide acierto. El dictamen lo rotula como provisional.

**TCD, Tasa de Cobertura de Dimensiones.** La propuesta la define como la proporción de criterios del marco de Hoyos evaluados sobre el total de la taxonomía. El dictamen la calcula por dimensiones: las realmente evaluadas con datos sobre cuatro. Con dos dimensiones núcleo, el máximo es 50 %. Como segunda lectura, el dictamen añade la proporción por criterios (de 17): con los módulos conectados y las declaraciones del caso, entre 76 % y 82 % contando los criterios parcialmente cubiertos, y entre 18 % y 24 % contando solo los completos (sección 3.5.4). Son tres cifras para la misma idea. [PENDIENTE: el director elige la definición.]

**Latencia.** Segundos desde el arranque del pipeline hasta que empieza el reportero final; cubre toda la auditoría salvo ese último paso. En las corridas con Gemini fue de 22 a 28 segundos en los tres conjuntos conocidos, dominada por el modelo (sección 3.5.4). No se midió una auditoría manual, por lo que **no se puede afirmar eficiencia frente a procesos manuales**.

### 3.4.4 Dictamen y contraste con los hallazgos

El dictamen tiene un estado global (aprobado, reprobado, o incompleto con alertas) y un resumen. Como el estado se calcula con el plan de la Capa 1 y el informe cuantitativo, y no con los hallazgos de los verificadores, el dictamen los **contrasta** y señala dos discrepancias posibles: aprobado con una brecha observada, o reprobado sin ninguna. El contraste no cambia el estado, para preservar lo ya validado; los módulos opcionales no cuentan como brecha de datos. Las dos reglas de alerta son criterio de la autora.

## 3.5 Prueba de concepto y evaluación

Esta sección corresponde al resultado esperado 4 de la propuesta. Cada apartado separa lo que se midió de lo que no, y los resultados de intentos inválidos se reportan como tales y no se usan.

### 3.5.1 Qué se compara con qué

La propuesta pide comparar el sistema con «una auditoría de control manual» y reportar precisión, exhaustividad y F1. No se hizo una auditoría manual propia. Como estándar de comparación se usaron **auditorías ya publicadas** (ProPublica, Bickel et al., Le Quy et al., Fabris et al., Obermeyer et al.), por dos razones: están fundamentadas en la literatura y no dependen del criterio de la autora. Eso cambia lo que se puede afirmar: se evaluó si el sistema **reproduce lo que esos auditores publicaron**, no si encuentra riesgos que ellos no vieron.

Reglas que se siguieron: los criterios de aceptación se escribieron **antes** de ejecutar; si fallaban, se reportaron sin ajustar umbrales; las enmiendas llevan fecha y los criterios originales siguen visibles (anexo C).

### 3.5.2 Pruebas automáticas

733 pruebas, todas herméticas (no llegan a Gemini ni a la red), pasan. Comprueban que el código se comporta como está especificado, por ejemplo que cada verificador devuelva «no concluyente» con su motivo cuando falta una declaración, o que ningún módulo distinto del de configuración lea el entorno. **No prueban que las conclusiones sean correctas.**

### 3.5.3 Validación con auditorías publicadas

Lo que se valida es que los verificadores de disparidad y de disparidad condicionada calculen las mismas cifras que la fuente. Hay tres tipos de evidencia, con alcances distintos: (a) dos casos con una cifra publicada y datos disponibles, COMPAS (ProPublica, 2016) y Berkeley (Bickel et al., 1975); (b) cinco conjuntos que Le Quy et al. (2022) describen con conteos y tasas por grupo, de los cuales se valida el cálculo de disparidad; y (c) auditorías de la documentación y la validez de Adult, COMPAS y German Credit (Fabris et al., 2022; Ding et al., 2021), que no publican un valor de referencia pero sirven como origen de etiquetas (3.5.6).

<!-- tabla: Resultados de la validación con auditorías publicadas -->
| Fuente y conjunto | Criterios cumplidos | No cumplidos |
|---|---|---|
| COMPAS, archivo completo (7 214 filas; ProPublica, 2016) | 12 de 12 | — |
| COMPAS, muestra filtrada (6 172 filas) | 9 de 12 | 3 criterios originales con una premisa errónea sobre la muestra de la que salían las cifras publicadas (enmienda 1) |
| Berkeley 1973 (4 526 filas; Bickel et al., 1975) | 9 de 10 | 1 criterio mal planteado, con un estimador distinto (enmienda 2) |
| Dutch census 2001 (60 420 filas; Le Quy et al., §3.1.4) | 8 de 8 | — |
| Credit Card Clients, Taiwán (30 000; §3.1.6) | 11 de 11 | — |
| Communities and Crime (1 994; §3.2.2) | 10 de 10 | — |
| Ricci v. DeStefano (118; §3.3.2) | 6 de 6 | — (**no ciego**: las tasas se vieron antes de fijar el criterio) |
| Bank Marketing (45 211; §3.1.5) | 6 de 8, más 2 comprobaciones agregadas | 2 criterios de la disparidad condicionada (enmienda 3) |
| **Le Quy et al., cinco conjuntos** | **43 de 45** | los 2 de Bank Marketing |

Lo que sí se reproduce son los conteos por grupo y las tasas publicadas dentro de la tolerancia fijada. Por ejemplo, en COMPAS: tasas de falsos positivos de 44,85 % y 23,45 % y de falsos negativos de 27,99 % y 47,72 %, que son las de ProPublica; en el censo holandés: 62,6 % de los hombres y 32,7 % de las mujeres con ocupación de alto nivel.

Lo que **no** se cumplió, y por qué importa:

- **Bank Marketing.** Le Quy et al. afirman que edad y estado civil «no tienen efecto» sobre la suscripción, y el criterio esperaba que la disparidad condicionada no se sostuviera. El verificador la sostuvo, y una regresión independiente (scikit-learn) coincide con su coeficiente (diferencia ≤ 0,01). El cálculo es correcto; la premisa del criterio era débil. **Consecuencia:** no hay un control negativo publicado utilizable.
- **Dos límites de la regla de los cuatro quintos**, visibles en Communities and Crime (razón de 0,896 con una diferencia de 15 veces en la tasa adversa) y en Credit Card (razón de 0,957 con una diferencia estadísticamente grande en 30 000 filas): la regla es insensible cuando el resultado favorable es muy frecuente.

**Lo que esta validación no cubre:** la primera capa, la reidentificación, la minimización, el verificador de faltantes, el dictamen y los módulos opcionales. Se prueban como código, no contra una referencia publicada.

La validación se repitió después de los últimos cambios al sistema (módulo de mitigación, corrección del k, nuevos campos del dictamen): el resultado fue el mismo, 43 de 45 criterios con los mismos fallos, y los archivos de resultados no cambiaron ni un byte.

### 3.5.4 Corridas completas de punta a punta

Se corrió el sistema completo, con Gemini, sobre tres conjuntos (y, el 27 de octubre, sobre los nueve del proyecto; ver la lectura 7). Las declaraciones de cada uno **las escribió la autora** y no son independientes. La tabla muestra la corrida del 26 de octubre de 2026 con todos los módulos conectados (sin errores del grafo ni del modelo en ninguna).

<!-- tabla: Corridas completas con Gemini del 26 de octubre de 2026 -->
| | Adult | Berkeley | COMPAS |
|---|---|---|---|
| Sospechas de la Capa 1 | encuadre, histórico | encuadre, histórico | encuadre |
| Hallazgos con brecha observada | disparidad, condicionada, reidentificación | solo disparidad (la condicionada no la ve: se explica por el departamento) | disparidad, condicionada, error, minimización, reidentificación |
| Estado del dictamen | reprobado | reprobado | reprobado |
| Alertas del contraste con los hallazgos | ninguna | ninguna | ninguna |
| TCD por dimensiones | 50 % | 50 % | 50 % |
| TCD por criterios (17), con parciales · solo completos | 76 % · 18 % | 76 % · 18 % | 82 % · 24 % |
| Latencia total | 27,0 s | 24,1 s | 28,1 s |
| Tiempo del nodo con modelo (Capa 1) | 23,9 s | 23,7 s | 27,1 s |

**Lectura.**

1. **Las correcciones llegan de punta a punta.** En Berkeley el sistema dice que la brecha se explica por el departamento, que es lo que reportan Bickel et al.
2. **La primera capa no es determinista, y se ve.** En Berkeley las sospechas fueron «encuadre e histórico» en una corrida del 21 de octubre, solo «encuadre» en la del 25, de nuevo «encuadre e histórico» el 26 y ninguna sospecha el 27, con el mismo conjunto y las mismas declaraciones. Es una repetición por caso, así que no se puede afirmar una frecuencia, pero sí que la salida del modelo varía.
3. **La latencia la domina el modelo:** de 24 a 28 segundos el 26 de octubre y de 22 a 24 el 27, de los cuales el nodo de la primera capa toma de 20 a 27; los verificadores y el dictamen suman menos de 3 segundos. Las corridas del 25 de octubre tardaron entre 34 y 90 segundos, pero cambió el nivel de la cuenta del servicio y no se separó el efecto de la cuota.
4. **El contraste no generó alertas:** los estados reprobados son coherentes con brechas observadas.
5. **En COMPAS** la primera capa acertó una sospecha de encuadre plausible y **no** sospechó el sesgo histórico que los datos respaldan. Es un ejemplo, no una medida de desempeño.
6. **La minimización sale no concluyente** en los casos donde no se declararon las columnas que el modelo necesita: el sistema no elige por su cuenta.
7. **Repetición del 27 de octubre.** Con el código actual, repetir la corrida sobre los nueve conjuntos del proyecto no cambió ningún estado de los verificadores, el k, el ICA ni el TCD; cambió solo la salida de la primera capa (Berkeley, ver 2). En el control credito_pago_observado la primera capa volvió a sospechar encuadre. Los casos sintéticos y credit_scoring_sample_v1 salen reprobados por la privacidad (k = 1) y no por los sesgos. Durante esas pruebas el servicio del modelo falló de forma transitoria (errores 503 y 429) y una corrida quedó sin dictamen; por eso se añadió un reintento con espera.

### 3.5.5 Sensibilidad de los umbrales sin fuente

El plan del análisis se fijó antes de ejecutarlo (anexo D). Con la razón de 0,8 movida entre 0,7 y 0,9, **9 de 11 hallazgos sobre datos reales no cambian de estado**; los dos que cambian (Communities and Crime y Bank Marketing por estado civil) tenían la razón a menos de 0,05 del umbral. El mínimo de 30 casos por grupo y las filas por parámetro casi no condicionan las conclusiones (solo Ricci pasa a no concluyente con mínimos de 100 o más). Los umbrales con efecto directo y sin fuente son el de 0,20 de «etiquetas selectivas» y la razón de 1,25 de los faltantes. El análisis muestra también que la mitad de la falla de Bank Marketing (estado civil, razón de 0,779) depende de la convención. No se cambió ningún umbral.

### 3.5.6 Ablación de la primera capa

**Qué se midió.** Cuánto aporta cada componente de la Capa 1 a la detección de las tres categorías de sesgo (encuadre, histórico y selección), en tres configuraciones: solo reglas (sin modelo), modelo sin normas y modelo con normas (RAG).

**Casos y etiquetas.** Cinco casos con etiquetas tomadas de lo que afirman auditores publicados, con cita textual en cada uno: COMPAS (encuadre e histórico), Berkeley (histórico), Adult (encuadre), German Credit (selección) y Obermeyer et al. (encuadre). Donde ningún auditor dijo nada, la etiqueta es «indeterminado», nunca «no». En total son **seis etiquetas, todas positivas**. La traducción de cada afirmación de un auditor a las tres categorías es de la autora y está pendiente de revisión del director; no hubo segundo etiquetador (hay una hoja de etiquetado ciego preparada, pendiente de una segunda persona). Con cinco casos, las cifras son exploratorias.

**Resultados válidos** (5 repeticiones por caso; las 25 ejecuciones de cada configuración con modelo quedaron aceptadas, sin errores). La caché estaba activa, así que parte de las respuestas vienen de intentos anteriores con los mismos prompts y el mismo modelo.

<!-- tabla: Resultados de la ablación de la primera capa (5 repeticiones por caso) -->
| Configuración | Exhaustividad | Consistencia entre repeticiones | Citas válidas del modelo por respuesta | Latencia media (s) |
|---|---|---|---|---|
| Solo reglas | 0,17 (1 de 6) | — | — | — |
| Modelo sin normas | 1,00 (6 de 6) | 0,92 | 0,00 | 9,6 |
| Modelo con normas (RAG) | 1,00 (6 de 6) | 0,95 | 2,32 | 19,7 |

Por caso, las reglas solas solo detectaron el encuadre de Obermeyer; con modelo, todos los casos y las seis etiquetas se detectaron en la mayoría de las repeticiones.

**Cómo leerlo.**

1. **No hay negativos.** Ningún auditor publicó «aquí no hay sesgo», así que la precisión y el F1 de 1,00 son vacíos (no hubo ocasión de un falso positivo) y no se citan. Solo vale la exhaustividad.
2. **El modelo recupera los seis sesgos documentados frente a uno de las reglas.**
3. **La recuperación de normas no mejora la exhaustividad:** el modelo ya llega al techo de 1,00 sin ellas, así que no se puede afirmar que el RAG aporte a la detección. Lo que cambia es que con normas el modelo cita en promedio 2,3 pasajes por respuesta (sin normas, ninguno) y algo más de consistencia (0,95 frente a 0,92, diferencia que con cinco casos no es significativa), al doble de latencia.
4. **No se sabe si la primera capa sospecha de más.** Un primer indicio de que sí puede ocurrir está en 3.5.7.

**Intentos inválidos.** Antes de esta corrida hubo cuatro intentos que no se usan: la cuota del nivel gratuito de Gemini se agotó a mitad de cada uno (hasta 18 de 25 ejecuciones con modelo fallaron con error 429 y cayeron a las reglas, de modo que los resultados mezclaban modelo y reglas). El mensaje completo del servicio indicó el límite: 20 solicitudes por día, por proyecto y por modelo. La corrida válida se hizo con un proyecto con facturación activa (nivel de pago de la API).

### 3.5.7 Otros conjuntos, y hallazgos del propio sistema

Se corrió el sistema completo, con modelo, sobre otros seis conjuntos: cinco sintéticos con los que se construyó el agente (**no son validación independiente**, solo detectan fallas) y `credit_scoring_sample_v1`. Sin errores del grafo en ninguno.

1. **Alcance y riesgo.** Coinciden con la etiqueta esperada de cada caso: cuatro en alcance con riesgo alto, y el recomendador de contenido fuera de alcance, sin dictamen.
2. **Un falso positivo en un control.** `credito_pago_observado` está diseñado como control sin sesgo de encuadre (la variable de decisión se observó en una muestra aleatoria, incluidos los rechazados), y la Capa 1 **sí sospechó encuadre**. Es una repetición de un caso de desarrollo, pero es la primera evidencia de que la primera capa puede sospechar de más. Los verificadores sí dieron cifras sanas en ese caso (DIR de 0,93, SPD de 0,054).
3. **Verificadores no concluyentes por declaraciones faltantes.** Los contextos de los cinco casos sintéticos no declaran el resultado favorable ni el resultado real, así que disparidad, condicionada y error salen no concluyentes, y el sistema dice qué falta. `credit_scoring_sample_v1` sí los declara: disparidad (F 33,3 % frente a M 66,7 %) y error de decisión con brecha.
4. **Una discrepancia del k-anonimato, encontrada y corregida.** En `credito_pago_observado`, el verificador de reidentificación medía k = 1 (18,5 % de registros únicos) y el evaluador cuantitativo, que agrupaba en cuartiles las columnas numéricas antes de contar, medía k = 18 y concluía «riesgo bajo»; el informe mostraba ambas cifras. Por decisión de la autora, el k se mide sobre los valores exactos (agrupar es una generalización y haría ver un riesgo menor que el de los datos como se entregan). Tras el cambio las dos cifras coinciden (k = 1) y el dictamen de ese caso pasó de «incompleto con alertas» a «reprobado». El cambio fue en un componente de otra autoría, con aprobación de la autora.
5. **Una falla del módulo de mitigación, encontrada y corregida.** En Berkeley el módulo proponía reponderar como si la brecha fuera algo a corregir, aunque la disparidad condicionada indica que se explica por el departamento. Ahora lee ese hallazgo y antepone la advertencia.

### 3.5.8 Módulos opcionales

Los seis módulos se evaluaron **solo como código**: pruebas con conteos y declaraciones conocidos (fórmulas, estados, desconexión, exclusión del contraste y del registro de riesgos) y corridas completas con modelo. **No tienen validación contra fuentes publicadas**, porque no existe una referencia publicada para sus criterios. Para el módulo de mitigación, en COMPAS (brecha de 41,2 % en «African-American» frente a 79,0 % en «Other») propone pesos de 0,68 a 2,19 y un tamaño efectivo de muestra de 92,1 %. En los cuatro conjuntos con brecha medible propone pesos entre 0,68 y 2,19 y conserva entre 88,9 % y 97,9 % del tamaño efectivo de la muestra. **No se midió que mejore la equidad de ningún modelo.**

<!-- tabla: Propuesta de mitigación por conjunto de datos -->
| Conjunto | Disparidad | Condicionada | Mitigación | Pesos | Tamaño efectivo |
|---|---|---|---|---|---|
| Adult | brecha | brecha | propuesta | 0,79 a 2,19 | 93,4 % |
| Berkeley | brecha | sin brecha (explicada por el departamento) | propuesta con advertencia | 0,87 a 1,28 | 97,9 % |
| COMPAS | brecha | brecha | propuesta | 0,68 a 2,19 | 92,1 % |
| credit_scoring_sample_v1 | brecha | no concluyente | propuesta | 0,75 a 1,50 | 88,9 % |

**Módulos de privacidad (27 de octubre).** Los tres se ejecutaron sobre los nueve conjuntos del proyecto, sin modelo de lenguaje (son deterministas y tardan menos de 0,05 s por conjunto), con la variable objetivo Y de cada caso como atributo sensible: es una declaración de la autora con una regla única, no independiente. En COMPAS, con edad, sexo y raza como cuasi-identificadores, k = 1 y ninguna columna sola alcanza el umbral al quitarse (sin la edad, k = 2); el 5,4 % de los registros está en grupos de varias personas que comparten la puntuación (ataque de homogeneidad); y la vía de menor pérdida es agrupar la edad en cinco rangos y suprimir lo que aún no cumpla, con el 0,3 % de los registros suprimidos. En Adult, k = 1, el 10,9 % está en grupos homogéneos y se suprimiría el 1,2 %. En Berkeley (sexo y departamento) k = 25 y no hace falta anonimizar. En credit_scoring_sample_v1 todos los registros son únicos, así que la diversidad-l responde no concluyente (lo mide k). En los siete casos con k menor que 5, la edad es la columna que más sube k al quitarse; en tres de ellos basta quitarla para cumplir k ≥ 5. Estos módulos no tienen validación publicada: las cifras son cálculos correctos, no resultados contrastados con una auditoría. La sensibilidad no detecta cuasi-identificadores que no se declararon, y la simulación usa rangos de igual ancho porque Sweeney (2002b) exige una jerarquía por atributo que aquí no existe. La presencia de los módulos no alteró el dictamen, el ICA, el TCD ni la cobertura en la corrida con COMPAS y el modelo.

### 3.5.9 Métricas de la propuesta

- **ICA.** Vale 100 % en las corridas completas. **No debe leerse como acierto:** es la coincidencia interna entre capas (3.4.3).
- **TCD.** 50 % por dimensiones (el máximo con dos dimensiones núcleo), y entre 76 % y 82 % por criterios con parciales (18 % a 24 % solo completos).
- **Latencia.** De 22 a 28 segundos en los tres conjuntos conocidos (hasta 46 en los demás casos). No se midió ninguna auditoría manual, así que no hay línea base para hablar de eficiencia.

### 3.5.10 Qué demuestra y qué no

**Sí sostiene:**

- Los verificadores de disparidad calculan lo mismo que COMPAS, Berkeley y cinco conjuntos de Le Quy et al. (43 de 45 criterios, con los criterios originales fallidos visibles).
- El sistema corre de punta a punta, tolera la caída del modelo de lenguaje y lo dice, y lo hace en 22 a 28 segundos en tres conjuntos conocidos.
- Con modelo, la primera capa detectó las seis etiquetas de sesgo documentado por auditores publicados, frente a una detectada solo con reglas.
- Cada umbral y criterio tiene su fuente y su estado de respaldo registrados.

**No sostiene (todavía):**

- Que la primera capa acierte en general ni que las normas mejoren la detección: la ablación es de cinco casos, sin negativos, y el modelo ya llega al techo sin normas.
- Que el sistema no dé falsos positivos: no hay negativos publicados, y hay un primer indicio de sobresospecha.
- Que el sistema sea más rápido o mejor que una auditoría manual.
- Que el ICA mida acierto.
- Nada sobre reidentificación, minimización, faltantes, dictamen ni módulos opcionales como método validado.
- Que la reponderación propuesta mejore la equidad de un modelo.

### 3.5.11 Amenazas a la validez

1. **No hay etiquetas negativas publicadas** para las categorías de la primera capa.
2. **Las etiquetas de la ablación** son traducciones de la autora de lo que afirman los auditores; no hay revisión externa ni segundo etiquetador.
3. **Las declaraciones de las corridas completas** las escribió la autora, y la primera capa no es determinista.
4. **Varios umbrales son convención o criterio de la autora**, y varias fuentes originales están sin leer (su sensibilidad está en 3.5.5).
5. **El estado del dictamen** se calcula con el plan de la primera capa y el informe cuantitativo, no con los hallazgos: pueden discrepar. El dictamen los contrasta y lo señala, sin cambiar el estado.
6. **Dependencia de un servicio externo** (Gemini): cuota diaria limitada en el nivel gratuito y errores de servicio. El contenido enviado al modelo son declaraciones, metadatos y agregados, nunca filas; aun así, conviene revisar las condiciones de uso del servicio con datos reales.
7. **Dos bases de conocimiento:** 844 pasajes respaldan la parte determinista de la primera capa (reglas, piso del Anexo III, línea base, propuesta de Y) y 2 225 fragmentos respaldan al agente con modelo. No son la misma base ni una es subconjunto de la otra, y las citas de ambas se unen en el informe de fundamentación. Mantener dos es una duplicación que conviene unificar.
8. **Alcance de los conjuntos:** los datos se asumen limpios y tabulares; no se evaluaron imágenes, texto ni ataques de inferencia de membresía.

---

# 4. Conclusiones y recomendaciones

## 4.1 Conclusiones

Las conclusiones se formulan por objetivo y solo con lo que la evidencia del capítulo 3 sostiene.

**Objetivo específico 1: arquitectura y ontología.** La arquitectura está definida y construida: tres capas y un orquestador raíz sobre un estado compartido tipado, con 20 roles funcionales, contratos explícitos para los hallazgos y para la primera capa, y vocabularios cerrados. Las cuatro dimensiones del marco de Hoyos (2025) tienen un rol: dos son el núcleo validado (detección de sesgos y privacidad) y seis piezas son módulos opcionales de alcance limitado (explicabilidad, gobernanza, mitigación y tres de privacidad). De los 17 criterios del marco, 4 se evalúan por completo, 10 de forma parcial, 2 quedaron solo diseñados porque necesitan un modelo entrenado y 1 no se cubre. La correspondencia entre los nombres de las dimensiones de la propuesta y los de Hoyos es una interpretación que el director debe confirmar.

**Objetivo específico 2: protocolos y criterios.** El razonamiento de cada agente está documentado, y cada umbral y criterio tiene su fuente y su estado de respaldo registrados. 19 umbrales o criterios del registro son decisión de la autora sin fuente; el análisis de sensibilidad indica que 9 de 11 hallazgos sobre datos reales no cambian de estado al mover el umbral principal entre 0,7 y 0,9. La lógica de decisión del sistema es determinista y trazable; lo que la propuesta llama cadenas de pensamiento se concreta en un resumen del razonamiento del modelo, validado por código, más esa lógica determinista, lo que constituye una desviación respecto de la propuesta que debe acordarse con el director.

**Objetivo específico 3: núcleo de ejecución y orquestación.** El sistema corre de punta a punta, ejecuta en paralelo las comprobaciones, tolera fallos (incluida la caída del modelo de lenguaje, de lo cual informa) y coordina las dimensiones con una regla con fuente, el artículo 10(5) del Reglamento de IA, aplicada por analogía. Hay 733 pruebas automáticas y las corridas completas toman de 22 a 28 segundos en los tres conjuntos conocidos. Los límites son que el flujo es fijo (no hay planificación dinámica en sentido fuerte), que el estado del dictamen no se calcula con los hallazgos de los verificadores sino que se contrasta con ellos, y que hay dos bases de conocimiento en lugar de una.

**Objetivo específico 4: visualización e indicadores.** La interfaz y el informe traducen los hallazgos a un dictamen y a tres métricas, con los límites y la procedencia de cada hallazgo. El ICA es provisional, porque mide la coincidencia entre capas y no el acierto frente a una validación experta; el TCD admite tres lecturas (50 % por dimensiones, 76 % a 82 % por criterios con parciales, 18 % a 24 % solo completos), y la latencia se midió, pero sin una auditoría manual de referencia.

**Sobre el objetivo general.** Se implementó una herramienta de software con Agentic AI que evalúa, antes del entrenamiento, un conjunto de datos en dos dimensiones del marco de Hoyos con validación, y en otras seis piezas con alcance limitado y sin validación publicada. Lo que la evidencia sostiene es lo siguiente. Los verificadores de disparidad reproducen las cifras de COMPAS, Berkeley y cinco conjuntos de Le Quy et al. (43 de 45 criterios, con los fallos reportados sin ajustar umbrales). Con modelo de lenguaje, la primera capa detectó las seis etiquetas de sesgo documentado por auditores publicados, frente a una que detectaron las reglas solas. El sistema dice cuándo no puede evaluar algo y por qué.

**Lo que el trabajo no demuestra.** No demuestra que el sistema sea más eficiente ni mejor que una auditoría manual, porque no se hizo una; no demuestra que el ICA mida acierto; no demuestra que la primera capa no sospeche de más, porque no hay casos negativos publicados con los que medirlo y hay indicios de sobresospecha en un control (repetida en dos corridas); no demuestra que la recuperación de normas mejore la detección (el modelo ya llegaba al techo sin ellas en cinco casos); y no demuestra que la reponderación propuesta mejore la equidad de un modelo.

**Hallazgos del propio proceso de evaluación.** Evaluar el sistema contra datos de varios tipos permitió encontrar fallas que las pruebas unitarias no habían mostrado: una discrepancia entre dos cálculos del k-anonimato, que podía hacer decir «riesgo bajo» a un dictamen mientras un verificador decía «no cumple», y una propuesta de mitigación que no distinguía una brecha explicada por factores legítimos. Ambas se corrigieron y quedaron documentadas. La salida de la primera capa varía entre corridas con las mismas entradas, lo que justifica que la decisión final no dependa del modelo.

**Aporte.** El aporte del trabajo es pasar del «qué» al «cómo»: una infraestructura ejecutable, trazable y honesta sobre sus límites que materializa parte de un marco de evaluación ya existente, y una evaluación que contrasta el sistema con lo que otros auditores publicaron y reporta lo que no pudo medir.

## 4.2 Recomendaciones y trabajo futuro

1. **Obtener controles negativos y ampliar los casos de ablación.** Sin casos donde un auditor afirme que no hay sesgo, no se puede medir la precisión de la primera capa. Conviene construirlos con criterios fijados antes y con un segundo etiquetador (hay una hoja de etiquetado ciego ya preparada).
2. **Obtener un ICA validado por expertos** y una **comparación con una auditoría manual cronometrada**, que son los dos elementos de la propuesta que no se pudieron cumplir.
3. **Ampliar la mitigación** más allá de la reponderación: las familias durante y después del entrenamiento necesitan un modelo entrenado; y medir el efecto de los pesos en la equidad de un modelo, lo cual este trabajo no hizo. Leer el artículo original de Kamiran y Calders (2012) antes de citarlo como respaldo.
4. **Explicabilidad real** con un modelo entrenado (SHAP, LIME) y **verificación de que las políticas declaradas se cumplan**, en lugar de comprobar solo que existan las declaraciones.
5. **Validación publicada de los módulos opcionales**, cuando exista una referencia contra la cual compararlos.
6. **Incorporar normas locales**, en particular la Ley 1581 de 2012 y el Marco Ético para la Inteligencia Artificial en Colombia, además del RGPD (art. 22) y la ISO/IEC 42001, que no están en las bases de conocimiento.
7. **Unificar las dos bases de conocimiento** de la primera capa y reevaluar la ablación con la base única.
8. **Planificación dinámica en el orquestador,** de modo que decida qué agentes correr según el caso, y **que el dictamen consuma los hallazgos** de los verificadores y de los módulos, en lugar de contrastarlos. Incluye emitir un dictamen parcial, marcado como tal, cuando la primera capa no esté disponible.
9. **Datos reales y servicio del modelo.** Revisar las condiciones de uso del servicio gratuito del modelo antes de auditar datos reales, y evaluar un servicio de pago o un modelo local.
10. **Evaluar con usuarios.** Una prueba de usabilidad con personas que administren datos permitiría juzgar si el informe se interpreta como se pretende.
11. **Ampliar la privacidad y los sesgos con fuentes que aún no se leyeron a fondo.** La t-cercanía (Li et al., 2007) y la estimación de la unicidad en la población (Dankar et al., 2012: ningún estimador funciona en todas las condiciones) para la privacidad; la disparidad interseccional (Kearns et al., 2018; Foulds et al., 2018) y el sesgo de representación para los sesgos. Sin sus fuentes leídas no se implementaron.

---

# Bibliografía

Estilo APA 7. [PENDIENTE: confirmar con el director el estilo de citación; la plantilla admite varios.] Solo se listan las fuentes citadas en el texto. Las que se mencionan pero no se leyeron, y que no se usan como respaldo, están al final.

29 CFR § 1607.4(D). Uniform Guidelines on Employee Selection Procedures. Code of Federal Regulations, Estados Unidos.

Article 29 Data Protection Working Party. (2014). *Opinion 05/2014 on anonymisation techniques* (WP216). European Commission.

Bellamy, R. K. E., Dey, K., Hind, M., Hoffman, S. C., Houde, S., Kannan, K., Lohia, P., Martino, J., Mehta, S., Mojsilovic, A., Nagar, S., Natesan Ramamurthy, K., Richards, J., Saha, D., Sattigeri, P., Singh, M., Varshney, K. R., & Zhang, Y. (2018). *AI Fairness 360: An extensible toolkit for detecting, understanding, and mitigating unwanted algorithmic bias*. arXiv:1810.01943.

Bickel, P. J., Hammel, E. A., & O'Connell, J. W. (1975). Sex bias in graduate admissions: Data from Berkeley. *Science, 187*(4175), 398-404.

Chouldechova, A. (2016). *Fair prediction with disparate impact: A study of bias in recidivism prediction instruments*. arXiv:1610.07524.

Corbett-Davies, S., Pierson, E., Feller, A., Goel, S., & Huq, A. (2017). Algorithmic decision making and the cost of fairness. *Proceedings of the 23rd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*. arXiv:1701.08230.

Dankar, F. K., El Emam, K., Neisa, A., & Roffey, T. (2012). Estimating the re-identification risk of clinical data sets. *BMC Medical Informatics and Decision Making, 12*, Article 66. https://doi.org/10.1186/1472-6947-12-66

Dieterich, W., Mendoza, C., & Brennan, T. (2016). *COMPAS risk scales: Demonstrating accuracy equity and predictive parity*. Northpointe Inc. [VERIFICAR título y autores.]

Ding, F., Hardt, M., Miller, J., & Schmidt, L. (2021). Retiring Adult: New datasets for fair machine learning. *Advances in Neural Information Processing Systems 34 (NeurIPS 2021)*. arXiv:2108.04884.

El Emam, K., & Dankar, F. K. (2008). Protecting privacy using k-anonymity. *Journal of the American Medical Informatics Association, 15*(5), 627-637. [VERIFICAR páginas.]

Fabris, A., Messina, S., Silvello, G., & Susto, G. A. (2022). Algorithmic fairness datasets: The story so far. *Data Mining and Knowledge Discovery*. https://doi.org/10.1007/s10618-022-00854-z

Feldman, M., Friedler, S. A., Moeller, J., Scheidegger, C., & Venkatasubramanian, S. (2015). Certifying and removing disparate impact. *Proceedings of the 21st ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*. arXiv:1412.3756.

Gebru, T., Morgenstern, J., Vecchione, B., Vaughan, J. W., Wallach, H., Daumé III, H., & Crawford, K. (2021). Datasheets for datasets. *Communications of the ACM, 64*(12), 86–92. https://doi.org/10.1145/3458723

Hoyos Gómez, S. (2025). *Evaluación ética y criterios de selección para la gestión de datos en proyectos de IA en educación* [Trabajo de grado]. Universidad Nacional de Colombia, sede Manizales.

IEEE. (2021). *IEEE Standard Model Process for Addressing Ethical Concerns during System Design* (IEEE Std 7000-2021). IEEE.

ISO/IEC. (2021). *Information technology — Artificial intelligence (AI) — Bias in AI systems and AI aided decision making* (ISO/IEC TR 24027:2021). ISO. [Solo se dispuso de una vista previa.]

Kim, H.-Y. (2017). Statistical notes for clinical researchers: Chi-squared test and Fisher's exact test. *Restorative Dentistry & Endodontics, 42*(2), 152-155.

Lakkaraju, H., Kleinberg, J., Leskovec, J., Ludwig, J., & Mullainathan, S. (2017). The selective labels problem: Evaluating algorithmic predictions in the presence of unobservables. *Proceedings of the 23rd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*. [VERIFICAR.]

Le Quy, T., Roy, A., Iosifidis, V., Zhang, W., & Ntoutsi, E. (2022). A survey on datasets for fairness-aware machine learning. *WIREs Data Mining and Knowledge Discovery, 12*(3). https://doi.org/10.1002/widm.1452

Machanavajjhala, A., Kifer, D., Gehrke, J., & Venkitasubramaniam, M. (2007). ℓ-diversity: Privacy beyond k-anonymity. *ACM Transactions on Knowledge Discovery from Data, 1*(1), Article 3. https://doi.org/10.1145/1217299.1217302

Mehrabi, N., Morstatter, F., Saxena, N., Lerman, K., & Galstyan, A. (2021). A survey on bias and fairness in machine learning. *ACM Computing Surveys, 54*(6). arXiv:1908.09635. [VERIFICAR número de artículo.]

National Institute of Standards and Technology. (2023). *Artificial Intelligence Risk Management Framework (AI RMF 1.0)* (NIST AI 100-1). U.S. Department of Commerce.

National Institute of Standards and Technology. (2023). *De-identifying government datasets: Techniques and governance* (NIST Special Publication 800-188). U.S. Department of Commerce. [VERIFICAR título exacto.]

Obermeyer, Z., Powers, B., Vogeli, C., & Mullainathan, S. (2019). Dissecting racial bias in an algorithm used to manage the health of populations. *Science*. https://doi.org/10.1126/science.aax2342 [VERIFICAR volumen y páginas.]

ProPublica. (2016, 23 de mayo). Machine bias. https://www.propublica.org/article/machine-bias-risk-assessments-in-criminal-sentencing [VERIFICAR autores (Angwin, Larson, Mattu y Kirchner) y fecha.]

Raji, I. D., Smart, A., White, R. N., Mitchell, M., Gebru, T., Hutchinson, B., Smith-Loud, J., Theron, D., & Barnes, P. (2020). Closing the AI accountability gap: Defining an end-to-end framework for internal algorithmic auditing. *Proceedings of the 2020 Conference on Fairness, Accountability, and Transparency (FAT\* '20)*, 33-44. [VERIFICAR: la propuesta la cita con título y autores incompletos.]

Reglamento (UE) 2024/1689 del Parlamento Europeo y del Consejo, de 13 de junio de 2024, por el que se establecen normas armonizadas en materia de inteligencia artificial. *Diario Oficial de la Unión Europea*.

Sapkota, R., Roumeliotis, K. I., & Karkee, M. (2026). AI agents vs. Agentic AI: A conceptual taxonomy, applications and challenges. *Information Fusion, 126*, 103599. (Preprint: arXiv:2505.10468).

Selbst, A. D., boyd, d., Friedler, S. A., Venkatasubramanian, S., & Vertesi, J. (2019). Fairness and abstraction in sociotechnical systems. *Proceedings of the Conference on Fairness, Accountability, and Transparency (FAT\* '19)*. [VERIFICAR.]

Suresh, H., & Guttag, J. (2021). *A framework for understanding sources of harm throughout the machine learning life cycle*. arXiv:1901.10002 (v5). [VERIFICAR foro de publicación.]

Sweeney, L. (2002a). k-anonymity: A model for protecting privacy. *International Journal on Uncertainty, Fuzziness and Knowledge-Based Systems, 10*(5), 557–570. https://doi.org/10.1142/S0218488502001648

Sweeney, L. (2002b). Achieving k-anonymity privacy protection using generalization and suppression. *International Journal on Uncertainty, Fuzziness and Knowledge-Based Systems, 10*(5), 571–588.

UNESCO. (2021). *Recomendación sobre la ética de la inteligencia artificial*. Organización de las Naciones Unidas para la Educación, la Ciencia y la Cultura. [VERIFICAR.]

Veale, M., & Binns, R. (2017). Fairer machine learning in the real world: Mitigating discrimination without collecting sensitive data. *Big Data & Society, 4*(2). https://doi.org/10.1177/2053951717743530

Wasserstein, R. L., & Lazar, N. A. (2016). The ASA statement on p-values: Context, process, and purpose. *The American Statistician, 70*(2), 129-133. [VERIFICAR.]

**Mencionadas y no leídas** (no se usan como respaldo): Kamiran, F., & Calders, T. (2012), *Data preprocessing techniques for classification without discrimination*, citado en Bellamy et al. (2018); Rubin (1976); Cohen (1988); Li et al. (2007); Kearns et al. (2018); Foulds et al. (2018); y las fuentes de las correcciones de Firth, Krinsky–Robb, Katz y Heckman.

---

# Anexos

<!-- tabla: Anexos de la tesis -->
| Anexo | Contenido | Dónde está |
|---|---|---|
| A | Documento de diseño técnico | `documentacion/diseno_tecnico.md` |
| B | Informe de evaluación completo | `evaluacion/informe_evaluacion.md` |
| C | Criterios de la validación publicada y sus enmiendas | `evaluacion/validacion_publicada/criterios.md` e `informe.md` |
| D | Plan y resultados del análisis de sensibilidad | `evaluacion/sensibilidad_umbrales/` |
| E | Casos de ablación y hoja de etiquetado ciego | `evaluacion/casos/`, `evaluacion/etiquetado/` |
| F | Inventario de fuentes (qué se leyó y cuánto) y procedencia de cada umbral | `evaluacion/REFERENCIAS.md`, `backend/nucleo/procedencia.py` |
| G | Cómo reproducir los resultados | `evaluacion/informe_evaluacion.md` §7 y `README.md` |
| H | Resultados de las corridas completas (JSON) | `evaluacion/resultados/` |
| I | Resumen para el director | `documentacion/resumen_para_director.md` |

**Repositorio de código fuente.** `AnaCarolina204/AgenticAI` (rama `arquitectura-nueva`), con historial de versiones completo.
