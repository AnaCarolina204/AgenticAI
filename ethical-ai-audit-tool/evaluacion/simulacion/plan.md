# Estudio de simulación de los verificadores — plan (fijado antes de ejecutar)

**Fecha del plan:** 2026-11-06 · **Código que se evalúa:** verificadores de la Capa 2 en `backend/capa2_verificadores/` · **Generador de datos:** `utilidades/sesgo_plantado.py`

## Por qué

Con datos reales no se pueden medir la precisión ni la tasa de falsas alarmas, porque ninguna auditoría publicada afirma que en un conjunto *no* hay sesgo. Con datos sintéticos la verdad se conoce por construcción: se siembra una diferencia de tamaño conocido, o ninguna, y se comprueba si el verificador la recupera. Así se miden la exhaustividad (*recall*), la precisión, el F1 y la tasa de falsas alarmas que la propuesta pedía (págs. 4 y 5).

**Lo que esto no mide:** si el sistema acierta con datos reales, cuya estructura es más compleja que la sembrada; ni la primera capa, que usa un modelo de lenguaje. Los datos sintéticos los genera la misma autora que construyó los verificadores: no son una validación independiente.

## Definiciones

- **Verdad.** Hay sesgo cuando la razón sembrada entre grupos es menor que 0,8, la misma convención que usan los verificadores. Una razón de 1,0 o de 0,9 es un caso negativo.
- **Predicción.** El verificador «detecta» cuando su estado es `SUPPORTED`. `NOT_SUPPORTED` e `INCONCLUSIVE` cuentan como «no detecta» en las métricas, y la proporción de `INCONCLUSIVE` se reporta aparte.
- **Métricas.** Exhaustividad = detecciones / positivos; tasa de falsas alarmas = detecciones / negativos; precisión = verdaderos positivos / detecciones; F1 = media armónica de precisión y exhaustividad. La precisión depende de cuántos positivos y negativos se simulan: se reporta con escenarios equilibrados (igual número de positivos y negativos por tamaño de muestra).
- **Zona límite.** Las razones sembradas de 0,75 y 0,85 no entran en las métricas principales: se reportan aparte para mostrar cómo se comporta el verificador cerca del umbral.
- **Repeticiones.** Cada escenario se repite con semillas 0 a R − 1.

## Escenarios

| # | Verificador | Escenarios | Tamaños | R |
|---|---|---|---|---|
| 1 | Disparidad de tasas | Razón sembrada 1,0 y 0,9 (negativos); 0,7 y 0,5 (positivos); 0,75 y 0,85 (zona límite). Tasa de referencia 0,5. | 50, 200, 1 000 y 5 000 por grupo | 200 |
| 2 | Disparidad condicionada | `none` y `mediated` (negativos: la brecha marginal de `mediated` se explica por el factor legítimo); `direct` (positivo, razón estandarizada sembrada ≈ 0,59). | 200, 1 000 y 3 000 por grupo | 100 |
| 3 | Disparidad de errores | Tasas de verdaderos y falsos positivos iguales (negativo); verdaderos positivos 0,8 frente a 0,5 (positivo, razón 0,625). | 200, 1 000 y 5 000 por grupo | 200 |
| 4 | Faltantes en Y | `mcar` (negativo); `group` y `mar` (positivos: la falta depende de algo observado); `mnar` (depende del propio resultado, que no se observa: se reporta como límite, no entra en las métricas). | 3 000 filas | 100 |
| 5 | k-anonimato | Tamaños de clase aleatorios con k y número de registros únicos conocidos. Se compara lo medido con lo sembrado. | 5 a 200 clases | 500 |
| 6 | Latencia | Disparidad de tasas, disparidad condicionada y reidentificación sobre conjuntos crecientes. Mediana de 3 ejecuciones. | 1 000 a 1 000 000 filas (condicionada hasta 100 000) | 3 |

## Criterios de aceptación

Se fijan antes de ejecutar y no se cambian después. Si un criterio no se cumple, se reporta como no cumplido.

1. **Falsas alarmas.** En los negativos de los escenarios 1 a 4, la tasa de falsas alarmas es de 5 % o menos en cada tamaño de muestra.
2. **Disparidad de tasas.** Exhaustividad de 95 % o más con razón 0,5 desde 200 por grupo, y de 80 % o más con razón 0,7 desde 1 000 por grupo. Con 50 por grupo solo se reporta: se espera poca potencia y respuestas `INCONCLUSIVE`.
3. **Disparidad condicionada.** Desde 1 000 por grupo: `mediated` detectado en 5 % o menos de las repeticiones y `direct` en 80 % o más.
4. **Disparidad de errores.** Exhaustividad de 80 % o más desde 1 000 por grupo.
5. **Faltantes.** Exhaustividad de 80 % o más en `group` y en `mar`.
6. **k-anonimato.** El k y el número de registros únicos medidos coinciden con los sembrados en el 100 % de las repeticiones.
7. **Latencia.** La disparidad de tasas y la reidentificación tardan menos de 30 s con 100 000 filas. El resto solo se reporta.

## Salidas

`utilidades/simulacion_verificadores.py` escribe `evaluacion/simulacion/resultados.json` (cada escenario con sus conteos) y `evaluacion/simulacion/informe.md` (tablas y cumplimiento de cada criterio).
