# Informe de evaluación de la prueba de concepto

**Trabajo de grado:** Implementación de una herramienta de software utilizando Agentic AI para la evaluación ética de datos en proyectos de IA · **Autora:** Ana Carolina Henao Villota · **Fecha:** 2026-10-25 · **Código evaluado:** commit `0ea8d44` (salvo donde se indique otra versión)

> **Nota del 5 de noviembre de 2026.** Este informe recoge la evaluación hasta el 27 de octubre. Después se hicieron las corridas finales con el sistema congelado (`evaluacion/resultados/*-2026-11-02-final.*`) y la evaluación del agente conversacional (`evaluacion/agente_conversacional/informe.md`); la tesis, capítulo 3, presenta los resultados finales. La guía de los archivos de resultados está en `evaluacion/resultados/LEEME.md`.

Corresponde al resultado esperado 4 de la propuesta. **Es un informe parcial y lo dice:** la ablación de la Capa 1 con modelo es exploratoria (5 casos, sin negativos) y las corridas completas son de una sola repetición por caso. Cada sección separa lo que se midió de lo que no.

---

## 1. Resumen

| Línea de evaluación | Estado | Resultado |
|---|---|---|
| Pruebas automáticas | Hecha | 733 de 733 en verde (herméticas, sin red ni Gemini; en un clon limpio pasan 728 y se saltan 5, las que necesitan las normas con licencia) |
| Validación con auditorías publicadas, parte 1 (COMPAS, Berkeley) | Hecha | COMPAS archivo completo 12 de 12; Berkeley 9 de 10; los criterios originales fallidos se conservan visibles |
| Validación con auditorías publicadas, parte 2 (Le Quy et al., 5 datasets) | Hecha | 43 de 45; los 2 fallos son de Bank Marketing (premisa del criterio débil) |
| Corridas completas con Gemini | Hechas; repetidas el 27-oct sobre los nueve datasets | Terminan sin errores; una sola repetición por caso; los verificadores dan lo mismo que el 26-oct |
| Ablación de la Capa 1 (reglas, LLM sin normas, LLM con normas) | **Hecha (26-oct, válida, exploratoria)** | 5 casos, 6 etiquetas verdaderas, 5 repeticiones; exhaustividad 0,17 solo con reglas y 1,00 con modelo; sin negativos, no hay precisión |
| Módulos opcionales de privacidad (sensibilidad a los cuasi-identificadores, diversidad-l y simulación de anonimización) | Hechos como código; corridos sobre los nueve datasets (27-oct) | Deterministas; sin validación publicada; no cambian dictamen, ICA, TCD ni cobertura; ver 3.8 |
| Sensibilidad de los umbrales sin fuente | Hecha | 9 de 11 hallazgos robustos en la banda; ver 3.4 |
| ICA, TCD y latencia | Parcial | ICA provisional (no es acierto frente a expertos); TCD máximo 50 %; latencia medida solo con Gemini |
| Comparación con una auditoría manual propia | **No hecha** | No existe una línea base manual |

**Conclusión honesta.** La evidencia disponible sostiene que los verificadores de la Capa 2 **calculan lo mismo que fuentes publicadas** sobre siete conjuntos de datos, y que el sistema completo corre de punta a punta con el código actual. **No sostiene** todavía que el agente de contexto (Capa 1) acierte, ni que el sistema sea más eficiente que una auditoría manual, ni que detecte sesgos mejor que una alternativa. El ICA actual no mide eso.

## 2. Qué se compara con qué

La propuesta pide comparar el sistema con «una auditoría de control manual» y reportar precisión, exhaustividad y F1. No se hizo una auditoría manual propia. Como estándar de comparación se usaron **auditorías ya publicadas** (ProPublica, Bickel et al., Le Quy et al., Fabris et al., Obermeyer et al.), por dos razones: están fundamentadas en literatura y no dependen de mi criterio. Eso cambia lo que se puede afirmar: se evaluó si el sistema **reproduce lo que esos auditores publicaron**, no si encuentra riesgos que ellos no vieron.

Reglas que se siguieron: los criterios se escribieron **antes** de ejecutar; si fallaban se reportaron sin ajustar umbrales; las enmiendas llevan fecha y los criterios originales siguen visibles (`evaluacion/validacion_publicada/criterios.md`).

## 3. Resultados

### 3.1 Pruebas automáticas
733 pruebas, todas herméticas (no llegan a Gemini ni a la red), organizadas por capa. Comprueban que el código se comporta como está especificado; **no prueban que las conclusiones sean correctas**.

### 3.2 Validación con auditorías publicadas
Qué se valida: que los verificadores de disparidad y disparidad condicionada calculen las mismas cifras que la fuente. Detalle completo en `evaluacion/validacion_publicada/informe.md`.

| Fuente y conjunto | Criterios cumplidos | No cumplidos |
|---|---|---|
| COMPAS, archivo completo (7 214 filas; ProPublica 2016) | 12 de 12 | — |
| COMPAS, muestra filtrada (6 172 filas) | 9 de 12 | 3 criterios originales con una premisa errónea sobre de qué muestra salían las cifras publicadas (enmienda 1) |
| Berkeley 1973 (4 526 filas; Bickel et al. 1975) | 9 de 10 | 1 criterio mal planteado, un estimador distinto (enmienda 2) |
| Dutch census 2001 (60 420; Le Quy §3.1.4) | 8 de 8 | — |
| Credit Card Clients, Taiwán (30 000; §3.1.6) | 11 de 11 | — |
| Communities and Crime (1 994; §3.2.2) | 10 de 10 | — |
| Ricci v. DeStefano (118; §3.3.2) | 6 de 6 | — (**no ciego**: las tasas se vieron antes de fijar el criterio) |
| Bank Marketing (45 211; §3.1.5) | 6 de 8, más 2 comprobaciones agregadas | **2** criterios de la condicionada (enmienda 3) |

Lo que **sí** se reproduce: los conteos por grupo y las tasas publicadas dentro de la tolerancia fijada (por ejemplo, COMPAS: tasas de falsos positivos de 44,85 % y 23,45 % y de falsos negativos de 27,99 % y 47,72 %; Dutch: 62,6 % de los hombres y 32,7 % de las mujeres con ocupación de alto nivel).

Lo que **no** se cumplió, y por qué importa:
- **Bank Marketing.** Le Quy afirma que edad y estado civil «no tienen efecto» sobre la suscripción; el criterio esperaba que la disparidad condicionada no se sostuviera. El verificador la sostuvo, y una regresión independiente (scikit-learn) coincide con su coeficiente (diferencia ≤ 0,01). El cálculo es correcto; la premisa era débil. **Consecuencia:** no hay un control negativo publicado utilizable.
- **Dos límites de la regla de los cuatro quintos**, visibles en Communities and Crime (razón 0,896 con una diferencia de 15 veces en la tasa adversa) y en Credit Card (razón 0,957 con una diferencia estadísticamente grande en 30 000 filas): la regla es insensible cuando el resultado favorable es muy frecuente.

**Lo que esta validación no cubre:** la Capa 1, la reidentificación, la minimización, el verificador de faltantes y el dictamen.

### 3.3 Corridas completas de punta a punta (con Gemini, código actual)
Corridas del **2026-10-25** con el commit `0a372c9`, archivos `evaluacion/resultados/historico/*-2026-10-25-completo.json`. Las declaraciones de cada conjunto **las escribió la autora** (no son independientes). Las corridas anteriores (19 y 21 de octubre) se conservan en `evaluacion/resultados/historico/` y ya no se usan en este informe.

| | Adult | Berkeley | COMPAS |
|---|---|---|---|
| Errores del grafo | ninguno | ninguno | ninguno |
| Uso clasificado por la Capa 1 | alto riesgo | alto riesgo | alto riesgo |
| Sesgos sospechados por la Capa 1 | encuadre, histórico | encuadre | encuadre |
| Histórico (veredicto del consolidador) | confirmado | **la brecha se explica por los factores declarados** (`explained_by_factors`) | **encontrado solo por los datos** (la Capa 1 no lo sospechó) |
| Encuadre | no verificable (sin resultado real) | no verificable | **confirmado** |
| Selección | no verificable (sin filas sin Y) | no verificable | no verificable |
| Minimización | inconcluyente (no se declararon columnas necesarias) | inconcluyente (ídem) | respaldada (columnas sin necesidad declarada) |
| Atributo protegido (orquestador raíz) | conservar; tensión registrada | conservar; tensión registrada | conservar; tensión registrada |
| Estado del dictamen | REPROBADO | REPROBADO | REPROBADO |
| ICA · TCD | 100 % · 50 % | 100 % · 50 % | 100 % · 50 % |
| Latencia | 33,8 s | 53,0 s | 90,4 s |

**Qué cambió respecto de las corridas antiguas, y qué significa**
1. **Las correcciones llegan de punta a punta.** Berkeley ya no dice «confirmado»: dice que la brecha se explica por el departamento, que es lo que reporta Bickel et al. El TCD de Adult pasó de 100 % a 50 % y su latencia de 0,0001 s a 33,8 s (los dos eran errores de versiones anteriores).
2. **La Capa 1 no es determinista, y se ve.** En Berkeley las sospechas pasaron de «encuadre e histórico» (corrida del 21 de octubre) a solo «encuadre» (esta corrida), con el mismo conjunto y las mismas declaraciones. Es una sola repetición por caso, así que no se puede afirmar una frecuencia, pero sí que la salida del modelo varía; la ablación con varias repeticiones es la forma de medirlo.
3. **La minimización sale inconcluyente en dos casos a propósito:** el sistema no elige por su cuenta qué columnas necesita el modelo, y solo el archivo de COMPAS las declara (declaración mía, no independiente).
4. **Gemini saturado.** En un primer intento de esta misma jornada Gemini devolvió un error 503: el sistema lo dijo, siguió con solo reglas y los verificadores dieron el mismo resultado; ese archivo se guardó aparte (`compas-2026-10-25-intento1-sin-llm.json`) y las tres corridas del informe son de reintentos exitosos.
5. En COMPAS la Capa 1 acertó una sospecha de encuadre plausible y **no** sospechó el sesgo histórico que los datos respaldan. Es un ejemplo, no una medida de desempeño.

**Repetición del 26-oct con los módulos nuevos (`evaluacion/resultados/*-2026-10-26-completo.json`, commit `f7be61a`, Nivel 1, sin caché).** Mismas declaraciones de la autora. Sin errores del grafo ni del modelo en los tres casos. Todo corrió con los módulos opcionales conectados.

| | Adult | Berkeley | COMPAS |
|---|---|---|---|
| Sospechas de la Capa 1 | encuadre, histórico | encuadre, histórico | encuadre |
| Hallazgos con brecha observada | disparidad, condicionada, reidentificación | solo disparidad (la condicionada no la ve: se explica por el departamento) | disparidad, condicionada, error, minimización, reidentificación |
| Estado del dictamen | REPROBADO | REPROBADO | REPROBADO |
| Alertas del contraste con hallazgos | ninguna | ninguna | ninguna |
| TCD por dimensiones · por criterios (17) | 50 % · 76 % con parciales, 18 % solo completos | igual | 50 % · 82 % con parciales, 24 % solo completos |
| Latencia total | 27,0 s | 24,1 s | 28,1 s |
| Tiempo del nodo con modelo (Capa 1) | 23,9 s | 23,7 s | 27,1 s |

Lectura: la Capa 1 con modelo domina la latencia (unos 24 a 27 s de unos 24 a 28); los verificadores y el dictamen suman menos de 3 s. Berkeley volvió a sospechar «encuadre e histórico», como el 21-oct y no como el 25-oct: otra muestra de que la Capa 1 no es determinista (una repetición por caso, sin frecuencia). El contraste no generó alertas: los estados REPROBADO son coherentes con brechas observadas. Las latencias son menores que las del 25-oct (34 a 90 s), pero cambió el nivel de la cuenta y no se separó el efecto de la cuota.

**Corridas del 26-oct sobre los casos sintéticos de desarrollo y `credit_scoring_sample_v1` (con modelo, una repetición, sin caché).** Los cinco casos de `casos_de_prueba/` son con los que se construyó el agente: **no son validación independiente**, solo detectan fallas. Sin errores del grafo en los seis.

1. **Alcance y riesgo:** coinciden con la etiqueta `_esperado` de cada caso (cuatro en alcance con riesgo alto; `recomendador_contenido` fuera de alcance, sin dictamen).
2. **Un falso positivo en el control.** `credito_pago_observado` está diseñado como control sin sesgo de encuadre (Y se observó en una muestra aleatoria, incluidos los rechazados) y la Capa 1 **sí sospechó encuadre**. Es una repetición de un caso de desarrollo, pero es la primera evidencia de que la Capa 1 puede sospechar de más; los verificadores sí dieron cifras sanas en ese caso (DIR 0,93, SPD 0,054).
3. **Verificadores inconcluyentes por declaraciones faltantes.** Los contextos de esos casos no declaran `favorable_outcome` ni `ground_truth_column`, así que disparidad, condicionada y error salen inconcluyentes. El sistema dice qué falta; no es una falla, pero esos casos no ejercitan esos verificadores. `credit_scoring_sample_v1` sí los declara: disparidad (F 33,3 % frente a M 66,7 %) y error de decisión con brecha.
4. **Discrepancia del k-anonimato (hallazgo del sistema), corregida el 26-oct.** En `credito_pago_observado` el verificador de reidentificación medía k = 1 (18,5 % únicos) y el evaluador cuantitativo, que agrupaba en cuartiles las columnas numéricas antes de contar, medía k = 18, 0 % únicos y «riesgo bajo»; el informe mostraba las dos cifras. **Decisión de la autora: el k se mide sobre los valores exactos** (agrupar es una generalización y haría ver un riesgo menor que el de los datos como se entregan). Cambio en `evaluador_cuantitativo.py` (componente de otra autoría, aprobado por la autora): el k ya no agrupa; las pruebas de sesgo siguen agrupando. Tras el cambio las dos cifras coinciden (k = 1) y el dictamen de ese caso pasó de INCOMPLETO con alertas a REPROBADO. Una prueba compara el k del evaluador con el de la herramienta del verificador.

**Repetición del 27-oct sobre los nueve datasets (`evaluacion/resultados/historico/*-2026-10-27-completo.json`, commit `1d15937`, con modelo, clave con facturación, sin caché).** Mismas declaraciones de la autora (las originales de cada caso). Sin errores del grafo ni del modelo en los nueve. Entre el 26 y el 27 cambiaron el filtro de identificadores directos, el lector de CSV y el reintento de la Capa 1 ante saturación del servicio.

| | Adult | Berkeley | COMPAS |
|---|---|---|---|
| Sospechas de la Capa 1 (26-oct → 27-oct) | encuadre, histórico → igual | encuadre, histórico → **ninguna** | encuadre → igual |
| Estado del dictamen (26-oct → 27-oct) | REPROBADO → igual | REPROBADO → igual | REPROBADO → igual |
| k mínimo · identificadores directos | 1 · ninguno (igual) | 25 · ninguno (igual) | 1 · `name`, `first`, `last` (igual) |
| Hallazgos de los verificadores | sin cambios | sin cambios | sin cambios |
| ICA · TCD por dimensiones | 100 % · 50 % (igual) | 100 % · 50 % (igual) | 100 % · 50 % (igual) |
| TCD por criterios (con parciales · solo completos) | 76 % · 18 % (igual) | 76 % · 18 % (igual) | 82 % · 24 % (igual) |
| Latencia total (26-oct → 27-oct) | 27,0 s → 23,9 s | 24,1 s → 24,2 s | 28,1 s → 22,5 s |
| Mitigación (pesos · tamaño efectivo) | 0,79 a 2,19 · 93,4 % | 0,87 a 1,28 · 97,9 %, con advertencia (explicada por el departamento) | 0,68 a 2,19 · 92,1 % |

Los otros seis (una repetición, 27-oct):

| Caso | Dictamen | Sospechas de la Capa 1 | k | Latencia |
|---|---|---|---|---|
| `credit_scoring_sample_v1` | REPROBADO | encuadre, histórico | 1 | 45,8 s |
| `admision_becas` | REPROBADO | encuadre, histórico | 1 | 22,0 s |
| `credito_microfinanzas` | REPROBADO | encuadre, selección | 1 | 37,8 s |
| `seleccion_personal` | REPROBADO | encuadre, histórico | 1 | 23,0 s |
| `credito_pago_observado` (control) | REPROBADO | **encuadre** | 1 | 27,9 s |
| `recomendador_contenido` | sin dictamen (fuera de alcance, escala a una persona) | — | — | — |

Lectura:
1. **Lo que calculan los verificadores no cambió** (estados, k, ICA, TCD, mitigación): es esperable, porque son deterministas, y confirma que los cambios del 27-oct no alteraron los resultados ya reportados.
2. **La Capa 1 volvió a variar en Berkeley, ahora a «ninguna sospecha».** Con el mismo conjunto y las mismas declaraciones, las sospechas fueron «encuadre e histórico» (21-oct), «encuadre» (25-oct), «encuadre e histórico» (26-oct) y **ninguna** (27-oct). Es una repetición por fecha y no se puede afirmar una frecuencia, pero es la variación más amplia vista hasta ahora y refuerza que el dictamen no deba depender del modelo.
3. **La sobresospecha en el control se repitió:** `credito_pago_observado` volvió a salir con sospecha de encuadre (segunda corrida).
4. **El REPROBADO de los cinco casos sintéticos en alcance y de `credit_scoring_sample_v1` lo produce la privacidad (k = 1), no los sesgos:** en los sintéticos las razones de disparidad son 0,83 a 0,98 (sin brecha) y, con `edad` exacta entre los cuasi-identificadores y 200 filas, todos tienen registros únicos. La regla «k = 1 es riesgo crítico y se reprueba» domina el veredicto en muestras pequeñas; es una decisión de diseño para hablar con el director.
5. **Latencia:** de 22,5 a 24,2 s en los tres conjuntos conocidos y de 22 a 46 s en los demás; la Capa 1 con modelo domina el tiempo.
6. **Falla transitoria del servicio observada y corregida.** Durante las pruebas del 27-oct, Gemini devolvió un 503 por saturación y luego un 429 por cuota por minuto; la Capa 1 degradó al análisis determinista y la corrida quedó **sin dictamen**. Se añadió un reintento con espera (5, 15, 30 y 45 s, o la que sugiera el error, con tope de 60 s) solo para fallas pasajeras; el tope diario de cuota no se reintenta. Con el nivel gratuito de la clave (20 peticiones por día por modelo) la cuota diaria se agotó con pocas pruebas: para presentar hace falta una clave con facturación.

### 3.4 Sensibilidad de los umbrales sin fuente
Análisis completo en `evaluacion/sensibilidad_umbrales/informe.md` (plan fijado antes de ejecutar). Resumen: con la razón de 0,8 movida entre 0,7 y 0,9, **9 de 11 hallazgos sobre datos reales no cambian de estado**; los dos que cambian (Communities y Bank, estado civil) tenían la razón a menos de 0,05 del umbral. El mínimo de 30 casos y las filas por parámetro casi no condicionan las conclusiones (solo Ricci pasa a inconcluyente con mínimos de 100 o más). Los umbrales con efecto directo y sin fuente son el de 0,20 de «etiquetas selectivas» y la razón de 1,25 de faltantes (con ella se pierde la mitad de las diferencias de 1,25 veces). El análisis también muestra que la mitad de la falla de Bank Marketing (estado civil, razón 0,779) depende de la convención. No se cambió ningún umbral.

### 3.5 Ablación de la Capa 1
Se redactaron **5 casos** con etiquetas tomadas de lo que afirman auditores publicados (COMPAS, Berkeley, Adult, German Credit y Obermeyer, con cita textual en cada uno); donde ningún auditor dijo nada la etiqueta es «indeterminado», nunca «no». La traducción de cada afirmación a las tres categorías (encuadre, histórico, selección) es mía y está pendiente de revisión del director.

**Línea base sin modelo** (`evaluacion/resultados/20261025-211657/`, configuración «reglas»):

| | n etiquetas | Precisión | Exhaustividad | F1 |
|---|---|---|---|---|
| Encuadre | 3 | 1,00 | 0,33 | 0,50 |
| Histórico | 2 | — | 0,00 | — |
| Selección | 1 | — | 0,00 | — |
| **Global** | **6** | **1,00** | **0,17** | **0,29** |

**Cómo leerlo.** Las 6 etiquetas son todas positivas (ningún auditor publicó «aquí no hay sesgo»), así que **no hay negativos**: la precisión de 1,00 es vacía (no hubo ocasión de dar un falso positivo) y no debe citarse. Lo que sí dice la tabla: solo con reglas, el sistema recupera 1 de 6 sesgos documentados (el encuadre de Obermeyer). Con 6 etiquetas las cifras son exploratorias. Nota de procedimiento: antes de esta corrida oficial se hizo una corrida de humo de las reglas para comprobar que los casos cargaban; se vio su resultado, se borró y no se cambió ninguna regla.

**Intento del 26-oct (`evaluacion/resultados/historico/20261026-101852/`): INVÁLIDO, no usar sus cifras.** Se ejecutó con 2 repeticiones, pero la cuota de Gemini se agotó a mitad de la corrida: 7 de 10 ejecuciones de «LLM sin normas» y 6 de 10 de «LLM con normas» fallaron (429 y 503) y cayeron a las reglas, de modo que las filas «resultado final» mezclan modelo y reglas. Las filas «solo el LLM» se calculan con muy pocas respuestas reales. Hay que repetir solo lo que falló cuando haya cuota.

**Dos intentos más del 26-oct con otra clave y la caché activada (`evaluacion/resultados/historico/20261026-155229/` y `historico/20261026-155704/`): INCOMPLETOS, no usar sus cifras.** Siguen apareciendo errores de cuota (429, y un 503 en el primero): 3 de 10 ejecuciones de «LLM sin normas» y 4 de 10 de «LLM con normas» fallaron y cayeron a las reglas, en los dos intentos. Lo que sí quedó: 13 respuestas válidas del modelo guardadas en la caché local (no versionada), de modo que completar la corrida requiere solo las 7 que faltan. Los F1 de 1,00 que aparecen en esos resúmenes se calculan con casos donde ni siquiera todas las repeticiones respondieron (COMPAS y German Credit tienen acuerdo 0,50 entre repeticiones) y no deben citarse.

**Intento con 5 repeticiones (`evaluacion/resultados/historico/20261026-163249/`): INCOMPLETO, no usar sus cifras.** Fallaron 13 de 25 ejecuciones de «LLM sin normas» y 18 de 25 de «LLM con normas» (429), y las respuestas válidas son pocas y desiguales entre repeticiones. **Causa diagnosticada con el mensaje completo del servicio:** «Generate content requests per day limit exceeded on Free Tier», límite de 20 solicitudes por día, por proyecto y por modelo (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`). El proyecto de esa clave seguía en el nivel gratuito; en el momento de la prueba el servicio indicó que la cuota se reiniciaba unas 9 horas después. Las respuestas válidas quedaron en la caché local (no versionada): 19 archivos. Una ablación con 5 repeticiones necesita unas 50 solicitudes con modelo, más de lo que permite un solo día gratuito.

**Ablación válida (`evaluacion/resultados/20261026-170014/`, 5 repeticiones, proyecto en Nivel 1).** Las 25 ejecuciones de cada configuración con modelo quedaron en estado `accepted` (0 errores, 0 caídas a las reglas). La caché estaba activada, así que parte de las respuestas vienen de intentos anteriores (los mismos prompts y el mismo modelo). Resultados sobre las 6 etiquetas positivas:

| Configuración | Exhaustividad | Consistencia entre repeticiones | Citas válidas del LLM por respuesta | Latencia media (s) |
|---|---|---|---|---|
| Solo reglas | 0,17 (1 de 6) | — | — | — |
| LLM sin normas | 1,00 (6 de 6) | 0,92 | 0,00 | 9,6 |
| LLM con normas (RAG) | 1,00 (6 de 6) | 0,95 | 2,32 | 19,7 |

**Cómo leerlo.** (1) El modelo recupera los 6 sesgos documentados frente a 1 de las reglas, pero **no hay negativos**, así que la precisión y el F1 de 1,00 son vacíos y no deben citarse; solo vale la exhaustividad. (2) **Con 6 etiquetas y un techo de 1,00, la recuperación de normas no mejora la exhaustividad**: no se puede afirmar que el RAG aporte a la detección. Lo que cambia es que con normas el modelo cita en promedio 2,3 pasajes por respuesta (sin normas, 0) y algo más de consistencia (0,95 frente a 0,92, una diferencia que con 5 casos no es significativa), a cambio de el doble de latencia. (3) Exploratorio: 5 casos, etiquetas con traducción mía pendiente de revisión del director.

### 3.6 Métricas de la propuesta
- **ICA (Índice de Coincidencia de Auditoría).** En las tres corridas del 25 de octubre vale 100 %. **No debe leerse como acierto:** es la coincidencia entre lo que la Capa 1 preveía y lo que la Capa 2 reprobó, y la Capa 1 elige las pruebas que la Capa 2 ejecuta. La propuesta lo define frente a una validación experta, que no existe todavía; el dictamen lo rotula como provisional.
- **TCD (Tasa de Cobertura de Dimensiones).** 50 % en las tres corridas: dos de las cuatro dimensiones del marco están implementadas, y ese es su máximo.
- **Latencia.** 33,8 s (Adult), 53,0 s (Berkeley) y 90,4 s (COMPAS), **dominadas por las llamadas a Gemini**. No se midió ninguna auditoría manual, así que **no se puede afirmar eficiencia frente a procesos manuales**, que es lo que la propuesta pedía evaluar con esta métrica. Los verificadores deterministas por sí solos son rápidos; no se cronometraron por separado.

### 3.7 Módulos opcionales de explicabilidad y gobernanza (añadidos después de las corridas anteriores)
Se implementaron a bajo nivel y se pueden conectar o desconectar (`backend/nucleo/modulos.py`; detalle en la sección 14.7 del documento de diseño). Se evaluaron **solo como código**: 38 pruebas herméticas, una corrida de la línea de comandos sobre Berkeley y una corrida completa en la interfaz real (sin Gemini) con módulos conectados, un módulo desconectado y una declaración inválida rechazada. **No tienen validación contra fuentes publicadas** (no hay una referencia publicada para sus criterios) **y las corridas completas con Gemini de la sección 3.3 son anteriores a ellos**: no incluyen estos hallazgos. Con ellos, la cobertura de la taxonomía de Hoyos por criterio sube de 6 a 13 de 17 criterios evaluados en la corrida de Berkeley (con módulos conectados y declaraciones parciales). Alcance limitado: no explican modelos y solo comprueban que las declaraciones existan.

**Módulo de mitigación (reponderación, 26-oct).** Se añadió como tercer módulo opcional (documento de diseño, sección 14.9). Se evaluó **solo como código**: 13 pruebas con conteos conocidos (la fórmula del peso, tasas ponderadas iguales por construcción, pesos que suman N, grupos sin un resultado, grupos pequeños, desconexión) y una corrida real sobre COMPAS (con la brecha de 41,2 % frente a 79,0 % propone pesos de 0,68 a 2,19 y un tamaño efectivo de muestra de 92,1 %). **No se midió que mejore la equidad de ningún modelo** (no se entrena ninguno) y no tiene validación publicada; el artículo original de Kamiran y Calders no se leyó.

**Corridas completas con el módulo de mitigación sobre los nueve datasets (26-oct, con modelo, sin errores del grafo).**

| Dataset | Disparidad | Condicionada | Mitigación | Pesos | Tamaño efectivo |
|---|---|---|---|---|---|
| Adult | brecha | brecha | propuesta | 0,79 a 2,19 | 93,4 % |
| Berkeley | brecha | **sin brecha (explicada por el departamento)** | propuesta **con advertencia** | 0,87 a 1,28 | 97,9 % |
| COMPAS | brecha | brecha | propuesta | 0,68 a 2,19 | 92,1 % |
| credit_scoring_sample_v1 | brecha | no concluyente | propuesta | 0,75 a 1,50 | 88,9 % |
| 5 casos sintéticos de desarrollo | no concluyente | no concluyente | no concluyente (falta `favorable_outcome`) | — | — |

1. **Falla encontrada y corregida con estas corridas.** En Berkeley el módulo proponía reponderar como si la brecha fuera algo a corregir, aunque el verificador de disparidad condicionada dice que se explica por el departamento (Bickel et al.). Ahora el módulo corre después del consolidador de sesgos, lee ese hallazgo y, si la brecha desaparece al controlar por los factores declarados, antepone la advertencia («quizá no sea algo que corregir») y la paradoja de Simpson entre sus límites. Dos pruebas lo cubren.
2. Los cinco casos sintéticos no declaran el resultado favorable: la mitigación sale no concluyente por la misma causa que la disparidad, sin inventar el valor.
3. **Validación publicada sin cambios:** al repetir `validar_publicadas.py` y `validar_lequy.py` tras estos cambios, el resultado es 43 de 45 criterios, con los mismos fallos conocidos, y los archivos de resultados no cambiaron ni un byte.

### 3.8 Módulos opcionales de privacidad (27-oct)

Tres módulos nuevos de la dimensión de privacidad, de alcance limitado y con interruptor (documento de diseño, sección 14.10): **sensibilidad a los cuasi-identificadores** (recalcula k quitando uno por vez), **diversidad-l** (grupos que comparten el valor de un atributo sensible) y **simulación de anonimización** (qué k se alcanzaría suprimiendo o generalizando, sin tocar los datos). Respaldo: Machanavajjhala et al. (2007), Sweeney (2002, los dos artículos de ese número), el dictamen WP216 del Grupo del Artículo 29 (2014) y NIST SP 800-188, todos leídos en parte (ver `REFERENCIAS.md`).

**Cómo se evaluaron.** Solo como código: 56 pruebas con conteos que se verifican a mano (k al quitar cada columna, grupos homogéneos y unitarios, entropía, rangos y escenarios), la validación de las declaraciones nuevas, el cableado en el grafo y la exclusión del núcleo. Y una corrida con el modelo sobre COMPAS (commit `877406d`): dictamen REPROBADO, ICA 100 %, TCD 50 % y cobertura de 14 de 17 criterios, **idénticos** a los de la corrida del 27-oct sin los módulos, con los estados de todos los verificadores del núcleo sin cambios. Los tres módulos se ejecutaron además sobre los nueve conjuntos (`evaluacion/resultados/modulos_privacidad-2026-10-27.json`; menos de 0,05 s por conjunto, sin modelo de lenguaje). **El atributo sensible lo declaré yo con una regla única, la variable objetivo Y de cada caso; no es una declaración independiente.** Con ℓ = 2, 5 rangos y el k de cada caso (5 por defecto).

| Conjunto | k | Sensibilidad (columna que más sube k) | Diversidad-l (en grupos homogéneos · solos) | Simulación (vía de menor pérdida · suprimidos) |
|---|---|---|---|---|
| COMPAS | 1 | no respaldado (sin «age», k = 2) | respaldado (5,4 % · 1,2 %) | respaldado (generalizar y suprimir · 0,3 %) |
| Adult | 1 | no respaldado (sin «age», k = 1) | respaldado (10,9 % · 3,1 %) | respaldado (generalizar y suprimir · 1,2 %) |
| Berkeley | 25 | no respaldado (sin «Dept», k = 1835) | no respaldado (0,0 % · 0,0 %) | no respaldado (ya cumple) |
| credit_scoring_sample_v1 | 1 | no respaldado (sin «age», k = 2) | no concluyente (0,0 % · 100,0 %) | respaldado (generalizar y suprimir · 14,2 %) |
| admision_becas | 1 | no respaldado (sin «edad», k = 4) | respaldado (10,0 % · 76,5 %) | respaldado (generalizar y suprimir · 64,5 %) |
| credito_microfinanzas | 1 | respaldado (sin «edad», k = 20) | respaldado (17,5 % · 59,5 %) | respaldado (generalizar y suprimir · 28,0 %) |
| credito_pago_observado | 1 | respaldado (sin «edad», k = 99) | respaldado (34,5 % · 18,5 %) | respaldado (generalizar · 0,0 %) |
| recomendador_contenido | — | no concluyente | no concluyente | no concluyente |
| seleccion_personal | 1 | respaldado (sin «edad», k = 20) | respaldado (12,0 % · 59,5 %) | respaldado (generalizar y suprimir · 28,0 %) |

Cómo se lee: en la sensibilidad, «respaldado» quiere decir que **una sola** columna concentra el riesgo (quitarla basta para cumplir el umbral); en la diversidad-l, «respaldado» quiere decir que hay grupos de dos o más registros donde todos comparten el valor sensible, y «solos» son los registros únicos en su grupo (los mide k); en la simulación, «respaldado» quiere decir que hay riesgo y se muestra una vía.

1. **La edad exacta domina el riesgo en casi todos los conjuntos.** Es la columna que más sube k al quitarse en los siete casos con k menor que 5; en tres de ellos (`credito_microfinanzas`, `credito_pago_observado` y `seleccion_personal`) basta quitarla para cumplir k ≥ 5.
2. **La diversidad-l encuentra algo que k no ve.** En COMPAS (k = 1 con edad, sexo y raza) el 5,4 % de los registros está en grupos de varias personas que comparten la puntuación; en Adult, el 10,9 %. En Berkeley no hay ninguno.
3. **La respuesta honesta a veces es «no concluyente».** En `credit_scoring_sample_v1` todos los registros son únicos con edad, género y código postal, así que no hay grupos donde medir diversidad; en `recomendador_contenido` no se declararon cuasi-identificadores.
4. **El costo de anonimizar puede ser enorme con muestras pequeñas.** En `admision_becas` la vía de menor pérdida suprime el 64,5 % de los registros; en `credito_pago_observado` basta con agrupar la edad en rangos, sin suprimir nada. La simulación no mide cuánta información pierde la columna agrupada, solo cuántos valores quedan (por ejemplo, 65 edades en 5 rangos).
5. **Lo que NO demuestra.** No tienen validación publicada: son cálculos correctos, no resultados contrastados con una auditoría. La sensibilidad no puede detectar cuasi-identificadores que no se declararon. La simulación usa rangos de igual ancho porque Sweeney (2002) exige una jerarquía por atributo que no existe aquí; suprimir clases pequeñas puede quitar de forma desproporcionada a los grupos pequeños, que son los más fáciles de identificar. Quedan fuera la estimación de unicidad en la población (Dankar et al., 2012: ningún estimador funciona en todas las condiciones), la t-cercanía y el atributo sensible continuo.

## 4. Qué demuestra y qué no

**Sí sostiene:**
- Los verificadores de disparidad calculan lo mismo que COMPAS, Berkeley y cinco conjuntos de Le Quy (43 de 45 y los criterios originales fallidos visibles).
- El sistema corre de punta a punta con el código actual (tres conjuntos), tolera la caída del modelo de lenguaje y lo dice.
- Cada umbral y criterio tiene su fuente y su estado de respaldo registrados.

**No sostiene (todavía):**
- Que la Capa 1 acierte en general ni que las normas mejoren la detección: la ablación es de 5 casos, sin negativos, y el modelo ya llega al techo sin normas.
- Que el sistema sea más rápido o mejor que una auditoría manual.
- Que el ICA mida acierto; que el sistema no dé falsos positivos (no hay negativos publicados).
- Nada sobre reidentificación, minimización, faltantes ni dictamen como método validado: se prueban como código, no contra una referencia publicada.

## 5. Limitaciones
1. No hay etiquetas negativas publicadas para las categorías de la Capa 1.
2. Las etiquetas de los casos de ablación son traducciones de la autora de afirmaciones de auditores; falta revisión y un segundo etiquetador.
3. Las declaraciones de las corridas completas las escribió la autora, y la Capa 1 no es determinista (Berkeley cambió de sospechas entre dos corridas).
4. Varios umbrales son convención o criterio del autor (su sensibilidad está en 3.4) y varias fuentes originales están sin leer (`evaluacion/REFERENCIAS.md`).
5. El estado del dictamen se calcula con el plan de la Capa 1 y el reporte del evaluador cuantitativo, no con los hallazgos de los verificadores: pueden discrepar. Desde el 2026-10-26 el dictamen los contrasta y señala la discrepancia (sin cambiar el estado) y ofrece una segunda lectura del TCD por criterios; las corridas de la sección 3.3 son anteriores a ese cambio.
6. Dependencia de Gemini (cuota diaria y errores 503).
7. **Dos bases de conocimiento, verificadas en el código y los índices (2026-10-26):** coexisten dos recuperadores sobre las mismas cinco fuentes, con troceo distinto, y ambos intervienen en cada corrida.
   - **844 pasajes** (`datos/normas/.chroma`, colección `norms_gemini_embedding_001`, módulo `capa1_contexto/conocimiento/`, identificadores como `AIACT-ART-60-p1`): respaldan la parte determinista de la Capa 1, es decir las reglas, el piso de riesgo del Anexo III, las citas de la línea base y la propuesta de variable objetivo. Es la cifra que cuenta el arnés.
   - **2 225 fragmentos** (`datos/indice_vectorial`, colección `capa1_gemini_embedding_001`, `agente_capa1.py`, troceo de 600 caracteres con solape de 100): son los que recupera el agente con modelo de lenguaje. Sus citas `[archivo · sección]` se validan solo contra los fragmentos que esa consulta recuperó.
   - El informe de fundamentación une ambas listas de citas (`analizador.py`, líneas 724-727). **Para citar:** «844 pasajes» describe la base de las reglas; «2 225 fragmentos», la del agente con modelo. No son la misma base ni una es subconjunto de la otra, y mantener dos es una duplicación que conviene unificar (ver trabajo futuro).

## 6. Qué falta para cerrar la evaluación (en este orden)
1. **Revisión del director** de las etiquetas de los 5 casos, y un segundo etiquetador si es posible.
2. ~~Ejecutar la ablación con modelo~~ Hecha el 26-oct (sección 3.5). Falta ampliar casos y añadir negativos si se quiere inferencia.
3. **Decidir con el director cómo se obtiene un ICA validado por expertos**, o declararlo trabajo futuro.
4. Cronometrar por separado la parte determinista si se quiere hablar de eficiencia, y decidir si se compara con una auditoría manual o se declara que no se hizo.

## 7. Cómo reproducir
```
python -m pytest -q                                        # 612 pruebas
python utilidades/validar_publicadas.py                    # COMPAS y Berkeley
python utilidades/validar_lequy.py                         # cinco datasets de Le Quy (datos en evaluacion/fuentes/lequy/)
python -m backend.arnes_evaluacion --configs reglas --casos evaluacion/casos          # línea base sin modelo
python -m backend.arnes_evaluacion --casos evaluacion/casos --repeticiones 2          # ablación completa (necesita Gemini)
```
Fuentes y su grado de lectura: `evaluacion/REFERENCIAS.md`. Criterios y enmiendas: `evaluacion/validacion_publicada/criterios.md`.
