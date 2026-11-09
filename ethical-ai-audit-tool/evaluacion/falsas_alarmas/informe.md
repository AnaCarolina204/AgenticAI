# Falsas alarmas con datos reales sin sesgo — informe (2026-11-08)

**Criterios:** `criterios.md`, fijados y guardados en git antes de ejecutar (commit `97d18e9`). **Código:** `utilidades/falsas_alarmas.py`, ejecutado sobre el código del commit `c3d9785`. **Resultados:** `resultados.json`.

En 12 conjuntos de datos reales se barajó al azar la columna del grupo, 200 veces por escenario: los datos siguen siendo reales, pero el grupo ya no guarda relación con el resultado. Todo `SUPPORTED` es una falsa alarma. En total hubo 10 600 auditorías sin sesgo.

| Bloque | Escenarios que cumplen (≤ 8 %) | Falsas alarmas en total (criterio ≤ 5 %) |
|---|---|---|
| Disparidad de tasas, conjuntos completos | 21 de 21 | **0,36 %** (15 de 4 200) |
| Disparidad de tasas, submuestras de 500 filas | 20 de 21 | **2,31 %** |
| Disparidad de errores | 10 de 11 | **2,82 %** |
| **Total** | **54 de 56 criterios** | |

## Lectura
- **Con los conjuntos completos, la herramienta casi nunca da falsas alarmas:** 0 en 19 de los 21 escenarios. Las pocas que hubo aparecen cuando el atributo tiene muchos grupos y algunos son pequeños (raza en Adult y en COMPAS, educación en Credit Card), porque el veredicto compara el grupo de tasa más baja con el de más alta.
- **Con muestras pequeñas (500 filas) las falsas alarmas suben, pero quedan por debajo del 5 % en el total.** No cumplió un escenario: sexo en Adult, con 8,5 %.
- **En la disparidad de errores, el total (2,82 %) cumple.** No cumplió un escenario: edad en German Credit (8,5 %), cuyo grupo de 25 años o menos tiene solo 190 personas. Ya se había advertido antes de ejecutar que la regla de errores, que marca sesgo en la TPR o en la FPR sin corrección, podía no cumplir.
- **En la mayoría de los casos sin sesgo la herramienta responde «no respaldado» o, cuando los datos no alcanzan, «no concluyente»** (por ejemplo, Ricci en el 100 % de las repeticiones).

## Qué sostiene esto y qué no
Sostiene que, sobre datos reales sin relación entre grupo y resultado, la herramienta rara vez reporta un sesgo inexistente, y que la tasa de falsas alarmas se mantiene por debajo del nivel de significancia del 5 %. Confirma con datos reales lo que la simulación mostró con datos sintéticos: el riesgo de falsa alarma aumenta con grupos pequeños. No mide falsas alarmas de la primera capa (el modelo de lenguaje), solo de los verificadores.

## Cómo repetirlo
`python utilidades/falsas_alarmas.py` (unos 8 minutos con varios núcleos). Requiere los datos de `evaluacion/fuentes/lequy/` y `evaluacion/concordancia/datos/` (generados por `utilidades/concordancia/preparar.py`).
