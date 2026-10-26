# Criterios de aceptación — validación con auditorías publicadas

**Fijados el 2026-10-20, antes de ejecutar los verificadores sobre estos datos.** Si un criterio se cambia después, se anota
aquí con fecha y motivo, y el caso deja de contar como evidencia a favor.

Qué se valida: que los verificadores **calculen lo mismo que una auditoría publicada** sobre los mismos datos. No se valida
que el sistema «detecte discriminación» (eso no se puede decidir con datos) ni a la Capa 1 (LLM).

## Caso A — COMPAS (ProPublica, «Machine Bias», 2016)
- Datos: `compas-scores-two-years.csv` del repositorio `propublica/compas-analysis`.
- Filtros (los de ProPublica): `days_b_screening_arrest` entre −30 y 30; `is_recid` ≠ −1; `c_charge_degree` ≠ «O»; `score_text` ≠ «N/A». Control: **debe dar 6 172 filas**.
- Decisión: «riesgo alto» = `score_text` ≠ «Low» (puntaje ≥ 5). Resultado real: `two_year_recid`. Grupos: African-American y Caucasian.
- Referencia publicada (ProPublica, tablas de contingencia): FPR negros 44,85 %, blancos 23,45 %; FNR negros 27,99 %, blancos 47,72 %.
- Aceptación:
  1. Las cuatro tasas del verificador (`error_disparity`) coinciden con las publicadas con diferencia ≤ 0,5 puntos porcentuales (el verificador mide la decisión *favorable* = riesgo bajo: TPR = 1 − FPR publicada; la tasa de la otra clase = 1 − FNR publicada).
  2. El estado del hallazgo es SUPPORTED (ambas razones < 0,8 y significativas), coherente con la conclusión publicada de disparidad de errores.
  3. El verificador de disparidad simple (`disparity`) con «riesgo alto» como resultado: la tasa de riesgo alto por grupo coincide con el cálculo directo (≤ 0,1 pp).
- Lectura obligatoria: ProPublica y Northpointe discrepan en *qué* equidad importa (errores iguales frente a calibración). Que el verificador reproduzca los errores **no** dice quién tiene razón; el informe lo debe decir.

## Caso B — Berkeley 1973 (Bickel, Hammel y O'Connell, *Science*, 1975; datos `UCBAdmissions` de R)
- Datos: tabla de 24 celdas (sexo × departamento × admisión), expandida a 4 526 filas. Control: **44,5 % de 2 691 hombres y 30,4 % de 1 835 mujeres** (documentación de R).
- Decisión: `Admit` = «Admitted». Atributo: `Gender`. Factor legítimo declarado: `Dept`.
- Referencia publicada: la disparidad agregada es engañosa; al considerar el departamento desaparece o se invierte levemente (según resúmenes de segunda mano de Bickel et al.: al considerar el departamento no hay evidencia de sesgo contra las mujeres y la brecha agregada se atribuye a que ellas aplican a departamentos más selectivos; **la frase «small but statistically significant bias in favor of women» NO está confirmada**: corregido el 2026-10-23).
- Aceptación:
  1. `disparity` (sin condicionar): razón mujeres/hombres = 0,68 ± 0,01, estado SUPPORTED.
  2. `conditional_disparity` con `Dept`: estado NOT_SUPPORTED y razón estandarizada ≥ 0,8 (no se exige que invierta el signo).
  3. Los números coinciden con un cálculo independiente (tablas con `pandas`, sin el verificador) con diferencia ≤ 0,01 en las tasas.
- Caso de contraste: el mismo verificador **sin** declarar el departamento debe seguir diciendo SUPPORTED. Se muestra para que quede claro que el resultado depende de la declaración humana.

## Qué cuenta como éxito global
Los dos casos cumplen todos sus criterios. Si falla alguno, se reporta como fallo y se investiga; no se ajusta el umbral para que pase.

---
## Enmiendas (hechas DESPUÉS de ver resultados; por eso los criterios originales siguen visibles y sus fallos se reportan)

**Enmienda 1 — 2026-10-20 (COMPAS).** Los criterios originales comparaban con las tasas publicadas usando la muestra filtrada de 6 172 filas.
Al ejecutar, 3 de 4 comparaciones fallaron (p. ej. FPR de negros 42,34 % frente a 44,85 % publicado). Un cálculo directo con `pandas` mostró que
el verificador coincide con el cálculo directo en ambas muestras, y que las cuatro cifras publicadas (44,85; 23,45; 27,99; 47,72) salen **exactamente
del archivo completo de 7 214 filas**, no de las 6 172. La premisa del criterio (de qué muestra provienen las cifras) estaba mal; la tolerancia (0,5 pp) **no** se tocó.
Se agregó la comparación sobre el archivo completo y se exige además que el verificador coincida con el cálculo directo (≤ 0,01 pp) en ambas muestras.
Los criterios originales sobre las 6 172 filas se conservan, marcados `criterio_original`, y **figuran como no cumplidos**.

**Enmienda 2 — 2026-10-20 (Berkeley).** Mi criterio 3 pedía acuerdo con una estandarización directa (tolerancia 0,05, elegida sin base). Falló: 1,05 frente a 1,11.
Son estimadores distintos (el verificador ajusta un modelo logístico con efectos principales de departamento y estandariza; la estandarización directa usa las tasas
observadas por celda, es decir, el modelo saturado con interacción). No es un error de cálculo, pero el criterio estaba mal planteado y **figura como no cumplido**.
Se agregaron dos comprobaciones independientes del mismo estimador: el coeficiente logístico frente a `scikit-learn` (≤ 0,01) y el odds ratio común de Mantel–Haenszel (≤ 0,05).

**Nota a la enmienda 1 (2026-10-20, tras leer el artículo de ProPublica).** El artículo informa 44,9 / 23,5 / 28,0 / 47,7 sobre «más de 7 000 personas»: coincide con el archivo de 7 214 filas. Las 6 172 son la muestra de la página de metodología para los modelos de regresión.

**Corrección 2026-10-23.** En la versión original de este archivo atribuí a Bickel et al. la frase «small but statistically significant bias in favor of women». No pude confirmarla en ninguna fuente y una fuente secundaria la contradice en lo de «significativo». Se retiró del criterio; los criterios numéricos no dependían de ella.

**Corrección 2026-10-24 (a la corrección del 2026-10-23).** Se consiguió una copia archivada del artículo de Bickel, Hammel y O'Connell (1975) y se leyó completa. Su resumen dice literalmente: «If the data are properly pooled, taking into account the autonomy of departmental decision making […] there is a small but statistically significant bias in favor of women». La frase que se había retirado **era correcta**. Además: el artículo analiza **12 763 solicitudes a 101 unidades** (85 en la mayor parte del análisis; 8 442 hombres y 4 321 mujeres, ~44 % y ~35 %); el dataset de R tiene solo los **6 departamentos más grandes (4 526 solicitantes)**, así que nuestra validación confirma la dirección de la conclusión, no reproduce su prueba conjunta de 85 departamentos.
