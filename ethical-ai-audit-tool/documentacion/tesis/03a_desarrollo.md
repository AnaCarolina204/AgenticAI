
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
