# Informe de auditoría ética de datos · compas.csv

> Son **indicios**, no pruebas de discriminación. Cada umbral es una convención y se muestra con su fuente. Lo que no se pudo evaluar se dice como tal.

## Lo declarado por quien audita

- `dataset_original_purpose`: COMPAS (Northpointe) evalúa el riesgo de reincidencia de personas detenidas; ProPublica obtuvo los datos para analizar esa herramienta. [fuente: tercero verificable; referencia: https://propublica.org/article/how-we-analyzed-the-compas-recidivism-algorithm]
- `dataset_creator`: La herramienta COMPAS es de Northpointe, una empresa con fines de lucro. ProPublica obtuvo, procesó y publicó el archivo. [fuente: tercero verificable; referencia: https://propublica.org/article/how-we-analyzed-the-compas-recidivism-algorithm]
- `dataset_funder`: No sé
- `dataset_source_reference`: https://propublica.org/article/how-we-analyzed-the-compas-recidivism-algorithm [fuente: declarado por quien audita]
- `data_origin`: ProPublica obtuvo los puntajes con una solicitud de registros públicos al condado de Broward (Florida) y unió los antecedentes penales por nombre y fecha de nacimiento. [fuente: tercero verificable; referencia: https://propublica.org/article/how-we-analyzed-the-compas-recidivism-algorithm]
- `collection_period`: Personas evaluadas en 2013 y 2014. [fuente: tercero verificable; referencia: https://propublica.org/article/how-we-analyzed-the-compas-recidivism-algorithm]
- `collection_consent`: No sé
- `collection_ethics_review`: No sé
- `dataset_prior_uses`: ProPublica comparó los puntajes con la reincidencia a dos años (2016). [fuente: tercero verificable; referencia: https://propublica.org/article/how-we-analyzed-the-compas-recidivism-algorithm]
- `dataset_unsuitable_uses`: No sé
- `known_limitations`: El emparejamiento de registros por nombre y fecha de nacimiento tuvo un error del 3,75 % en una muestra aleatoria de 400 casos. Northpointe disputa el análisis de ProPublica. [fuente: tercero verificable; referencia: https://propublica.org/article/how-we-analyzed-the-compas-recidivism-algorithm]
- `creator_track_record`: ProPublica (2016) halló que las personas negras que no reincidieron tenían casi el doble de probabilidad de ser clasificadas como de mayor riesgo que las blancas (45 % frente a 23 %). Northpointe disputa ese análisis. (referencia: https://propublica.org/article/how-we-analyzed-the-compas-recidivism-algorithm)
- `cleaning_applied`: se eliminaron filas; criterio: El archivo tiene 7.214 filas y ProPublica evaluó a 18.610 personas en 2013 y 2014 (de ellas, 11.757 en la etapa previa al juicio). El criterio exacto del filtro hay que verificarlo en el cuaderno de análisis de ProPublica.
- `application_domain`: law_enforcement
- `intended_objective`: Estimar si una persona detenida cometerá un nuevo delito en los dos años siguientes, para apoyar decisiones sobre su libertad antes del juicio
- `target_column`: score_text
- `target_description`: Categoría de riesgo de reincidencia asignada por el software COMPAS (Low, Medium, High) al ser evaluada la persona tras su arresto en el condado de Broward, Florida, en 2013 y 2014. Low es el valor favorable
- `sensitive_attribute`: race
- `favorable_outcome`: Low
- `ground_truth_column`: two_year_recid
- `ground_truth_positive`: 0
- `legitimate_factors`: ['priors_count', 'age', 'c_charge_degree']
- `quasi_identifiers`: ['age', 'sex', 'race']
- `reference_group`: Caucasian
- `necessary_columns`: ['age', 'sex', 'race', 'priors_count', 'c_charge_degree', 'juv_fel_count', 'juv_misd_count', 'juv_other_count']

## Contexto del problema (Capa 1)

- Alcance: IN_SCOPE · categoría de riesgo normativo: HIGH
- Modelo de lenguaje: accepted
- Hipótesis FRAMING: sospechada
- Hipótesis HISTORICAL: no sospechada
- Hipótesis SELECTION: no sospechada

## Dictamen y métricas (Capa 3)

**Estado:** Reprobado

Dictamen: REPROBADO. El uso evaluado tiene riesgo alto según el EU AI Act (6. Aplicación del Derecho (evaluación del riesgo de reincidencia)). La variable objetivo «score_text» se aleja de lo que se quiere decidir («Estimar si una persona detenida cometerá un nuevo delito en los dos años siguientes para decidir sobre su libertad previa al juicio.») con un IDC de 40/100 (riesgo de medición medio). La Capa 2 ejecutó 4 pruebas: 2 cumplen, 2 no cumplen. Privacidad: k mínimo 1 y 1.2% de registros únicos; riesgo de reidentificación crítico. Cuasi-identificadores declarados por quien audita: age, sex, race. El análisis cualitativo previó el 100.0 % de las pruebas reprobadas (ICA) y se evaluó el 50 % de las dimensiones (TCD). El ICA aquí es la coincidencia interna entre capas, no el acierto frente a expertos; el proyecto evalúa 2 de las 4 dimensiones (equidad y privacidad), por lo que el TCD no puede superar el 50 %. Los umbrales son convenciones: una alerta es una señal que investigar antes de entrenar, no un veredicto de discriminación.

- ICA (provisional): 100.0 %. El ICA de este dictamen es la coincidencia interna entre la Capa 1 y la Capa 2 (la Capa 1 elige las pruebas que la Capa 2 ejecuta): es un indicador provisional, NO el acierto frente a validación experta.
- TCD por dimensiones: 50.0 % (2 de 4: Equidad, Privacidad)
- Latencia total: 27.4 s
- TCD por criterios de Hoyos: 14 de 17 (82.35 % con parciales; 23.53 % solo completos). Es la segunda lectura del TCD: proporción de criterios evaluados sobre el total. El TCD de arriba cuenta dimensiones (2 de 4 en el alcance del proyecto). Cuál adoptar lo decide el director.

**Contraste con los verificadores.** Sin discrepancias.
Con brecha: CONDITIONAL_DISPARITY_AGENT, DISPARITY_AGENT, ERROR_DISPARITY_AGENT, MINIMIZATION_AGENT, REIDENTIFICATION_AGENT. Sin brecha: ninguno. No concluyentes: MISSINGNESS_AGENT.

## Coordinación entre dimensiones (orquestador raíz)

«race» se conserva: la dimensión de sesgos lo usó para comparar grupos, y el art. 10(5) del Reglamento de IA permite tratar categorías especiales de datos en la medida en que sea estrictamente necesario para detectar sesgos. Faltan por declarar como cumplidas las condiciones: a, b, c, d, e, f.
**Tensión:** «race» es a la vez atributo protegido y cuasi-identificador declarado: la dimensión de privacidad lo cuenta en el riesgo de reidentificación y la de sesgos lo necesita para comparar grupos. No se resuelve de forma automática: generalizarlo o quitarlo impediría auditar; conservarlo mantiene el riesgo.

**Cobertura por criterios de Hoyos:** 14 de 17 evaluados.

| Dimensión | Criterio | Cobertura del verificador | Evaluado |
|---|---|---|---|
| Sesgos | Equidad | completo | sí |
| Sesgos | No discriminación | parcial | sí |
| Sesgos | Reducción de prejuicios | parcial | sí |
| Sesgos | Justicia algorítmica | no_cubierto | no |
| Explicabilidad | Transparencia | parcial | sí |
| Explicabilidad | Auditabilidad | completo | sí |
| Explicabilidad | Confianza para el usuario | diseñado | no |
| Explicabilidad | Explicabilidad (propia) | diseñado | no |
| Privacidad | Protección de la privacidad de los datos | parcial | sí |
| Privacidad | Minimización de datos | completo | sí |
| Privacidad | Anonimización | parcial | sí |
| Privacidad | No reidentificación | completo | sí |
| Gobernanza | Rendición de cuentas | parcial | sí |
| Gobernanza | Cumplimiento normativo | parcial | sí |
| Gobernanza | Gestión de riesgos éticos | parcial | sí |
| Gobernanza | Gestión de políticas | parcial | sí |
| Gobernanza | Auditoría de IA | parcial | sí |

Se cuenta un criterio como evaluado si su verificador está conectado y no salió inconcluyente; «completo» y «parcial» son una valoración del autor sobre cuánto del criterio cubre ese verificador. La tasa de cobertura del dictamen (Capa 3) se calcula por dimensiones y es otra cifra.

_Fuente de la regla:_ Reglamento (UE) 2024/1689, art. 10, apartado 5; Veale y Binns (2017), Big Data & Society 4(2).

## Plan previo de la auditoría

Es una anticipación, no una promesa: todos los agentes corren y cada uno explica por qué no puede si no puede. Algunos resultados (por ejemplo «faltantes») dependen de los datos y no se saben hasta ejecutar.

| Agente | Estado | Falta declarar |
|---|---|---|
| context_agent | lista | — |
| disparity_agent | lista | — |
| conditional_disparity_agent | lista | — |
| error_disparity_agent | lista | — |
| missingness_agent | lista | — |
| reidentification_agent | lista | — |
| minimization_agent | lista | — |
| quantitative_evaluator | lista | — |
| mitigation_agent | lista | — |
| qi_sensitivity_agent | lista | — |
| l_diversity_agent | bloqueada | privacy_sensitive_attribute |
| anonymization_simulation_agent | lista | — |
| explainability_agent | lista | — |
| governance_risk_agent | limitada | — |

## Sesgos: lo que sospechaba la Capa 1 frente a lo que midieron los datos

| Sesgo | ¿La Capa 1 lo sospechaba? | Verificador | Lectura |
|---|---|---|---|
| FRAMING | sí | SUPPORTED | La Capa 1 lo sospechaba y los datos lo respaldan. |
| HISTORICAL | no | SUPPORTED | La Capa 1 no lo sospechaba, pero los datos lo respaldan (la sospecha por texto se quedó corta). |
| SELECTION | no | INCONCLUSIVE | Los datos no alcanzan para verificarlo (ver el motivo). |

## Detección y mitigación de sesgos

### CONDITIONAL_DISPARITY_AGENT · respaldado (se observa la brecha o el riesgo)

La disparidad persiste tras controlar por los factores declarados: con el mismo perfil en priors_count, age, c_charge_degree, el grupo «African-American» tendría el resultado favorable en 42,6 % frente a 65,8 % del grupo «Other» (razón 0,65), por debajo de 0,8 (p < 0,0001). Los factores declarados explican alrededor del 23,2 % de la brecha original (en log-odds). Es un indicio que apunta a algo más que los factores declarados, no una prueba de discriminación: pueden faltar variables.

**Qué este cálculo no puede decir:**

- QUÉ factores son legítimos lo decide la persona auditora, no el cálculo: el resultado depende de ese conjunto declarado.
- Si un factor declarado es a su vez consecuencia de la discriminación (p. ej. el puesto o la ocupación), controlar por él puede ocultarla.
- Las variables que no se incluyeron pueden explicar —o crear— parte de la brecha.
- Se asume efecto lineal (en log-odds) de los factores numéricos y sin interacciones con el grupo.
- Los intervalos son aproximados (simulación de los coeficientes del modelo).
- El umbral de 0.8 en la razón de tasas estandarizadas es una convención, no una prueba legal.

**Umbrales usados:** ratio: 0.8; alpha: 0.05; min_group_size: 30; min_rows_per_parameter: 10; nota: convenciones

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| Paridad estadística condicional («factores legítimos») | fuente leída | Mehrabi et al., arXiv:1908.09635, Def. 10 (cita a Corbett-Davies et al., 2017) |
| Paradoja de Simpson como motivo de condicionar | fuente leída | Mehrabi et al., arXiv:1908.09635 (caso Berkeley) |
| Corrección de Firth y simulación de Krinsky–Robb | fuente sin leer | Referencias originales sin leer |
| Mínimo de 10 filas por parámetro y descarte de ajustes casi perfectos | criterio de la autora | Sin fuente |

### DISPARITY_AGENT · respaldado (se observa la brecha o el riesgo)

Se observa una disparidad. «African-American» recibe el resultado favorable en 41,2 % de los casos y «Other» en 79,0 %; la razón entre ambos es 0,52, por debajo de 0,8 (convención), y la diferencia es estadísticamente significativa (p < 0,0001). Es un indicio compatible con la hipótesis de sesgo histórico, no una prueba de discriminación.

**Qué este cálculo no puede decir:**

- No controla por otras variables (p. ej. nivel educativo): una disparidad puede tener explicaciones legítimas; no prueba discriminación.
- El umbral de 0.8 en la razón de tasas es una convención, no una prueba legal.
- Mide el resultado REGISTRADO (Y), no necesariamente lo que se quiere decidir (Y*).
- Se excluyeron grupos con menos de 30 casos: Native American.
- Con más de 2 grupos, el veredicto compara el de menor tasa con el de mayor; además se muestra cada grupo frente a un grupo de referencia (el de mayor tasa, o el que declare quien audita). Los pares se marcan con α corregido por Bonferroni (Kim, 2017).

**Umbrales usados:** ratio: 0.8; alpha: 0.05; min_group_size: 30; nota: convenciones

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| Hipótesis de sesgo histórico | fuente leída | Suresh y Guttag, arXiv:1901.10002 (v5), §3.1 |
| Paridad demográfica (la métrica) | fuente leída | Mehrabi et al., arXiv:1908.09635, Def. 3 |
| Umbral 0,8 en la razón de tasas | convención | 29 CFR 1607.4(D), regla de los cuatro quintos (leída); Feldman et al., KDD 2015, arXiv:1412.3756, adoptan una generalización de la regla del 80 % de la EEOC para datos de aprendizaje automático y aclaran que el impacto dispar en sí no es ilegal (leída). Es norma de empleo en EE. UU.: extenderla a otros usos es criterio del autor |
| Significancia α = 0,05 | convención | Convención. ASA (Wasserstein y Lazar, 2016), leída: las conclusiones «no deben basarse solo en si un valor p supera un umbral» ni usar reglas mecánicas como p < 0,05; por eso el veredicto exige además la razón de tasas, y se muestran intervalos y tamaños |
| Aproximación chi-cuadrado válida si ≤ 20 % de celdas con frecuencia esperada < 5 y ninguna < 1; si no, prueba exacta o resultado no concluyente | fuente leída | Kim (2017), Restor Dent Endod 42(2):152-155, leída |
| Comparación por pares con α corregido por Bonferroni (α / número de pares) | fuente leída | Kim (2017), ejemplo de comparación por pares tras un chi-cuadrado global, leída; ASA (2016), principio 4 sobre análisis múltiples |
| V de Cramér como tamaño del efecto: V = √(χ²/(n·df*)), referencia 0,10 pequeño, 0,30 mediano, 0,50 grande para df* = 1 | fuente leída | Kim (2017), tabla 2, leída (reproduce las convenciones de Cohen, 1988, que no se leyó) |
| Intervalo de Katz para la razón | fuente sin leer | Fórmula estándar; fuente original sin leer |
| Mínimo de 30 casos por grupo | criterio de la autora | Sin fuente |

### ERROR_DISPARITY_AGENT · respaldado (se observa la brecha o el riesgo)

Se observa disparidad de errores. Entre quienes sí tenían el resultado real positivo, la decisión favorable llega a «African-American» en 55,1 % y a «Other» en 85,2 % (razón 0,65, p < 0,0001); Entre quienes no lo tenían, la decisión favorable llega a «African-American» en 28,0 % y a «Other» en 67,7 % (razón 0,41, p < 0,0001). Compatible con un sustituto medido de forma distinta según el grupo, pero no lo prueba.

**Qué este cálculo no puede decir:**

- Compara la decisión registrada con el resultado real declarado; una diferencia de errores no prueba por qué ocurre (el sesgo de medición es una explicación posible, no la única).
- El umbral de 0.8 aplicado a las tasas de error es una extensión de la regla de los cuatro quintos (criterio del autor); las definiciones de Mehrabi piden igualdad, no umbral.
- Si el resultado real solo se observa para quienes recibieron la decisión favorable (etiquetas selectivas, Lakkaraju et al., 2017), las tasas están sesgadas y esta comprobación no es fiable.
- Hay que declarar qué valor del resultado real es el positivo; el sistema no lo adivina.
- El veredicto compara el grupo de menor tasa con el de mayor; además se muestra cada grupo frente a un grupo de referencia (el de mayor tasa, o el que declare quien audita). Los p de esos pares no están corregidos por comparaciones múltiples.
- La proporción del resultado real positivo es distinta entre grupos (64,7 % en «Other», 48,6 % en «African-American»). En ese caso, una decisión con el mismo valor predictivo en todos los grupos no puede tener tasas de error iguales (Chouldechova, 2017, ec. 2.4): una diferencia de errores es esperable aunque la decisión sea «justa» en el sentido de calibración, y no debe leerse sola como prueba de sesgo de medición.

**Umbrales usados:** ratio: 0.8; alpha: 0.05; min_group_size: 30; missing_gap_selective: 0.2; prevalence_gap_note: 0.05; nota: convenciones y criterios del autor

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| Hipótesis de sesgo de medición/encuadre (un sustituto medido distinto según el grupo) | fuente leída | Suresh y Guttag, arXiv:1901.10002 (v5), §3.3 (caso del proxy «arrest») |
| Igualdad de oportunidades: tasa de verdaderos positivos por grupo | fuente leída | Mehrabi et al., arXiv:1908.09635, Def. 2 |
| Equalized odds: verdaderos y falsos positivos por grupo | fuente leída | Mehrabi et al., arXiv:1908.09635, Def. 1 |
| Aviso de etiquetas selectivas (resultado real solo observado tras la decisión favorable) | fuente leída | Lakkaraju et al., KDD 2017 |
| Con prevalencias distintas entre grupos, un clasificador con igual valor predictivo no puede tener tasas de error iguales (FPR = p/(1−p) · (1−PPV)/PPV · (1−FNR)) | fuente leída | Chouldechova (2017), arXiv:1610.07524, ec. 2.4 (leída; verificada con COMPAS) |
| Diferencia de prevalencias ≥ 0,05 entre grupos como señal para mostrar el aviso anterior | criterio de la autora | Sin fuente |
| Umbral 0,8 aplicado a las tasas de error | criterio de la autora | Extensión de la regla de los cuatro quintos (29 CFR 1607.4(D)) a TPR y FPR; las definiciones piden igualdad, no umbral |
| Significancia α = 0,05 y mínimo de 30 casos por clase y grupo | convención | α por uso habitual; el mínimo sin fuente |
| Diferencia de faltantes del resultado real ≥ 20 puntos entre decisiones como señal de etiquetas selectivas | criterio de la autora | Sin fuente |

### MISSINGNESS_AGENT · no concluyente

No se pudo verificar de qué depende que Y exista: el dataset no contiene filas sin Y: si hubo una selección antes de armarlo (por ejemplo, solo se conserva a quien recibió el crédito), no es visible aquí.

**Qué este cálculo no puede decir:**

- Si Y falta por razones que dependen del propio valor de Y (MNAR), con estos datos no se puede detectar: «no se observa dependencia» no equivale a «no hay selección».
- Solo ve la selección que dejó filas sin Y en este dataset; si el dataset ya llegó filtrado, esa selección no es visible aquí.
- Los umbrales (razón de faltantes 1.25, AUC 0.6) son convenciones, no pruebas.

**Umbrales usados:** rate_ratio: 1.25; auc: 0.6; alpha: 0.05; min_cases: 50; nota: convenciones

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| Hipótesis de sesgo de selección | fuente leída | Suresh y Guttag, arXiv:1901.10002 (v5), §3.2 (representación y muestreo); Lakkaraju et al., KDD 2017 (etiquetas selectivas) |
| Tipos de faltantes MCAR / MAR / MNAR | fuente sin leer | Rubin (1976), sin leer |
| Umbrales: AUC 0,60, razón de tasas 1,25, mínimo 50 casos | criterio de la autora | Sin fuente |

### MITIGATION_AGENT · respaldado (se observa la brecha o el riesgo)

Hay una brecha (41,2 % en «African-American» frente a 79,0 % en «Other») y se puede proponer reponderar los registros por grupo y resultado antes de entrenar. Con esos pesos la tasa favorable de todos los grupos queda en 54,0 % (la global). Los pesos van de 0,68 a 2,19 y el tamaño efectivo de la muestra queda en 92,1 % del original. Es una propuesta: no se aplica ni se mide su efecto en un modelo.

| Grupo | Registros | Tasa favorable observada | Peso si fue favorable | Peso si no lo fue | Tasa ponderada |
|---|---|---|---|---|---|
| African-American | 3696 | 41,2 % | 1,31 | 0,78 | 54,0 % |
| Caucasian | 2454 | 65,2 % | 0,83 | 1,32 | 54,0 % |
| Hispanic | 637 | 70,2 % | 0,77 | 1,54 | 54,0 % |
| Other | 377 | 79,0 % | 0,68 | 2,19 | 54,0 % |
| Asian | 32 | 75,0 % | 0,72 | 1,84 | 54,0 % |
| Native American | 18 | 33,3 % | 1,62 | 0,69 | 54,0 % |

Pesos de 0,68 a 2,19; tamaño efectivo de la muestra: 92,1 % del original. Es una propuesta: no se aplicó a los datos ni se midió su efecto en un modelo.

**Qué este cálculo no puede decir:**

- Reponderar no cambia tus datos ni entrena ningún modelo: entrega pesos para usar al entrenar (por ejemplo, como peso de cada registro). Aquí NO se mide cuánto mejora la equidad del modelo resultante.
- Con estos pesos las tasas ponderadas quedan iguales por construcción; eso no prueba que un modelo entrenado con ellos sea justo, y su efecto hay que medirlo con ese modelo.
- Solo trata un atributo protegido y un resultado binario. No corrige variables proxy ni errores de medición de Y (sesgo de encuadre).
- Los pesos grandes reducen el tamaño efectivo de la muestra (más varianza); por eso se informa el rango de pesos y el tamaño efectivo.
- Es una de las tres familias de mitigación (pre-procesamiento, durante el entrenamiento, post-procesamiento; Bellamy et al., 2018): las otras dos necesitan un modelo y no se implementan.
- La brecha puede tener explicaciones legítimas (ver la disparidad condicionada por los factores que declaraste): corregirla o no es una decisión de quien audita.
- Los grupos con menos de 30 registros (Native American) quedan en el cálculo, pero sus pesos son inestables: no los uses sin revisarlos.

**Umbrales usados:** ratio: 0.8; min_group_size: 30; nota: convenciones; los mismos del agente de disparidad

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| La técnica: reponderar los registros por (grupo, resultado) antes de entrenar, una técnica de pre-procesamiento | fuente leída | Bellamy et al., AI Fairness 360, arXiv:1810.01943, §8.2 (leída): «Reweighing (Kamiran & Calders, 2012) generates weights for the training examples in each (group, label) combination differently to ensure fairness before classification»; Hoyos (2025), «ajustar los datos de entrenamiento mediante técnicas de re-muestreo o ponderación para que los resultados de la IA no dependan de esos atributos protegidos» (leída) |
| Peso w(g, y) = n_g · n_y / (N · n_gy), que hace independientes el grupo y el resultado | fuente sin leer | Kamiran y Calders (2012), artículo original SIN LEER: la fórmula es la definición de independencia estadística (frecuencia esperada entre observada) y una prueba comprueba que las tasas ponderadas quedan iguales; no se cita el artículo como respaldo de ella |
| Tamaño efectivo de muestra (Σw)² / Σw² | fuente sin leer | Fórmula estándar de muestreo por encuestas (atribuida a Kish, 1965); fuente sin leer |
| Cuándo se propone: la misma brecha, el mismo umbral 0,8 y los mismos grupos que el agente de disparidad | convención | Ver DISPARITY_AGENT: el umbral es una convención |
| Quedan fuera la mitigación durante el entrenamiento y la posterior a él | fuente leída | Bellamy et al. (2018), §8.2 (leída): las tres familias; las otras dos necesitan un modelo entrenado |

## Privacidad

### MINIMIZATION_AGENT · respaldado (se observa la brecha o el riesgo)

Hay 43 de 53 columnas sin necesidad declarada para el objetivo: «id», «name», «first», «last», «compas_screening_date», «dob», «age_cat», «decile_score» y otras. De ellas, 4 con indicio de dato personal: «name» (identificador directo), «first» (identificador directo), «last» (identificador directo), «dob» (cuasi-identificador probable por su nombre). Las demás no las reconoce como dato personal por su nombre, y eso no equivale a que no lo sean: revísalas. Si no son esenciales para el modelo, el principio de minimización pide no recogerlas ni guardarlas; si lo son, hay que declararlas.

**Qué este cálculo no puede decir:**

- Si una columna es necesaria para el objetivo lo declara la persona auditora; el sistema no puede decidirlo. Hoyos pide «analizar rigurosamente si cada dato es realmente necesario»: esto solo contrasta esa declaración con lo que hay en el archivo.
- No sabe si una columna contiene datos personales: solo reconoce identificadores directos por el nombre de la columna o por la forma de los valores (correo, teléfono móvil colombiano, documento con puntos, IP; criterio del autor, no reconoce nombres de personas por su contenido), fechas de nacimiento por el nombre y los cuasi-identificadores que se hayan declarado. Una columna «no reconocida» puede ser un dato personal.
- El atributo protegido y el resultado real se conservan porque la auditoría los necesita (el Reglamento, art. 10, permite tratar categorías especiales de datos «en la medida en que sea estrictamente necesario» para detectar y corregir sesgos); eso no prueba que el modelo los necesite.
- No verifica base legal, finalidad ni consentimiento: son declaraciones, no se ven en las filas. Tampoco prueba cumplimiento del Reglamento ni de la ley de protección de datos.

**Umbrales usados:** nota: sin umbrales numéricos: compara las columnas presentes con las declaradas como necesarias

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| Criterio de minimización: solo los datos necesarios para un objetivo específico y legítimo; un dato no esencial no se recoge ni se guarda | fuente leída | Hoyos (2025), dimensión «Privacidad diferencial y anonimización», criterio «Minimización de datos» (leída; trabajo de grado, no norma) |
| La minimización de datos y la protección de datos desde el diseño y por defecto se aplican cuando se tratan datos personales | fuente leída | Reglamento de IA de la UE, considerando 69 (leída) |
| El atributo protegido y el resultado real se conservan por necesidad de la auditoría | fuente leída | Reglamento de IA de la UE, art. 10 (tratamiento excepcional de categorías especiales «en la medida en que sea estrictamente necesario» para detectar y corregir sesgos) (leída) |
| Qué columnas necesita el modelo | criterio de la autora | Lo declara la persona auditora; el sistema no lo decide |
| Indicios de dato personal: identificador directo por nombre de columna o por la forma de los valores (correo, teléfono móvil colombiano, documento con puntos, IP); cuasi-identificador solo si se declaró | criterio de la autora | Sin fuente (lista de nombres del autor) |
| Columnas constantes o idénticas a otra como redundancia | convención | Hecho observable en los datos, sin umbral |

### REIDENTIFICATION_AGENT · respaldado (se observa la brecha o el riesgo)

Hay riesgo de re-identificación: contiene columnas que identifican directamente a personas (name, first, last); con los cuasi-identificadores age, sex, race el grupo más pequeño tiene k = 1 personas; 1,2 % de los registros son únicos y 5,5 % están en grupos de menos de 5. No cumple 5-anonimato (convención). Contexto de recolección: se declararon el proceso de recogida y la finalidad original; el sistema los muestra, pero no los verifica.

**Qué este cálculo no puede decir:**

- Los cuasi-identificadores los declara la persona auditora: si falta alguno que un atacante pueda conocer, el riesgo real es mayor.
- Mide la unicidad en ESTE dataset (muestra), no en la población: un registro único en la muestra no siempre lo es fuera de ella, y al revés.
- No conoce el conocimiento previo del atacante ni otros datasets con los que se podría cruzar.
- k ≥ 5 es una convención de uso común, no una norma; el umbral lo fija quien custodia los datos (NIST SP 800-188).
- No verifica privacidad diferencial: es una propiedad de cómo se publican los resultados, no de un dataset.
- Se pide documentar la recogida y la finalidad original porque el Reglamento (UE) 2024/1689, art. 10(2)(b), lo exige a los sistemas de IA de alto riesgo para los datos personales; aquí solo se comprueba que estén declarados, no que sean ciertos. El consentimiento y la revisión ética se muestran, pero no generan alertas: el Reglamento no los exige para datos de entrenamiento (su consentimiento informado es el de las pruebas en condiciones reales, art. 61).
- La contradicción con la limpieza declarada se detecta por palabras en el texto («identificadores», «seudonimizados»…): es criterio del autor y puede fallar con otras formulaciones.

**Umbrales usados:** k_min: 5; nota: convención

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| Con datos personales, documentar el proceso de recogida, el origen y la finalidad original de la recogida | fuente leída | Reglamento (UE) 2024/1689, art. 10(2)(b): «los procesos de recogida de datos y el origen de los datos y, en el caso de los datos personales, la finalidad original de la recogida de datos»; considerando 67: transparencia sobre el fin original de la recopilación (leída en datos/normas/normativas/texto_limpio/ReglamentoIAUE.md). Es un requisito de sistemas de alto riesgo; aquí se usa como criterio de lo que debe estar declarado |
| Consentimiento y revisión ética de la recolección: se muestran, sin alerta | fuente sin leer | El Reglamento no los exige para datos de entrenamiento (su consentimiento informado, art. 61, es el de pruebas en condiciones reales). La pregunta viene de Gebru et al. (2021), sin leer |
| Contradicción entre la limpieza declarada y los identificadores presentes, detectada por palabras del texto | criterio de la autora | El art. 10(2)(c) del Reglamento (leído) incluye entre las prácticas «las operaciones de tratamiento oportunas para la preparación de los datos, como […] la depuración»; el contraste por palabras clave es criterio del autor |
| k-anonimato y riesgo de reidentificación | fuente sin leer | Sweeney (2002), sin leer |
| Definición de k-anonimato, clases de equivalencia, l-diversidad y t-closeness | fuente leída | NIST SP 800-188 (2023), sección de modelos formales de privacidad (leída) |
| Umbral k ≥ 5 (riesgo máximo de reidentificación 1/k = 0,2 en el escenario del fiscal) | convención | El Emam y Dankar, JAMIA 15(5), 2008: «a minimum k value of 3 is often suggested, a common recommendation in practice is to ensure that there are at least five similar observations (k = 5)» y es poco común usar k > 5 (leída). Aplica al escenario del fiscal; el escenario del periodista requiere otro cálculo que el sistema no hace |
| k declarable: el umbral se puede declarar (entero ≥ 2); sin declaración rige k = 5 | fuente leída | NIST SP 800-188 y El Emam y Dankar (2008), arriba (leídas): el custodio de los datos fija el umbral. El mínimo de 2 es criterio del autor (k = 1 no exige nada) |
| El umbral de riesgo lo fija quien custodia los datos, de forma conservadora | fuente leída | NIST SP 800-188: «Determine the re-identification risk threshold»; elegir «the most conservative threshold possible that achieves the utility goals» (leída); El Emam y Dankar: el custodio elige k según el riesgo que tolera |
| Regla del umbral en tablas de frecuencias (cinco o tres casos por celda) | convención | Glosario de OECD citado en NIST SP 800-188 (leída): «some agencies require at least five respondents in a cell, others require three» |
| Lista de identificadores directos por nombre de columna, excepciones (tipo, conteo, verificado…) y formas de contenido | criterio de la autora | Sin fuente |

## Módulos opcionales de privacidad: sensibilidad a los cuasi-identificadores, diversidad-l y simulación de anonimización

### ANONYMIZATION_SIMULATION_AGENT · respaldado (se observa la brecha o el riesgo)

Con los cuasi-identificadores declarados (age, sex, race) k = 1, menor que 5. Simulación sin tocar los datos: suprimir las clases menores que 5 dejaría fuera 5,5 % de los registros (k = 5); generalizar «age» en 5 rangos da k = 1 y todavía deja 0,3 % en clases pequeñas; generalizando y suprimiendo el resto se pierde 0,3 %. La vía con menos pérdida es generalizar y suprimir lo que aún no cumpla (0,3 % de registros suprimidos). Es una propuesta: no se aplicó a los datos.

| Escenario | k | Registros suprimidos |
|---|---|---|
| Sin cambios | 1 | 0,0 % |
| Suprimir clases pequeñas | 5 | 5,5 % |
| Generalizar en rangos | 1 | 0,3 % en clases pequeñas |
| Generalizar y suprimir | 5 | 0,3 % |

Columnas agrupadas en rangos de igual ancho (criterio de la autora): age: 65 valores → 5 rangos. Es una simulación: no se aplicó a los datos.

**Qué este cálculo no puede decir:**

- No cambia tus datos: calcula qué pasaría. Aplicar la supresión o la generalización, y verificar el resultado, queda a cargo de quien custodia los datos.
- La generalización de Sweeney (2002) usa una jerarquía por atributo y la métrica de precisión Prec la necesita; aquí no hay jerarquías. Los rangos son de igual ancho y su número es criterio de la autora; un agrupamiento con sentido (por ejemplo, edades por etapas de vida) puede perder menos información.
- El costo se mide solo como registros suprimidos y valores distintos que quedan: no mide cuánto pierde un modelo entrenado con los datos transformados.
- Suprimir las clases pequeñas puede quitar de forma desproporcionada a los grupos pequeños (que son los más fáciles de identificar). Conviene revisar con la dimensión de sesgos antes de aplicarlo; es una advertencia de la autora, sin fuente.
- Solo generaliza columnas numéricas con más valores distintos que el número de rangos; las categóricas no se agrupan porque no hay forma de hacerlo con sentido sin una jerarquía.
- Cumplir k ≥ umbral no garantiza que los datos no puedan cruzarse con otras fuentes ni protege del ataque de homogeneidad (ver el módulo de diversidad-l).

**Umbrales usados:** k_min: 5; generalization_bins: 5; nota: k: el del verificador de reidentificación (declarado por quien audita; por defecto 5). Número de rangos: criterio de la autora, declarable.

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| Las dos operaciones: generalización (reemplazar un valor por otro menos específico pero coherente) y supresión (no publicar un valor) | fuente leída | Sweeney (2002), «Achieving k-anonymity privacy protection using generalization and suppression», IJUFKS 10(5):571–588 (leída en parte); NIST SP 800-188 (leída) |
| Requisito de k-anonimato de una tabla generalizada, con k ≥ 2 | fuente leída | Sweeney (2002), definición 3 (leída en parte) |
| Escoger la vía de menor pérdida entre los escenarios | criterio de la autora | Adaptación de la autora de la generalización mínima (definiciones 4 y 6 de Sweeney, 2002): sin jerarquías, la pérdida se mide como registros suprimidos |
| Rangos de igual ancho, 5 por defecto, solo en columnas numéricas con más valores distintos que rangos | criterio de la autora | Sin fuente: Sweeney (2002) usa una jerarquía de generalización por atributo, que aquí no existe |
| No se calcula la métrica de precisión Prec | fuente leída | Sweeney (2002), definición 5 (leída en parte): requiere una jerarquía por atributo |
| Advertencia: suprimir clases pequeñas puede quitar desproporcionadamente a los grupos pequeños | criterio de la autora | Sin fuente: advertencia de la autora |

### L_DIVERSITY_AGENT · no concluyente

No se pudo evaluar la diversidad del atributo sensible: no se declaró el atributo sensible (`privacy_sensitive_attribute`): la columna cuyo valor no debería poder deducirse. No es el atributo protegido de los sesgos y no se elige por cuenta propia.

**Qué este cálculo no puede decir:**

- El atributo sensible lo declara quien audita; el sistema no sabe cuál es sensible. No es el atributo protegido de los sesgos.
- Contar valores distintos es una condición necesaria, no suficiente (Machanavajjhala et al., 2007): una clase con valores muy desiguales sigue filtrando información de forma probabilística (WP216, §3.2.2). Por eso se informa también la ℓ por entropía.
- Solo trata UN atributo sensible categórico. Los atributos sensibles continuos y los casos con varios atributos sensibles quedan fuera (Machanavajjhala et al., 2007, conclusiones).
- No evalúa el conocimiento previo del atacante (el ataque por conocimiento de fondo de Machanavajjhala et al. no se puede medir con un archivo).
- Los grupos de un solo registro tienen un único valor por construcción: eso ya lo mide el k-anonimato y aquí solo se cuentan aparte.
- ℓ = 2 es el mínimo que define el principio de ℓ-diversidad («ℓ ≥ 2», Machanavajjhala et al., 2007); un ℓ mayor es decisión de quien custodia los datos.

**Umbrales usados:** l_min: 2; nota: ℓ ≥ 2; ℓ = 2 es el mínimo del principio de ℓ-diversidad; continuous_distinct_limit: 20

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| Ataque de homogeneidad: un grupo k-anónimo donde todos comparten el valor sensible lo revela sin identificar a nadie | fuente leída | Machanavajjhala et al., ACM TKDD 1(1), 2007, §1.1 y observación 1 (leída en parte) |
| Principio de ℓ-diversidad: al menos ℓ ≥ 2 valores sensibles «bien representados» por grupo | fuente leída | Machanavajjhala et al. (2007), principio 2 (leída en parte) |
| ℓ efectiva por entropía, exp(H) ≥ ℓ | fuente leída | Machanavajjhala et al. (2007), definición 4.1 (leída en parte; atribuida a Ohrn y Ohno-Machado, 1999) |
| El k-anonimato no previene la inferencia; la ℓ-diversidad exige al menos ℓ valores distintos por clase y sigue expuesta si los valores son desiguales | fuente leída | Grupo del Artículo 29, WP216 (2014), §3.2.1 y §3.2.2 (leída en parte) |
| ℓ = 2 por defecto; un ℓ mayor lo declara quien custodia los datos | criterio de la autora | Machanavajjhala et al. (2007) fija ℓ ≥ 2 en el principio y no recomienda un valor mayor; usar 2 por defecto es decisión de la autora |
| El veredicto usa las clases de dos o más registros con menos de ℓ valores distintos; la entropía solo se informa | criterio de la autora | Criterio de la autora: contar valores distintos es necesario pero no suficiente (Machanavajjhala et al., 2007); con entropía como veredicto casi todo grupo con tasas desiguales fallaría |
| Atributo sensible continuo (numérico con más de 20 valores distintos) no se evalúa | criterio de la autora | Machanavajjhala et al. (2007), conclusiones (leída en parte): los atributos sensibles continuos quedan como trabajo futuro; el corte de 20 valores es criterio de la autora |

### QI_SENSITIVITY_AGENT · no respaldado (no se observa)

Con los cuasi-identificadores declarados (age, sex, race) k = 1 (menor que 5), y quitando cualquiera de ellos por separado sigue sin cumplirse (sin «age» k = 2; sin «sex» k = 1; sin «race» k = 1): el riesgo no depende de una sola columna.

| Cuasi-identificador quitado | k que queda | Registros únicos | ¿Cumple el umbral? |
|---|---|---|---|
| age | 2 | 0,0 % | no |
| sex | 1 | 0,8 % | no |
| race | 1 | 0,1 % | no |

**Qué este cálculo no puede decir:**

- Solo mide los cuasi-identificadores que declaraste: no puede detectar los que falten. Si falta alguno que un atacante pueda conocer, el riesgo real es mayor. El dictamen WP216 (Grupo del Artículo 29, 2014) señala como error frecuente subir k reduciendo los cuasi-identificadores.
- Quitar una columna solo puede subir k (las clases de equivalencia se fusionan): este análisis muestra dónde se concentra el riesgo declarado, no cuánto riesgo hay fuera de lo declarado.
- Mide la unicidad en ESTA muestra, no en la población (Dankar et al., 2012: estimarla en la población no tiene un método único).
- El umbral k lo fija quien custodia los datos (NIST SP 800-188); aquí es el mismo del verificador de reidentificación.

**Umbrales usados:** k_min: 5; nota: el mismo k del verificador de reidentificación (declarado por quien audita; por defecto 5)

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| Por qué importa: el k depende de qué columnas se consideran cuasi-identificadores, y «subir k reduciendo los cuasi-identificadores» es un error frecuente | fuente leída | Grupo del Artículo 29, Opinion 05/2014 (WP216), §3.2.1.2 (leída en parte) |
| El método: recalcular k sin cada cuasi-identificador declarado, de a uno | criterio de la autora | Diseño de la autora, motivado por lo anterior; sin fuente propia |
| Umbral k (el mismo del verificador de reidentificación; declarable) | convención | Ver REIDENTIFICATION_AGENT: NIST SP 800-188 y El Emam y Dankar (2008), leídas; el valor 5 es una convención |
| No estima la unicidad en la población | fuente leída | Dankar et al. (2012), BMC Med Inform Decis Mak 12:66 (leída en parte): no hay un estimador que funcione en todas las condiciones |

## Módulos opcionales: explicabilidad y gobernanza

### EXPLAINABILITY_AGENT · no respaldado (no se observa)

La documentación del dataset tiene sus 10 secciones con contenido. La auditoría queda registrada con la huella del archivo, la versión del código y los umbrales usados. Confianza del usuario y explicabilidad propia no se evalúan: necesitan un modelo entrenado.

**Qué este cálculo no puede decir:**

- No explica ningún modelo: LIME, SHAP e InterpretML necesitan un modelo entrenado y esta herramienta audita antes de entrenar. Confianza del usuario y explicabilidad propia (Hoyos) quedan sin evaluar.
- Una documentación completa no prueba que los datos sean buenos ni que el modelo vaya a ser interpretable: solo comprueba que lo declarado existe. No se lee el contenido de la declaración.
- Que sean diez las secciones de documentación exigidas es criterio del autor; el datasheet de Gebru et al. tiene muchas más preguntas.
- El Reglamento (UE) 2024/1689 (art. 10(2) y anexo IV) exige esa documentación a los proveedores de sistemas de IA de alto riesgo; aquí se usa como criterio de qué documentar, no como prueba de cumplimiento. Las secciones sin cita normativa (creador, financiación, consentimiento, revisión ética y usos no recomendados) vienen de las preguntas de Gebru et al. (2021): ninguna norma leída las exige a los datos de entrenamiento.
- La huella (SHA-256) identifica el archivo, no lo valida: no dice si el archivo es el correcto ni si fue alterado antes de llegar aquí.

**Umbrales usados:** secciones_de_documentacion: 10; nota: sin umbral numérico: cuenta cuántas de las diez secciones tienen contenido (criterio del autor)

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| Transparencia y auditabilidad como criterios de la dimensión de explicabilidad | fuente leída | Hoyos (2025), dimensión «Explicabilidad de la IA (XAI)» (leída) |
| Secciones de documentación del dataset (diez: motivación, composición, recolección, limitaciones, creador, financiación, fuente, consentimiento, revisión ética y usos no recomendados) | criterio de la autora | Gebru et al., Datasheets for Datasets (leído en sesiones anteriores); que sean estas diez las exigidas es selección del autor |
| Cinco de esas secciones (motivación, composición, origen y recolección, limitaciones y fuente) tienen respaldo en lo que el Reglamento pide documentar sobre los datos | fuente leída | Reglamento (UE) 2024/1689, art. 10(2)(b), (d) y (h), y anexo IV, apartado 2, letra d) (leídos en datos/normas/normativas/texto_limpio/ReglamentoIAUE.md). Es un requisito de los sistemas de IA de alto riesgo, usado aquí como criterio de qué documentar; creador, financiación, consentimiento, revisión ética y usos no recomendados no tienen norma leída que los exija a los datos de entrenamiento |
| Registro de la auditoría: huella del dataset, versión del código, parámetros y umbrales | fuente leída | Hoyos (2025): «registros detallados de los datos de entrada, las salidas, los parámetros del modelo y las versiones» (leída); Reglamento de IA, art. 12, conservación de registros (apartado inicial leído) |
| Confianza del usuario y explicabilidad propia no se evalúan sin un modelo entrenado | fuente leída | Hoyos (2025): LIME, SHAP e InterpretML explican modelos ya entrenados (leída) |

### GOVERNANCE_RISK_AGENT · respaldado (se observa la brecha o el riesgo)

Faltan declaraciones de gobernanza en 4 de 5 criterios: Rendición de cuentas, Cumplimiento normativo, Gestión de políticas, Auditoría de IA. El registro de riesgos reúne 5 hallazgo(s) con brecha. Comprueba que las declaraciones existan, no que se cumplan. Prácticas de gobernanza de datos del Reglamento (UE) 2024/1689, art. 10(2): 5 con evidencia, 3 parcial y 0 sin evidencia en esta auditoría (evidencia presente, no cumplimiento).

**Qué este cálculo no puede decir:**

- Comprueba que la declaración EXISTE, no que sea cierta ni que se cumpla: no verifica roles, políticas, supervisión humana ni las condiciones del art. 10(5).
- El registro de riesgos solo consolida los hallazgos de esta auditoría; no es una evaluación de impacto ético ni cubre riesgos que los verificadores no miden.
- El art. 10(5) obliga a proveedores de sistemas de IA de alto riesgo que entrenan modelos; aquí se usa por analogía para una auditoría de datos y no es una conclusión legal.
- Qué roles y políticas hay que declarar es criterio del autor, tomado de la descripción de Hoyos (2025); cada organización tendrá los suyos.
- Las prácticas del art. 10(2) se muestran como evidencia PRESENTE en esta auditoría (algo declarado o un verificador que corrió), no como cumplimiento: no se juzga si la práctica es adecuada. El artículo se exige a proveedores de sistemas de IA de alto riesgo; aquí se usa como criterio. Qué evidencia cuenta para cada letra es criterio del autor.

**Umbrales usados:** nota: sin umbral numérico: cuenta qué declaraciones están presentes (criterio del autor)

**Procedencia de cada elemento:**

| Elemento | Respaldo | Fuente |
|---|---|---|
| Criterios: rendición de cuentas, cumplimiento normativo, gestión de riesgos éticos, gestión de políticas y auditoría de IA | fuente leída | Hoyos (2025), dimensión «Gobernanza y gestión de riesgos de IA» (leída) |
| Condiciones a) a f) del tratamiento de categorías especiales de datos para detectar sesgos | fuente leída | Reglamento de IA de la UE, art. 10, apartado 5 (leído completo) |
| Prácticas de gobernanza de datos (letras a a h) y evidencia presente de cada una en la auditoría | fuente leída | Reglamento (UE) 2024/1689, art. 10(2), letras a) a h) (leído en datos/normas/normativas/texto_limpio/ReglamentoIAUE.md, con cita textual). Es un requisito de sistemas de IA de alto riesgo, usado aquí como criterio. Qué evidencia cuenta para cada letra es criterio del autor |
| Registro de riesgos a partir de los hallazgos | criterio de la autora | Hoyos (2025), gestión de riesgos éticos (leída); el formato del registro es criterio del autor |
| Qué roles y políticas se piden declarar | criterio de la autora | Sin fuente: tomado de la descripción de Hoyos, selección del autor |

## Tiempos de ejecución

Capa 1 (modelo de lenguaje): 25.869 s · verificadores y capas deterministas (suma): 5.535 s.

Suma de los tiempos de cada nodo. Los nodos corren en paralelo, así que esta suma no es la duración total de la auditoría (esa es la latencia del dictamen). El tiempo del modelo es el del nodo de la Capa 1, que cae a reglas si el modelo no responde.
