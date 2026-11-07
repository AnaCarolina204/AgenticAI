Redactada el 2026-11-06 después de ver los resultados. Los criterios del plan no se cambiaron.

**1. El criterio de falsas alarmas no se cumple con muestras pequeñas.** Sin sesgo sembrado o con una razón de 0,9, el verificador de disparidad de tasas reporta sesgo en el 6,0 % y el 6,5 % de las repeticiones con 50 casos por grupo, y en el 17,0 % con razón 0,9 y 200 casos por grupo. La disparidad condicionada lo hace en el 7,0 % del escenario `mediated` con 200 por grupo, y la disparidad de errores en el 6,5 % con 1 000 por grupo. Desde 1 000 casos por grupo, la disparidad de tasas y la condicionada no superan el 0,5 %, y la de errores baja al 0,5 % con 5 000.

**Por qué.** La regla del sistema exige una razón menor que 0,8 y una diferencia significativa (p < 0,05). Con grupos pequeños, la razón observada fluctúa mucho alrededor de la sembrada: con una razón real de 0,9 y 200 casos por grupo, la muestra cae por debajo de 0,8 con frecuencia y, en parte de esos casos, la prueba resulta significativa. En la disparidad de errores se comparan dos tasas (verdaderos y falsos positivos) y basta con que una cumpla la regla, sin corregir por comparaciones múltiples; además, la tasa de falsos positivos es baja (0,2) y su razón es más inestable.

**Qué implica.** Con grupos de menos de unos 1 000 casos, una alerta de disparidad debe leerse como un indicio débil, que es como el sistema ya presenta todos sus hallazgos. Una mejora posible, que no se aplicó porque cambiaría la regla después de ver los resultados, es exigir que el intervalo de confianza de la razón (que el verificador ya calcula) quede por debajo de 0,8, y corregir por comparaciones múltiples en la disparidad de errores.

**2. La exhaustividad es alta desde tamaños moderados.** Con razón 0,5 se detecta el 100 % desde 200 casos por grupo; con razón 0,7, el 99 % desde 1 000. Con 50 casos por grupo la mayoría de las respuestas son «no concluyente» (hasta el 50,5 %): el verificador prefiere no concluir antes que adivinar.

**3. La disparidad condicionada distingue una brecha explicada de una directa.** Desde 1 000 casos por grupo, la brecha que se explica por el factor legítimo (`mediated`) nunca se reporta como sesgo y la directa se detecta siempre.

**4. Faltantes.** Los mecanismos que dependen de algo observado (`group`, `mar`) se detectan siempre, y los faltantes al azar (`mcar`) nunca. Los que dependen del propio resultado (`mnar`) no se detectan nunca: es el límite que el hallazgo ya declara, porque ese mecanismo no se puede ver en los datos.

**5. k-anonimato.** El k y los registros únicos coinciden con los sembrados en las 500 configuraciones.

**6. Latencia.** Sin el modelo de lenguaje, la disparidad de tasas tarda unos 12 s con un millón de filas y la reidentificación menos de un segundo; la disparidad condicionada, unos 4 s con 100 000 filas.
