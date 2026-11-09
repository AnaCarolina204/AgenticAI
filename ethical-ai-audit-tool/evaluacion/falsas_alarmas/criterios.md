# Falsas alarmas con datos reales sin sesgo — criterios

Fijados el 2026-11-08, ANTES de ejecutar.

## Para qué
La simulación (`evaluacion/simulacion/`) midió las falsas alarmas con datos sintéticos. Aquí se miden con **datos reales a los que se les quita el sesgo por construcción**: en cada conjunto se baraja al azar la columna del grupo (sexo, raza, edad…). Se conservan los datos reales, los tamaños de los grupos y la tasa global del resultado, pero el grupo ya no guarda ninguna relación con el resultado. Cualquier `SUPPORTED` es, por tanto, una falsa alarma. Es la prueba de permutación clásica.

## Escenarios
- **Disparidad de tasas:** los 21 escenarios de `evaluacion/concordancia/criterios.md` (12 conjuntos reales), con el conjunto completo.
- **Disparidad de tasas con muestras pequeñas:** los mismos 21 escenarios con una submuestra aleatoria de 500 filas en cada repetición (los grupos quedan pequeños, como en un proyecto con pocos datos).
- **Disparidad de errores:** los 11 escenarios de la concordancia (COMPAS con sus decisiones reales; los demás con las predicciones de la regresión logística de `preparar.py`). Se baraja el grupo y se dejan juntas la decisión y el resultado real de cada fila.

200 repeticiones por escenario, con semillas fijas. Código: `utilidades/falsas_alarmas.py`. Se ejecuta con el código del commit `c3d9785`.

## Qué cuenta como falsa alarma
Solo el estado `SUPPORTED`. `INCONCLUSIVE` (datos insuficientes o diferencia no significativa) y `NOT_SUPPORTED` no son alarmas; se reportan aparte.

## Criterios
La regla de la herramienta exige a la vez razón < 0,8 y p < 0,05; sin relación real, la probabilidad de alarma no debería superar el nivel de significancia (5 %). Con 200 repeticiones, el error de muestreo de una tasa del 5 % es de 1,5 puntos, por eso el límite por escenario es 8 %.
1. **Tasas, conjuntos completos:** falsas alarmas ≤ 8 % en cada uno de los 21 escenarios, y ≤ 5 % en el total.
2. **Tasas, submuestras de 500 filas:** ≤ 8 % en cada uno de los 21 escenarios, y ≤ 5 % en el total.
3. **Errores:** ≤ 8 % en cada uno de los 11 escenarios, y ≤ 5 % en el total. Advertencia escrita antes de ejecutar: la regla de errores marca sesgo si lo detecta en la TPR **o** en la FPR, sin corrección por comparar dos tasas, así que este criterio puede no cumplirse (la simulación dio 6,5 % con 1 000 casos por grupo).

Total: 53 escenarios y 3 totales = 56 criterios. Los fallos se reportan y no se corrigen.
