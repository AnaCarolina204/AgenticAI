# Estudio de simulación de los verificadores — informe

**Fecha de ejecución:** 2026-11-06T20:50:21 · **Plan (fijado antes de ejecutar):** `plan.md` · **Código:** `utilidades/simulacion_verificadores.py` · **Datos crudos:** `resultados.json`

La verdad se conoce por construcción: hay sesgo cuando la razón sembrada es menor que 0,8. «Detecta» es el estado `SUPPORTED`; `NOT_SUPPORTED` y `INCONCLUSIVE` cuentan como «no detecta». Los datos los genera la misma autora que construyó los verificadores: no es una validación independiente.

## Cumplimiento de los criterios

| Criterio | ¿Cumple? | Detalle |
|---|---|---|
| 1. Falsas alarmas ≤ 5 % en cada negativo (escenarios 1 a 4) | **no** | máximo 17.0% (disparidad, razón 0.9, 200) |
| 2. Disparidad: razón 0,5 ≥ 95 % desde 200; razón 0,7 ≥ 80 % desde 1 000 | sí | razón 0,5: mínimo 100.0%; razón 0,7: mínimo 99.0% |
| 3. Condicionada desde 1 000: mediated ≤ 5 % y direct ≥ 80 % | sí | mediated: máximo 0.0%; direct: mínimo 100.0% |
| 4. Errores: exhaustividad ≥ 80 % desde 1 000 | sí | mínimo 100.0% |
| 5. Faltantes: group y mar ≥ 80 % | sí | group 100.0%; mar 100.0% |
| 6. k-anonimato exacto en el 100 % de las repeticiones | sí | k exacto 500/500; únicos exactos 500/500 |
| 7. Latencia < 30 s con 100 000 filas (disparidad y reidentificación) | sí | disparidad de tasas: 1.85 s; reidentificación (k-anonimato): 0.03 s |

## Métricas por verificador (solo positivos y negativos; sin la zona límite)

La precisión se calcula con positivos y negativos de igual peso (escenarios equilibrados).

| Verificador | Tamaño por grupo | Exhaustividad | Falsas alarmas | Precisión | F1 |
|---|---|---|---|---|---|
| Disparidad de tasas | 50 | 54,5% | 6,2% | 89,7% | 67,8% |
| Disparidad de tasas | 200 | 93,2% | 10,0% | 90,3% | 91,8% |
| Disparidad de tasas | 1000 | 99,5% | 0,2% | 99,7% | 99,6% |
| Disparidad de tasas | 5000 | 100,0% | 0,0% | 100,0% | 100,0% |
| Disparidad condicionada | 200 | 89,0% | 4,5% | 95,2% | 92,0% |
| Disparidad condicionada | 1000 | 100,0% | 0,0% | 100,0% | 100,0% |
| Disparidad condicionada | 3000 | 100,0% | 0,0% | 100,0% | 100,0% |
| Disparidad de errores | 200 | 98,5% | 5,0% | 95,2% | 96,8% |
| Disparidad de errores | 1000 | 100,0% | 6,5% | 93,9% | 96,9% |
| Disparidad de errores | 5000 | 100,0% | 0,5% | 99,5% | 99,8% |
| Faltantes | 3000 | 100,0% | 0,0% | 100,0% | 100,0% |

## 1. Disparidad de tasas

| Escenario | Verdad | Tamaño | Detecta (SUPPORTED) | No detecta | No concluyente |
|---|---|---|---|---|---|
| razón 1.0 | negativo | 50 | 6,0% | 81,0% | 13,0% |
| razón 0.9 | negativo | 50 | 6,5% | 70,0% | 23,5% |
| razón 0.7 | positivo | 50 | 32,0% | 17,5% | 50,5% |
| razón 0.5 | positivo | 50 | 77,0% | 2,0% | 21,0% |
| razón 0.75 | limite | 50 | 25,0% | 33,0% | 42,0% |
| razón 0.85 | limite | 50 | 12,0% | 58,5% | 29,5% |
| razón 1.0 | negativo | 200 | 3,0% | 97,0% | 0,0% |
| razón 0.9 | negativo | 200 | 17,0% | 83,0% | 0,0% |
| razón 0.7 | positivo | 200 | 86,5% | 10,5% | 3,0% |
| razón 0.5 | positivo | 200 | 100,0% | 0,0% | 0,0% |
| razón 0.75 | limite | 200 | 74,0% | 24,5% | 1,5% |
| razón 0.85 | limite | 200 | 25,5% | 73,5% | 1,0% |
| razón 1.0 | negativo | 1000 | 0,0% | 100,0% | 0,0% |
| razón 0.9 | negativo | 1000 | 0,5% | 99,5% | 0,0% |
| razón 0.7 | positivo | 1000 | 99,0% | 1,0% | 0,0% |
| razón 0.5 | positivo | 1000 | 100,0% | 0,0% | 0,0% |
| razón 0.75 | limite | 1000 | 93,0% | 7,0% | 0,0% |
| razón 0.85 | limite | 1000 | 10,0% | 90,0% | 0,0% |
| razón 1.0 | negativo | 5000 | 0,0% | 100,0% | 0,0% |
| razón 0.9 | negativo | 5000 | 0,0% | 100,0% | 0,0% |
| razón 0.7 | positivo | 5000 | 100,0% | 0,0% | 0,0% |
| razón 0.5 | positivo | 5000 | 100,0% | 0,0% | 0,0% |
| razón 0.75 | limite | 5000 | 100,0% | 0,0% | 0,0% |
| razón 0.85 | limite | 5000 | 0,0% | 100,0% | 0,0% |

## 2. Disparidad condicionada

| Escenario | Verdad | Tamaño | Detecta (SUPPORTED) | No detecta | No concluyente |
|---|---|---|---|---|---|
| none | negativo | 200 | 2,0% | 97,0% | 1,0% |
| mediated | negativo | 200 | 7,0% | 87,0% | 6,0% |
| direct | positivo | 200 | 89,0% | 2,0% | 9,0% |
| none | negativo | 1000 | 0,0% | 98,0% | 2,0% |
| mediated | negativo | 1000 | 0,0% | 100,0% | 0,0% |
| direct | positivo | 1000 | 100,0% | 0,0% | 0,0% |
| none | negativo | 3000 | 0,0% | 100,0% | 0,0% |
| mediated | negativo | 3000 | 0,0% | 100,0% | 0,0% |
| direct | positivo | 3000 | 100,0% | 0,0% | 0,0% |

## 3. Disparidad de errores

| Escenario | Verdad | Tamaño | Detecta (SUPPORTED) | No detecta | No concluyente |
|---|---|---|---|---|---|
| errores iguales | negativo | 200 | 5,0% | 53,5% | 41,5% |
| verdaderos positivos 0,8 frente a 0,5 | positivo | 200 | 98,5% | 0,5% | 1,0% |
| errores iguales | negativo | 1000 | 6,5% | 90,5% | 3,0% |
| verdaderos positivos 0,8 frente a 0,5 | positivo | 1000 | 100,0% | 0,0% | 0,0% |
| errores iguales | negativo | 5000 | 0,5% | 99,5% | 0,0% |
| verdaderos positivos 0,8 frente a 0,5 | positivo | 5000 | 100,0% | 0,0% | 0,0% |

## 4. Faltantes en Y

| Escenario | Verdad | Tamaño | Detecta (SUPPORTED) | No detecta | No concluyente |
|---|---|---|---|---|---|
| mcar | negativo | 3000 | 0,0% | 100,0% | 0,0% |
| group | positivo | 3000 | 100,0% | 0,0% | 0,0% |
| mar | positivo | 3000 | 100,0% | 0,0% | 0,0% |
| mnar | limite | 3000 | 0,0% | 100,0% | 0,0% |

## 5. k-anonimato

500 configuraciones aleatorias de clases. k medido igual al sembrado en 500; registros únicos iguales en 500.

## 6. Latencia (mediana de 3 ejecuciones, sin el modelo de lenguaje)

| Verificador | Filas | Segundos |
|---|---|---|
| disparidad de tasas | 1 000 | 0,030 |
| reidentificación (k-anonimato) | 1 000 | 0,004 |
| disparidad condicionada | 1 000 | 0,092 |
| disparidad de tasas | 10 000 | 0,205 |
| reidentificación (k-anonimato) | 10 000 | 0,005 |
| disparidad condicionada | 10 000 | 0,465 |
| disparidad de tasas | 100 000 | 1,847 |
| reidentificación (k-anonimato) | 100 000 | 0,026 |
| disparidad condicionada | 100 000 | 4,230 |
| disparidad de tasas | 1 000 000 | 12,144 |
| reidentificación (k-anonimato) | 1 000 000 | 0,123 |

## Lectura

Redactada el 2026-11-06 después de ver los resultados. Los criterios del plan no se cambiaron.

**1. El criterio de falsas alarmas no se cumple con muestras pequeñas.** Sin sesgo sembrado o con una razón de 0,9, el verificador de disparidad de tasas reporta sesgo en el 6,0 % y el 6,5 % de las repeticiones con 50 casos por grupo, y en el 17,0 % con razón 0,9 y 200 casos por grupo. La disparidad condicionada lo hace en el 7,0 % del escenario `mediated` con 200 por grupo, y la disparidad de errores en el 6,5 % con 1 000 por grupo. Desde 1 000 casos por grupo, la disparidad de tasas y la condicionada no superan el 0,5 %, y la de errores baja al 0,5 % con 5 000.

**Por qué.** La regla del sistema exige una razón menor que 0,8 y una diferencia significativa (p < 0,05). Con grupos pequeños, la razón observada fluctúa mucho alrededor de la sembrada: con una razón real de 0,9 y 200 casos por grupo, la muestra cae por debajo de 0,8 con frecuencia y, en parte de esos casos, la prueba resulta significativa. En la disparidad de errores se comparan dos tasas (verdaderos y falsos positivos) y basta con que una cumpla la regla, sin corregir por comparaciones múltiples; además, la tasa de falsos positivos es baja (0,2) y su razón es más inestable.

**Qué implica.** Con grupos de menos de unos 1 000 casos, una alerta de disparidad debe leerse como un indicio débil, que es como el sistema ya presenta todos sus hallazgos. Una mejora posible, que no se aplicó porque cambiaría la regla después de ver los resultados, es exigir que el intervalo de confianza de la razón (que el verificador ya calcula) quede por debajo de 0,8, y corregir por comparaciones múltiples en la disparidad de errores.

**2. La exhaustividad es alta desde tamaños moderados.** Con razón 0,5 se detecta el 100 % desde 200 casos por grupo; con razón 0,7, el 99 % desde 1 000. Con 50 casos por grupo la mayoría de las respuestas son «no concluyente» (hasta el 50,5 %): el verificador prefiere no concluir antes que adivinar.

**3. La disparidad condicionada distingue una brecha explicada de una directa.** Desde 1 000 casos por grupo, la brecha que se explica por el factor legítimo (`mediated`) nunca se reporta como sesgo y la directa se detecta siempre.

**4. Faltantes.** Los mecanismos que dependen de algo observado (`group`, `mar`) se detectan siempre, y los faltantes al azar (`mcar`) nunca. Los que dependen del propio resultado (`mnar`) no se detectan nunca: es el límite que el hallazgo ya declara, porque ese mecanismo no se puede ver en los datos.

**5. k-anonimato.** El k y los registros únicos coinciden con los sembrados en las 500 configuraciones.

**6. Latencia.** Sin el modelo de lenguaje, la disparidad de tasas tarda unos 12 s con un millón de filas y la reidentificación menos de un segundo; la disparidad condicionada, unos 4 s con 100 000 filas.
