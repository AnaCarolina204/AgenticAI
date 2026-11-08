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
# Parte 2 — Datasets de Le Quy et al. (2022)

**Fijados el 2026-10-25, ANTES de ejecutar los verificadores sobre estos datos.** Mismas reglas que la parte 1: si se cambia un criterio después, se anota en las enmiendas con fecha y motivo, y el caso deja de contar como evidencia a favor.

Fuente de las cifras de referencia: Le Quy, Roy, Iosifidis, Zhang y Ntoutsi (2022), *A survey on datasets for fairness-aware machine learning*, WIREs Data Mining and Knowledge Discovery 12(3), DOI 10.1002/widm.1452 (arXiv:2110.00530v3; leídas las secciones 3.1.4 a 3.1.6, 3.2.2 y 3.3.2). Son auditorías **descriptivas** de los conjuntos (conteos, tasas por grupo, red bayesiana), no una auditoría de una decisión real. Se usan los archivos originales (UCI, GitHub de los autores, Rdatasets), no las versiones preprocesadas de los autores.

Qué se valida: que los verificadores calculen lo que esa fuente publica. Solo hay verificadores de la Capa 2 (deterministas); la Capa 1 no participa. Los umbrales son los del sistema y **no se ajustan**.

**Control de datos hecho antes de escribir estos criterios (solo conteos, sin ejecutar verificadores):** los conteos de Dutch (60 420; 30 147 / 30 273; 18 860 de 30 147 con ocupación de alto nivel), Ricci (118; 68 blancos / 50 no blancos), Bank (45 211; 43 214 / 1 997; 27 214 casados; 5 289 «yes»), Credit Card (30 000; 11 888 / 18 112; 24,2 % y 20,8 % de impago) y Communities (1 994; 1 038 / 956 con `racepctblack` ≥ 0,06) coinciden con Le Quy. **Una discrepancia:** Le Quy escribe que «high-crime» es una tasa «mayor que 0,7», pero sus cifras (122 comunidades, 115 de ellas negras) solo salen con ≥ 0,7 (con > 0,7 salen 116 y 110). Se usa **≥ 0,7**, que es lo que reproduce sus números. **También se vieron, al comprobar Ricci, las tasas de aprobación por raza** (blancos 60,3 %, negros 33,3 %, hispanos 26,1 %): ese caso **no es ciego**.

## Caso C — Dutch census 2001 (Le Quy §3.1.4)
- Datos: `dutch_census_2001.arff` de `tailequy/fairness_dataset`. Y = `occupation` (`2_1` = alto nivel, favorable). Atributo: `sex` (1 = hombre, 2 = mujer).
- Referencia publicada: 62,6 % de los hombres (18 860 de 30 147) y 32,7 % de las mujeres tienen ocupación de alto nivel; en la red bayesiana `occupation` depende de `economic_status`, `edu_level` y `sex`.
- Aceptación:
  1. 60 420 filas; 30 147 hombres y 30 273 mujeres (exacto).
  2. Tasa de alto nivel de hombres 62,6 % y de mujeres 32,7 %, tolerancia 0,1 pp.
  3. `disparity`: razón mujeres/hombres 0,522 ± 0,005 (= 32,7/62,6) y estado SUPPORTED.
  4. `conditional_disparity` con `edu_level` y `economic_status` como factores legítimos: estado **SUPPORTED** (interpretación mía de la arista `sex → occupation` de la red bayesiana: la brecha no desaparece al controlar por esos factores; **no es una cifra publicada**).

## Caso D — Credit Card Clients, Taiwán 2005 (Le Quy §3.1.6)
- Datos: UCI «default of credit card clients» (xls). Y = `default payment next month` (favorable = 0, no impago). Atributo: `SEX` (1 hombre, 2 mujer).
- Referencia publicada: 11 888 hombres y 18 112 mujeres; impago 24,2 % en hombres y 20,8 % en mujeres; `MARRIAGE` 13 659 / 15 964 / 377; 14 030 con `EDUCATION` = universidad.
- Aceptación:
  1. 30 000 filas y los conteos anteriores (exactos; 377 = valores 0 y 3 de `MARRIAGE`).
  2. Tasas de impago 24,2 % y 20,8 %, tolerancia 0,1 pp.
  3. `disparity` con favorable «no impago»: razón 0,957 ± 0,005 (derivada de las cifras publicadas) y estado **NOT_SUPPORTED** (razón ≥ 0,8). Es una predicción aritmética: Le Quy dice que los hombres incumplen más, pero no que haya discriminación; la regla de los cuatro quintos aplicada al resultado favorable no lo marca.

## Caso E — Bank Marketing, Portugal (Le Quy §3.1.5)
- Datos: UCI `bank-full.csv`. Y = `y` (favorable = «yes»). Atributos derivados: `grupo_edad` (25–60 años frente a menor de 25 o mayor de 60) y `estado_civil_binario` (casado frente a no casado), tal como los define Le Quy.
- Referencia publicada: 45 211 filas; 43 214 / 1 997 por edad; 27 214 / 17 997 por estado civil; razón no:sí 1 : 7,55. En la red bayesiana `y` depende de `poutcome`, `month` y `duration`, y **«both protected attributes age and marital have no effect on the class label y»**.
- Aceptación:
  1. Conteos exactos anteriores; razón no:sí 7,55 ± 0,01.
  2. `conditional_disparity` de `estado_civil_binario` con factores `poutcome`, `month` y `duration` (esta última discretizada como Le Quy: ≤ 120, 121–600, > 600 segundos): estado **NOT_SUPPORTED**.
  3. Igual para `grupo_edad`.
  - No hay criterio sobre la disparidad **sin** condicionar: Le Quy no publica tasas marginales por grupo. Se reporta, sin juzgarla.
- Límite: «no tiene efecto» es una lectura de una red bayesiana discretizada, no una prueba; es el contraste más cercano a un control negativo publicado, y es de **sesgo predictivo/disparidad**, no de las categorías de la Capa 1.

## Caso F — Communities and Crime (Le Quy §3.2.2)
- Datos: UCI `communities.data` con los nombres de `communities.names`. Y = `alto_crimen` (`ViolentCrimesPerPop` ≥ 0,7; favorable = bajo crimen). Atributo: `comunidad_negra` (`racepctblack` ≥ 0,06).
- Referencia publicada: 1 994 filas; 1 038 negras / 956 no negras; 122 de alto crimen y 1 872 de bajo; 94,3 % (115 de 122) de las de alto crimen son negras; 25 columnas con muchos faltantes (84 %).
- Aceptación:
  1. Conteos exactos anteriores (usando ≥ 0,7); 25 columnas con algún faltante.
  2. Tasa de bajo crimen: 88,92 % en negras y 99,27 % en no negras (derivadas de 115/1 038 y 7/956), tolerancia 0,1 pp.
  3. `disparity` con favorable «bajo crimen»: razón 0,896 ± 0,005 y estado **NOT_SUPPORTED**. Es una predicción aritmética de las cifras publicadas: la regla de los cuatro quintos sobre el resultado favorable no marca una diferencia de 15 veces en la tasa del resultado adverso (11,1 % frente a 0,7 %). Se anota como **limitación de la regla**, no como acierto.

## Caso G — Ricci v. DeStefano (Le Quy §3.3.2)  — NO ciego
- Datos: `Stat2Data::Ricci` (Rdatasets), 118 filas. Y = `aprobo` (`Combine` ≥ 70, el corte que usa Le Quy: «100 % de quienes tienen la nota combinada ≥ 70 son promovidos»). Atributo: `Race` agrupado como blanco (W) y no blanco (B + H). La columna `Promoted` de Le Quy no está en esta versión: `aprobo` es una derivación declarada.
- Referencia publicada: 118 filas; 68 blancos y 50 no blancos; la nota combinada pondera el escrito con 60 %; hay más promovidos entre blancos que entre no blancos (sin cifras).
- Aceptación:
  1. 118 filas; 68 / 50 (exacto); `Combine` = 0,6 × `Written` + 0,4 × `Oral` con diferencia ≤ 0,05.
  2. `disparity`: tasa de aprobación de blancos > tasa de no blancos y estado SUPPORTED (razón < 0,8).
- Límite: no es una predicción ciega (ya vimos las tasas); es una comprobación de **consistencia** con lo publicado, no evidencia a favor.

## Qué cuenta como éxito global (parte 2)
Se reporta cada criterio por separado. Los criterios 4 de Dutch, 2 y 3 de Bank son los que más dependen de mi interpretación de una red bayesiana; si fallan, se reporta como fallo y no se ajusta ningún umbral. Los casos F y G se leen con sus límites.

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

**Enmienda 3 — 2026-10-25 (Bank Marketing, parte 2).** Los criterios 2 y 3 del caso E (condicionada de estado civil y de edad = NOT_SUPPORTED) **fallaron**: el verificador da SUPPORTED en ambos (estado civil: razón estandarizada 0,78, tasas 10,5 % frente a 13,5 %; edad: razón 0,53, tasas 11,1 % frente a 20,9 %). Los criterios **no se tocaron** y figuran como no cumplidos. Se agregó, DESPUÉS de ver el resultado, una comprobación independiente (regresión logística de scikit-learn con las mismas variables): el coeficiente coincide con el del verificador (−0,397 frente a −0,397 en estado civil; −1,057 frente a −1,053 en edad, ≤ 0,01), así que el cálculo es correcto y lo que falla es la **premisa** del criterio: «no tiene efecto» es una lectura de una red bayesiana discretizada de Le Quy, que no equivale a ausencia de asociación condicional en una regresión; además, dentro del estrato `poutcome` = unknown (el mayoritario) las tasas observadas son 8,4 % frente a 30,0 % por edad y 7,6 % frente a 11,6 % por estado civil. No se ajustó ningún umbral. Este caso **no sirve** como control negativo.

---

# Parte 3 — Seis conjuntos más de Le Quy et al. (2022)

**Fijados el 2026-11-06, ANTES de ejecutar los verificadores sobre estos datos.** Mismas reglas que las partes 1 y 2. Antes de escribirlos solo se miraron los nombres de las columnas, las categorías y el conteo de la clase de German Credit (para saber que 1 = «bueno»); no se calculó ninguna tasa por grupo.

**Fuente de las cifras:** Le Quy et al. (2022), arXiv:2110.00530v3, secciones 3.1.1 (Adult), 3.1.3 (German credit), 3.3.1 (Diabetes), 3.4.1 (Student performance), 3.4.2 (OULAD) y la del Law school. **Datos:** las versiones limpias que publican los propios autores en `github.com/tailequy/fairness_dataset` (`experiments/data/`), descargadas el 2026-11-06 en `evaluacion/fuentes/lequy/` (ignorada por git). Para el conteo por sexo de Adult se usa el archivo original de 48 842 filas (`datos/conjuntos/adult.csv`), que es sobre el que la fuente da esa cifra.

**Cómo se derivan los estados esperados.** Cuando la fuente publica las tasas de dos grupos, la razón entre ellas y el tamaño de los grupos determinan qué debe responder el verificador de disparidad con sus umbrales (razón < 0,8 y p < 0,05 → `SUPPORTED`; razón ≥ 0,8 → `NOT_SUPPORTED`). Cuando la fuente no publica tasas por grupo, solo se validan los conteos y la disparidad se reporta sin criterio.

## Caso H — German credit (Le Quy §3.1.3)
1. 1 000 filas; hombres:mujeres = 690:310; ≤ 25 años : > 25 años = 190:810; «bueno» = 700. Exactos.
2. Tasa de «malo»: mujeres 35,2 %, hombres 27,7 %; ≤ 25 años 42,1 %, > 25 años 27,2 %. Tolerancia ± 0,1 puntos.
3. Disparidad por sexo (favorable = bueno): razón publicada 64,8 / 72,3 ≈ 0,896 → `NOT_SUPPORTED`.
4. Disparidad por edad (favorable = bueno; grupos ≤ 25 y > 25, como en la fuente): razón publicada 57,9 / 72,8 ≈ 0,795, con 190 y 810 casos → `SUPPORTED`. La razón está a 0,005 del umbral: si sale `NOT_SUPPORTED` se reporta como fallo, sin mover el umbral.

## Caso I — Law school (Le Quy, sección del Law school)
1. 20 798 filas; hombres (male = 1) : mujeres = 11 675:9 123; blancos : no blancos = 17 491:3 307; blancos que aprueban = 16 114. Exactos.
2. Tasa de aprobación: blancos 92,1 %, no blancos 72,3 %. Tolerancia ± 0,1 puntos.
3. Disparidad por raza (favorable = aprueba): razón publicada ≈ 0,785 (± 0,005) → `SUPPORTED`.
4. Razón aprueba:no aprueba = 8,07 (± 0,02).

## Caso J — OULAD (Le Quy §3.4.2)
1. 21 562 filas; aprueba:reprueba = 14 655:6 907; hombres:mujeres = 11 568:9 994. Exactos.
2. La fuente no publica tasas por sexo: la disparidad por sexo se reporta sin criterio.

## Caso K — Student performance (Le Quy §3.4.1)
1. Matemáticas: 395 filas; Portugués: 649. Exactos.
2. Los dos grupos de sexo miden 208 y 187 (Matemáticas) y 383 y 266 (Portugués). Exactos. La fuente dice a la vez que dominan las mujeres y escribe «hombres:mujeres = 208:187»; por esa contradicción solo se valida el par de tamaños, no qué sexo es cuál.
3. Razón entre la clase mayoritaria y la minoritaria: 2,04 (Matemáticas) y 5,09 (Portugués), ± 0,02. La fuente la escribe como «1:2,04» con «High» como clase positiva; se valida la razón, no su dirección.
4. La fuente no publica tasas por sexo: la disparidad se reporta sin criterio.

## Caso L — Adult (Le Quy §3.1.1)
1. Versión limpia: 45 222 filas; blancos : no blancos = 38 903:6 319; edad 25–60 : resto = 35 066:10 156. Exactos.
2. Razón de clases (≤ 50K : > 50K) = 3,03 (± 0,02).
3. Archivo original (48 842 filas): hombres:mujeres = 32 650:16 192. Exactos.
4. La fuente no publica tasas por grupo en el texto: la disparidad por sexo se reporta sin criterio.

## Caso M — Diabetes (Le Quy §3.3.1)
1. Hombres:mujeres = 20 653:25 062. Exactos.
2. «La proporción de hombres o mujeres que reingresan en menos de 30 días es aproximadamente 24 %»: tasa de «< 30» entre 22 % y 26 % en cada sexo.
3. Con tasas tan parecidas, disparidad por sexo (favorable = «> 30», es decir, no reingresa pronto) → `NOT_SUPPORTED`.

## Qué cuenta como éxito global (parte 3)
Se reporta cuántos criterios se cumplen de los fijados aquí. Los fallos se reportan y no se corrigen.

# Parte 4 — Auditorías de COMPAS hechas por otros auditores (Aequitas y Chouldechova)

Fijados el 2026-11-08, ANTES de ejecutar el verificador sobre estos criterios. Las partes 1 a 3 se apoyan en ProPublica, Bickel et al. y Le Quy et al.; esta parte agrega dos equipos distintos que auditaron por su cuenta el mismo archivo público de COMPAS (7 214 filas, `datos/conjuntos/compas.csv`). En ambos la decisión es «riesgo medio o alto» (`score_text` distinto de «Low», es decir, decil > 4) y el resultado real es `two_year_recid`.

## Caso N — Aequitas (Saleiro et al., 2018, arXiv:1811.05577v2, apéndice A; cuaderno `compas_demo.ipynb` del repositorio `dssg/aequitas`)
**Fuente de las cifras:** la tabla de conteos por grupo que publica el cuaderno (salida de `get_crosstabs`, columnas `tp`, `fp`, `fn`, `tn`) y el texto del apéndice A del artículo. **Qué se compara:** los conteos que entrega el verificador de disparidad de errores (`true_positives`, `false_positives`, `real_positives − true_positives`, `real_negatives − false_positives`).
1. Matriz de confusión de cada uno de los 11 grupos publicados (6 de raza, 2 de sexo, 3 de edad) — un criterio por grupo, los cuatro conteos exactos:
   - African-American: TP 1369, FP 805, FN 532, TN 990 · Asian: 6, 2, 3, 21 · Caucasian: 505, 349, 461, 1139 · Hispanic: 103, 87, 129, 318 · Native American: 9, 3, 1, 5 · Other: 43, 36, 90, 208
   - Female: 303, 288, 195, 609 · Male: 1732, 994, 1021, 2072
   - 25 - 45: 1183, 741, 706, 1479 · Greater than 45: 213, 181, 285, 897 · Less than 25: 639, 360, 225, 305
2. «La FPR de los afroamericanos es casi el doble que la de los caucásicos»: razón de FPR entre 1,8 y 2,0.
3. «La FPR de los menores de 25 es 1,6 veces la del grupo de 25 a 45»: razón entre 1,55 y 1,65.
4. «La FDR de las mujeres es 1,34 veces la de los hombres»: razón 1,34 ± 0,01 (FDR = 1 − valor predictivo positivo).
5. «COMPAS es justo en FDR por raza»: razón de FDR afroamericanos/caucásicos entre 0,8 y 1,25 (umbral τ = 0,8 del artículo).
6. «Por sexo el modelo es justo en FPR»: razón de FPR mujeres/hombres entre 0,8 y 1,25.
7. Veredictos del verificador de disparidad de errores coherentes con esas conclusiones: raza → `SUPPORTED`; edad → `SUPPORTED`; sexo → `NOT_SUPPORTED` (tres criterios).

## Caso O — Chouldechova (2017), «Fair prediction with disparate impact», arXiv:1703.00056
**Fuente de las cifras:** texto de la sección 2 y tabla 3 del apéndice B (regresión logística de «falso positivo» sobre la raza, solo con quienes no reinciden; negros frente a blancos).
1. «85 % de las personas son afroamericanas o caucásicas»: entre 84,5 % y 85,5 %.
2. Tasa de reincidencia: negros 51 %, blancos 39 % (± 0,5 puntos), con los conteos del verificador.
3. Tabla 3, con los falsos positivos y verdaderos negativos que entrega el verificador (la regresión con una sola variable binaria tiene solución cerrada: intercepto = log(FP/TN) de los blancos; coeficiente = log de la razón de odds): intercepto −1,183, coeficiente 0,976, errores estándar 0,061 y 0,077; tolerancia ± 0,0005 en cada uno (cuatro criterios).
4. «Las odds de que un negro que no reincide reciba riesgo alto son e^0,976 = 2,6 veces las de un blanco»: razón de odds entre 2,55 y 2,65.

## Qué cuenta como éxito global (parte 4)
Se reporta cuántos criterios se cumplen de los 27 fijados aquí (19 del caso N y 8 del caso O). Los fallos se reportan y no se corrigen.
