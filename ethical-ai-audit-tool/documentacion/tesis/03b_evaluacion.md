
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
