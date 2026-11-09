# Informe de validación con auditorías publicadas (fase 4)

**Fecha:** 2026-10-20 · **Código:** `utilidades/validar_publicadas.py` · **Criterios (fijados antes de ejecutar):** `criterios.md` · **Resultados crudos:** `resultados.json` · **Pruebas automáticas:** `pruebas/test_validacion_publicada.py` (suite completa: 445 pruebas en verde).

## 1. Qué se validó y qué no
Se validó que los verificadores de la Capa 2 de sesgos (**disparidad**, **disparidad condicionada**, **disparidad de errores**) *calculan lo mismo que dos auditorías publicadas* sobre los mismos datos.
**No** se validó: la Capa 1 (modelo de lenguaje), el verificador de faltantes, la reidentificación ni el dictamen. Tampoco se demuestra que el sistema «detecte discriminación»: los datos solo dan indicios.

## 2. Resultado en una tabla
| Caso | Criterios con premisa correcta | Criterios originales no cumplidos |
|---|---|---|
| COMPAS, archivo completo (7 214 filas) | **12 de 12** | — |
| COMPAS, muestra filtrada (6 172 filas) | **9 de 12** (los 9 que miden al verificador contra el cálculo directo) | 3 (comparación con cifras publicadas; ver §3.1) |
| Berkeley 1973 (4 526 filas) | **9 de 10** | 1 (estandarización directa; ver §4.2) |

El resultado completo es **«los verificadores reproducen lo publicado»**, con **4 criterios originales míos que fallaron** y se documentan abajo; ninguno fue por un error de cálculo de los verificadores.

## 3. Caso A — COMPAS (ProPublica, «Machine Bias», 2016)
**Datos y fuente.** `compas-scores-two-years.csv` del repositorio `propublica/compas-analysis`. Referencia leída: la metodología de ProPublica (riesgo alto = puntaje Medio o Alto, es decir ≥ 5; resultado = nuevo arresto en dos años; tasas publicadas: falsos positivos 44,85 % en negros y 23,45 % en blancos; falsos negativos 27,99 % y 47,72 %).

**Resultado (archivo completo, 7 214 filas).** Las cuatro tasas del verificador coinciden con las publicadas a la centésima (44,847; 27,985; 23,454; 47,723). El verificador de errores marca **SUPPORTED**:
- entre quienes **no reincidieron**, la decisión favorable (riesgo bajo) llega al 55,1 % de los afroamericanos y al 76,5 % de los caucásicos (razón 0,72, p < 0,0001);
- entre quienes **sí reincidieron**, llega al 28,0 % y al 47,7 % (razón 0,59, p < 0,0001).

El verificador de disparidad simple da tasa de riesgo alto de 58,8 % frente a 34,8 % (razón de tasas favorables 0,59), igual al cálculo directo con `pandas`.

### 3.1 Criterio original que falló y por qué (enmienda 1)
Mi criterio comparaba contra las cifras publicadas usando la **muestra filtrada de 6 172 filas** (la que describe el artículo). Falló 3 de 4 comparaciones (p. ej., falsos positivos de afroamericanos 42,34 % frente a 44,85 %). Al verificar con un cálculo directo se vio que **las cifras publicadas salen exactamente del archivo de 7 214 filas**, no de las 6 172; el verificador coincide con el cálculo directo en las dos muestras. Se corrigió la *premisa* (qué muestra), no la tolerancia (0,5 pp), y los fallos originales siguen visibles en `resultados.json` (`criterio_original`).
**Confirmado con el artículo (leído el 2026-10-20 a través de la herramienta de lectura, citas literales):** el artículo dice «We obtained the risk scores assigned to more than 7,000 people arrested in Broward County», y su tabla da 44,9 % / 23,5 % («Labeled Higher Risk, But Didn't Re-Offend») y 28,0 % / 47,7 % («Labeled Lower Risk, Yet Did Re-Offend»). Es decir, **el artículo usa el conjunto de más de 7 000 personas; las 6 172 filas son la muestra de la página de metodología para los modelos de regresión**. No es una contradicción de ProPublica; fue mi lectura de cuál muestra correspondía a las tasas. El artículo no define formalmente «riesgo alto» (esa definición, puntaje ≥ 5, viene de la página de metodología).
**Lo que esto enseña:** al reproducir una auditoría ajena, la muestra y los filtros importan tanto como la fórmula; el sistema debe dejar escrito sobre qué filas calculó. Ya lo hace (`rows_total`, `rows_used`).

### 3.2 Lectura obligatoria
Que el verificador reproduzca los errores **no** dice quién tiene la razón. Leí completo a Chouldechova (2017), *Fair prediction with disparate impact* (arXiv:1610.07524), que trata justo este caso: muestra que «las diferencias en falsos positivos y falsos negativos citadas como evidencia de sesgo racial en el artículo de ProPublica son una consecuencia directa de aplicar un instrumento libre de sesgo predictivo a una población en la que la prevalencia de reincidencia difiere entre grupos», con la identidad FPR = p/(1−p) · (1−PPV)/PPV · (1−FNR) (ec. 2.4): si las prevalencias difieren, un puntaje con igual valor predictivo **no puede** tener tasas de error iguales. Ella cita prevalencias de 51 % (negros) y 39 % (blancos).
**Lo verifiqué con los datos de COMPAS (7 214 filas):** prevalencia 51,4 % y 39,4 %; valor predictivo del riesgo alto 63,0 % y 59,1 % (parecidos); y la identidad reproduce las tasas de falsos positivos observadas (44,8 % y 23,5 %).
**Consecuencia para el sistema (hecha el 2026-10-23):** el verificador de errores ahora muestra la prevalencia y el valor predictivo por grupo, y cuando las prevalencias difieren en 0,05 o más (criterio del autor, sin fuente) agrega el límite: una diferencia de errores es esperable aunque la decisión esté calibrada y no debe leerse sola como prueba de sesgo de medición. Dos pruebas nuevas; suite: 454. **Sigue sin decidir cuál de las dos equidades importa**: eso es una decisión normativa, no estadística, y el sistema debe presentarlo así.
**Sin leer:** (Dieterich et al. 2016; la copia del PDF devolvió 404, y el resumen de búsqueda que vi dice que sostiene «paridad predictiva» y critica que ProPublica ignore las tasas base), la respuesta de Northpointe. Corbett-Davies et al. (KDD 2017) sí se leyó en parte (resumen, definiciones y datos): usa los datos de ProPublica y define la paridad condicionada por factores «legítimos», advirtiendo que es difícil restringirse a factores que no se correlacionen con la raza, que es el mismo límite que avisa nuestro verificador condicionado. Del artículo de ProPublica solo leí que Northpointe «does not agree» con el análisis y no revela sus cálculos.

## 4. Caso B — Berkeley 1973 (Bickel, Hammel y O'Connell, *Science*, 1975)
**Datos y fuente.** Tabla `UCBAdmissions` (24 celdas; seis departamentos) expandida a 4 526 filas: 44,5 % de 2 691 hombres y 30,4 % de 1 835 mujeres admitidos (cifras de la documentación de R). Ojo: **no es el conjunto completo del artículo** (12 763 solicitudes, 101 unidades; ~44 % de hombres y ~35 % de mujeres), así que no se reproduce su prueba conjunta de 85 departamentos.
**Referencia (leída completa el 2026-10-24, copia archivada del artículo):** Bickel, Hammel y O'Connell, *Science* 187(4175):398–404, 1975. Tabla 1: 12 763 solicitudes a 101 unidades, 8 442 hombres y 4 321 mujeres, ~44 % y ~35 % admitidos (chi-cuadrado 110,8; 277 mujeres menos de las esperadas). Su resumen: la agregación muestra «un patrón claro pero engañoso de sesgo contra las mujeres»; al desagregar, pocas unidades muestran desviaciones significativas y tantas parecen favorecer a mujeres como a hombres; y «if the data are properly pooled […] there is a small but statistically significant bias in favor of women». **Nuestro dataset de R tiene solo los 6 departamentos más grandes (4 526 de las 12 763 solicitudes)**: confirma la dirección de la conclusión, no reproduce su prueba conjunta de 85 departamentos.

**Resultado.**
| Verificación | Resultado | Referencia |
|---|---|---|
| Disparidad sin condicionar | **SUPPORTED**, razón mujeres/hombres 0,68 (p < 0,0001) | cálculo directo 0,6818 |
| Disparidad condicionada por departamento | **NOT_SUPPORTED**: con el mismo perfil de departamentos, 40,0 % mujeres frente a 38,0 % hombres (razón 1,05, IC95 % 0,97–1,13) | coeficiente logístico de `scikit-learn`: 0,1004 frente a 0,0999 del verificador; odds ratio común de Mantel–Haenszel 1,1053 frente a 1,105 |
| Sin declarar factores | INCONCLUSIVE («no se declararon factores legítimos») | la condicionada exige declaración humana |

La paradoja de Simpson queda reproducida: el sistema da SUPPORTED sin condicionar y NOT_SUPPORTED al condicionar, **y el cambio depende de que una persona declare `Dept` como factor legítimo**. Si esa persona no lo declara, el sistema solo puede decir SUPPORTED en la disparidad simple.

### 4.1 Defecto encontrado y corregido
El resumen de la condicionada decía a la vez «la brecha se reduce» y «la brecha NO se reduce» cuando el signo se invertía (no hay atenuación calculable). Se corrigió en `bias/conditional.py` y se agregó una prueba. Es un hallazgo de esta validación.

### 4.2 Criterio original que falló (enmienda 2)
Pedí acuerdo (±0,05) entre la razón estandarizada del verificador (1,05) y una estandarización directa (1,11). Falló. Son estimadores distintos (modelo con efectos principales de departamento frente a modelo saturado con interacción); no es un error de cálculo, pero el criterio estaba mal planteado y la tolerancia no tenía base. Quedó como **no cumplido**; se reemplazó por dos comprobaciones del *mismo* estimador (scikit-learn, Mantel–Haenszel), que pasan.
**Consecuencia para la interpretación:** con tantas mujeres en departamentos selectivos y departamentos donde ellas están muy por encima (el A), el resultado «a favor de las mujeres» depende del estimador (1,05 con el modelo del verificador; 1,11 con el directo). La conclusión cualitativa (la brecha agregada desaparece) es estable; la magnitud no.

## 5. Qué sostiene esta evidencia y qué no
**Sí:** los tres verificadores calculan correctamente (coinciden con cálculos independientes y con cifras publicadas) en dos conjuntos reales; el sistema distingue la paradoja de Simpson cuando el factor se declara.
**No:**
- Es **un conjunto por verificador** de errores y condicionada: no mide qué tan a menudo acierta en casos nuevos.
- **No** valida el verificador de faltantes (selección), la Capa 1, la reidentificación ni el dictamen.
- Los umbrales (0,8, p < 0,05) siguen siendo **convenciones**; esta validación no los justifica.
- La referencia de Berkeley es de segunda mano (el artículo no se pudo leer). Las de COMPAS (artículo y metodología) se leyeron a través de una herramienta que devuelve extractos, no página completa.
- Que los números coincidan no prueba que Y\* sea correcta: eso depende de lo declarado.

## 6. Pendiente de esta fase
1. Un caso publicado para el **verificador de faltantes / sesgo de selección** (Y ausente por una decisión previa); hoy no hay ninguno.
2. ~~Leer Bickel~~ (hecho el 2026-10-24) y la respuesta de Northpointe, que sigue sin poder abrirse.
3. Revisión por una persona ajena (director) de los criterios y de las enmiendas: yo las escribí y las modifiqué viendo los resultados.
4. Repetir con `evaluacion/validacion_publicada/` en el repositorio versionado y fijar la versión del código (aún sin commit).

## 7. Cómo repetirlo
```
python utilidades/validar_publicadas.py        # sale con código 1 si falla algún criterio no original
python -m pytest pruebas/test_validacion_publicada.py
```
Los datos se descargaron de `raw.githubusercontent.com/propublica/compas-analysis/master/compas-scores-two-years.csv` y de `vincentarelbundock.github.io/Rdatasets/csv/datasets/UCBAdmissions.csv` y están en `evaluacion/fuentes/`.

## 8. Corridas de punta a punta con la Capa 1 (2026-10-21)
Se prepararon `datos/conjuntos/compas.csv` (copia sin cambios del archivo de ProPublica, 7 214 filas, con nombres y fechas de nacimiento) y `datos/conjuntos/berkeley_1973.csv` (4 526 filas) con `utilidades/preparar_publicadas.py`, y sus declaraciones (`*.context.json`). **Las declaraciones las escribí yo** a partir de la documentación: no son independientes (ver `_nota` en cada archivo), y los factores legítimos de COMPAS son los que ProPublica controló en su regresión, que es una elección de quien audita. Se ejecutó `python -m backend.cli audit … --technical` con Gemini real. Resultados: `evaluacion/resultados/{compas,berkeley_1973}-2026-10-21-completo.json`.

| | COMPAS | Berkeley |
|---|---|---|
| Capa 1 (modelo) | 1.er intento: **error 503 de Gemini** (saturación) → solo reglas, sin sospechas (guardado como `compas-…-intento1-sin-llm.json`). 2.º intento: aceptado | aceptado al primer intento |
| Sospechas de la Capa 1 | encuadre (IDC 65/100, subtipo «proxy simplificado»), con citas de ISO 24027 (síntesis propia) y de Hoyos | encuadre e histórico (IDC 45/100), ambos con la misma cita de ISO 24027 |
| Encuadre (errores) | **respaldado** por los datos: entre quienes no reincidieron, riesgo bajo llega al 55,1 % de «African-American» y al 85,2 % de «Other» (razón 0,65) | **no verificable**: no hay resultado real posterior |
| Histórico (disparidad) | la Capa 1 no lo sospechó; **los datos lo respaldan** (razón 0,52); la condicionada por historial, edad y gravedad **persiste** (razón 0,65) | **respaldado** sin condicionar (0,68); la condicionada por departamento da **NOT_SUPPORTED** (1,05) |
| Selección | no verificable (el dataset no tiene filas sin Y) | no verificable |
| Privacidad | `name` identificado como identificador directo; k = 1 con edad, sexo y raza | — |

**Lo que muestra**
- Con el modelo caído, el sistema no inventa: lo dice, usa solo reglas y los verificadores respaldan igual lo que los datos muestran (en el 1.er intento la Capa 1 «no sospechaba» nada y los datos lo contradecían).
- En COMPAS la Capa 1 llegó a una sospecha de encuadre plausible, pero no la de sesgo histórico que los datos respaldan.

**Problemas que se ven (no corregidos)**
1. ~~**Comparación de grupos.**~~ **Corregido el 2026-10-22.** El veredicto sigue comparando el grupo de menor tasa con el de mayor (como la regla de los cuatro quintos), pero ahora el hallazgo trae además **cada grupo con casos suficientes frente a un grupo de referencia**: el de mayor tasa por defecto, o el que declare quien audita (nueva declaración opcional `reference_group`, validada contra los valores del atributo protegido; disponible en el formulario, el chat y el archivo de declaraciones). La interfaz lo muestra en una tabla desplegable (casos, tasa, razón frente a la referencia, p sin corrección). **No cambia el veredicto.** Con `reference_group = Caucasian` COMPAS reproduce la comparación de ProPublica: «African-American» frente a «Caucasian», razón 0,72 en el lado de oportunidad y 0,59 en el de la otra clase, igual que en §3; «Hispanic» y «Other» quedan por encima de 1. 4 pruebas nuevas; suite: 452.
   **Límites:** los p de los pares no están corregidos por comparaciones múltiples (el texto lo dice); no hay un grupo «correcto» de referencia: elegir uno es una decisión de quien audita; y en `compas.context.json` el grupo lo declaré yo para replicar a ProPublica, no es una declaración independiente.
2. ~~**Mensaje principal en Berkeley.**~~ **Corregido el 2026-10-22.** Antes la fila de sesgo histórico decía «confirmado» aunque la condicionada dijera NOT_SUPPORTED. Ahora, si la comparación simple respalda la brecha y la condicionada no persiste, el veredicto de la fila es `explained_by_factors` («los datos muestran la brecha, pero desaparece al controlar por los factores legítimos que declaró quien audita; eso no la descarta: si alguno de esos factores es consecuencia de la discriminación, controlar por él puede ocultarla»). El hallazgo simple se conserva sin cambios (`verifier_status` sigue SUPPORTED) y la interfaz muestra «Brecha explicada por factores declarados» y no la cuenta entre los sesgos respaldados. Si la condicionada persiste o es no concluyente, el veredicto no cambia. Verificado con Berkeley (ahora `explained_by_factors`) y COMPAS (sin cambio). 3 pruebas nuevas; suite: 448.
   **Límite:** la regla se basa en que la persona declaró los factores; si declara uno que es consecuencia de la discriminación, el sistema dirá «explicada» y se equivocará. El texto lo advierte, pero el sistema no puede detectarlo.
3. Una sola corrida por caso, con un modelo que no es determinista; no se pueden afirmar frecuencias.

## 9. Umbrales y fuentes: revisión del 2026-10-23
Se leyeron completos El Emam y Dankar (2008), NIST SP 800-188 (2023), Feldman et al. (2015), Kim (2017) y la declaración de la ASA (2016). Resultado:

| Umbral o regla | Fuente leída | Estado |
|---|---|---|
| Razón 0,8 | 29 CFR 1607.4(D); Feldman et al. 2015 | Convención con fuente; norma de empleo de EE. UU., extenderla a otros usos es criterio del autor |
| k ≥ 5 | El Emam y Dankar 2008 («k = 5» práctica común; riesgo 1/k) | Convención con fuente; solo escenario del fiscal |
| Quién fija el umbral de riesgo | NIST SP 800-188 | Respaldado |
| Chi-cuadrado válido con ≤ 20 % de celdas esperadas < 5 y ninguna < 1 | Kim 2017 | Respaldado; **ahora se aplica** |
| Comparación por pares con Bonferroni | Kim 2017; ASA 2016, principio 4 | Respaldado; **ahora se aplica** |
| V de Cramér 0,10 / 0,30 / 0,50 (df\* = 1) | Kim 2017, tabla 2 (reproduce a Cohen 1988, no leído) | Respaldado de segunda mano |
| α = 0,05 | ASA 2016: advierte contra reglas mecánicas con p < 0,05 | Convención; el veredicto exige además la razón de tasas |
| Mínimo de 30 casos por grupo; AUC 0,60; brecha de prevalencias 0,05; información mutua 0,10 | Ninguna encontrada | Criterio del autor / de otra autoría, sin fuente |

**Cambios al sistema por esta lectura (con 3 pruebas nuevas; suite: 460):**
1. Con más de dos grupos, si la aproximación chi-cuadrado no es fiable (Kim 2017), el hallazgo de disparidad o de errores queda **no concluyente** con el motivo, en vez de «respaldado» con un p dudoso. COMPAS, Adult y Berkeley siguen con prueba fiable y el mismo estado.
2. Las comparaciones por pares se marcan con α corregido por Bonferroni; el p mostrado es el sin corregir. Antes el informe decía «sin corrección».
3. La validación de §2 no cambia: 30 criterios cumplidos y los mismos 4 originales no cumplidos.

**Límites:** Cohen (1988) no se leyó; Kim reproduce su tabla. La corrección de Bonferroni es conservadora. El mínimo de 30 casos sigue sin fuente.

## 10. Verificación de minimización de datos (2026-10-23)
**Qué es.** Un agente nuevo (`MINIMIZATION_AGENT`) en la dimensión de privacidad. Criterio: Hoyos (2025), «Minimización de datos» (un dato no esencial no se recoge ni se guarda; documento académico, no norma), y el Reglamento de IA de la UE, considerando 69 (la minimización se aplica cuando se tratan datos personales).
**Cómo funciona.** El sistema **no sabe** qué columnas necesita el modelo: lo declara la persona auditora (`necessary_columns`, opcional en el formulario y el chat). Sin esa declaración el hallazgo es no concluyente y no se eligen columnas. Con ella, compara con lo que hay en el CSV: separa lo que la auditoría necesita por otro motivo (Y, resultado real, atributo protegido; el Reglamento, art. 10, permite tratar categorías especiales «en la medida en que sea estrictamente necesario» para detectar sesgos), cuenta los factores legítimos como necesarios, y clasifica lo que sobra: identificador directo, cuasi-identificador declarado, cuasi-identificador probable (fecha de nacimiento por su nombre) o «no reconocido». También señala columnas constantes o idénticas a otra.
**Resultado con COMPAS** (necesarias declaradas por la autora como demostración, no independientes): 44 de 53 columnas sin necesidad declarada; 4 con indicio de dato personal (`name`, `first`, `last`, `dob`); 6 columnas redundantes (por ejemplo `decile_score.1` repite `decile_score`).
**Un fallo propio encontrado al probar:** en la primera versión el sistema solo reconocía `name`; `first`, `last` y `dob` salían como «sin indicio personal», lo cual era engañoso. Se amplió el reconocimiento (nombres exactos «first», «last», etc. y fechas de nacimiento por su nombre; «last_login» no se confunde) y se reformuló el texto: «no reconocido» ya no sugiere que esté bien.
**Límites.** No sabe si una columna es dato personal: solo reconoce unas pocas pistas por nombre o forma (lista del autor, sin fuente). No verifica base legal, finalidad ni consentimiento. No prueba cumplimiento del Reglamento. **Sigue sin verificarse** la privacidad diferencial ni las técnicas de anonimización aplicadas. 11 pruebas nuevas; suite: 468. Interfaz vista en navegador real.


Inventario de todas las fuentes, qué se leyó de cada una y qué se tomó: [`../REFERENCIAS.md`](../REFERENCIAS.md).


## 11. Parte 2: datasets de Le Quy et al. (2022) — 2026-10-25
**Código:** `utilidades/validar_lequy.py` · **Criterios (fijados antes de ejecutar):** `criterios.md`, parte 2 · **Resultados crudos:** `resultados_lequy.json` · **Fuente de las cifras:** Le Quy, Roy, Iosifidis, Zhang y Ntoutsi (2022), *WIREs Data Mining and Knowledge Discovery* 12(3), DOI 10.1002/widm.1452 (arXiv:2110.00530v3; leídas las secciones de los cinco datasets). Son descripciones de los conjuntos (conteos, tasas, red bayesiana), no auditorías de una decisión real. Se usaron los archivos originales (UCI, GitHub de los autores, Rdatasets).

| Caso | Criterios cumplidos | No cumplidos |
|---|---|---|
| Dutch census 2001 (60 420 filas) | **8 de 8** | — |
| Credit Card Clients, Taiwán (30 000) | **11 de 11** | — |
| Communities and Crime (1 994) | **10 de 10** | — |
| Ricci v. DeStefano (118) — no ciego | **6 de 6** | — |
| Bank Marketing (45 211) | **6 de 6 + 2 comprobaciones agregadas después** | **2** (condicionada de estado civil y de edad; enmienda 3) |
| **Total** | **43 de 45** | 2 |

**Qué se reproduce.** Todos los conteos de control coinciden con Le Quy; los verificadores reproducen las tasas publicadas (Dutch: 62,6 % de hombres y 32,7 % de mujeres con ocupación de alto nivel; Credit Card: impago 24,2 % y 20,8 %; Communities: bajo crimen 88,92 % y 99,27 %) dentro de la tolerancia fijada de 0,1 pp.

**Lo que no cumplió (Bank Marketing).** Le Quy afirma que edad y estado civil «no tienen efecto» sobre la suscripción. El criterio fijado era que la disparidad condicionada por `poutcome`, `month` y `duration` fuera NOT_SUPPORTED. El verificador dio SUPPORTED en ambos. Una regresión independiente (scikit-learn) da el mismo coeficiente (diferencia ≤ 0,01), así que **el cálculo es correcto y la premisa del criterio era débil**: una red bayesiana discretizada sin arista directa no equivale a ausencia de asociación condicional. En el estrato mayoritario (`poutcome` = unknown) las tasas observadas son 8,4 % frente a 30,0 % por edad. Es un fallo que se reporta, no se corrige; y significa que **Bank Marketing no sirve como control negativo publicado**, por lo que el límite de la ablación (sin negativos) sigue en pie.

**Dos limitaciones que el caso evidencia, no aciertos.**
1. *Communities and Crime:* la regla de los cuatro quintos sobre el resultado favorable (bajo crimen) da razón 0,896 y NOT_SUPPORTED, aunque la tasa del resultado adverso difiere 15 veces (11,1 % frente a 0,7 %). La regla es insensible cuando el resultado favorable es muy frecuente.
2. *Credit Card:* NOT_SUPPORTED con razón 0,957 aunque la diferencia de impago (24,2 % frente a 20,8 %) es estadísticamente grande con 30 000 filas. Coherente con Le Quy, que no afirma discriminación.

**Lo que no es ciego o es interpretación de la autora.** Ricci: las tasas se vieron antes de fijar el criterio, así que es consistencia y no evidencia; además `aprobo` (nota combinada ≥ 70) es una derivación declarada (la columna `Promoted` de Le Quy no está en la versión de Rdatasets). Dutch criterio 4 (condicionada = SUPPORTED) y Bank criterios 2 y 3 son lecturas mías de la red bayesiana; el primero se cumplió y los otros dos no.

**Descubrimiento de datos.** Le Quy escribe que «high-crime» es una tasa «mayor que 0,7», pero sus cifras (122; 115 negras) solo salen con ≥ 0,7. Se usó ≥ 0,7 (verificado con los conteos antes de ejecutar los verificadores).

**Qué sostiene esto.** Que la Capa 2 de disparidad y condicionada *calcula lo mismo que una fuente publicada* en cinco conjuntos más, con 43 de 45 criterios. **No** valida la Capa 1, ni la reidentificación, ni la minimización, ni el dictamen, y no aporta un control negativo para las categorías de la Capa 1.

---

## Parte 3 — Seis conjuntos más de Le Quy et al. (2022), 2026-11-06

**Criterios:** `criterios.md`, parte 3, fijados y guardados en git antes de ejecutar (commit `98e5ebf`). **Código:** `utilidades/validar_lequy_parte3.py`. **Resultados crudos:** `resultados_lequy_parte3.json`. **Datos:** versiones limpias publicadas por los propios autores (`github.com/tailequy/fairness_dataset`).

| Caso | Criterios cumplidos | Estado del verificador de disparidad |
|---|---|---|
| H. German credit | 12 de 12 | Sexo: `NOT_SUPPORTED` (razón 0,897), como se esperaba. Edad: `SUPPORTED` (razón 0,795, a 0,005 del umbral), como se esperaba. |
| I. Law school | 11 de 11 | Raza: `SUPPORTED` (razón 0,785); tasas de aprobación 92,1 % y 72,3 %, iguales a las publicadas. |
| J. OULAD | 5 de 5 | Sexo, sin criterio: `NOT_SUPPORTED` (razón 0,964). |
| K. Student performance | 5 de 6 | Sexo, sin criterio: `NOT_SUPPORTED` en las dos materias (razones 0,906 y 0,934). |
| L. Adult | 8 de 8 | Sexo, sin criterio: `SUPPORTED` (razón 0,364). |
| M. Diabetes | 5 de 5 | Sexo: `NOT_SUPPORTED` (razón 0,993); reingreso en menos de 30 días: 24,5 % y 24,0 %. |
| **Total** | **46 de 47** | |

**Lo que no cumplió (Student performance, Portugués).** La razón entre la clase mayoritaria y la minoritaria es 5,49; la fuente publica 5,09. Los demás conteos de ese archivo (649 filas; 383 y 266 por sexo) coinciden exactamente con la fuente, de modo que la diferencia está en la variable de clase. Con la información disponible no se puede determinar si se trata de una errata de la fuente o de otra versión de los datos; se reporta como fallo y no se ajustó nada.

**Qué sostiene esto.** Con las partes 2 y 3, el verificador de disparidad reproduce las cifras de Le Quy et al. en diez conjuntos de datos, y en los cuatro casos en que la fuente publica tasas por grupo (German por sexo y por edad, Law school, Diabetes) da el estado que esas tasas implican. Igual que en la parte 2, **no** valida la Capa 1, la reidentificación, la minimización ni el dictamen.

---

## Parte 4 — COMPAS auditado por otros equipos: Aequitas y Chouldechova, 2026-11-08

**Criterios:** `criterios.md`, parte 4, fijados y guardados en git antes de ejecutar (commit `b1b04ee`). **Código:** `utilidades/validar_auditorias_compas.py`. **Resultados crudos:** `resultados_auditorias_compas.json`.

Las partes 1 a 3 se apoyan en ProPublica, Bickel et al. y Le Quy et al. Esta parte agrega dos auditorías independientes del mismo archivo público de COMPAS: la de Saleiro et al. (2018), del Center for Data Science and Public Policy de la Universidad de Chicago, hecha con Aequitas, y la de Chouldechova (2017), de Carnegie Mellon.

| Caso | Criterios cumplidos | Qué se comparó |
|---|---|---|
| N. Aequitas (Saleiro et al., 2018) | 19 de 19 | Matriz de confusión exacta de los 11 grupos publicados (raza, sexo, edad); las cinco conclusiones del artículo (FPR casi el doble para afroamericanos, 1,6 veces para menores de 25, FDR 1,34 veces para mujeres, FDR justa por raza, FPR justa por sexo); y los veredictos del verificador por raza, edad y sexo. |
| O. Chouldechova (2017) | 7 de 8 | Proporción de afroamericanos y caucásicos; tasas de reincidencia de 51 % y 39 %; los cuatro valores de la tabla 3 (intercepto −1,183, coeficiente 0,976, errores estándar 0,061 y 0,077). |
| **Total** | **26 de 27** | |

**Lo que no cumplió.** La autora escribe que la razón de odds es «e^0,976 = 2,6»; el criterio fijado fue entre 2,55 y 2,65. La herramienta obtiene 2,654: el coeficiente coincide con el publicado (0,976) y e^0,976 es 2,654, de modo que la diferencia está en cómo la fuente expresó ese número y en lo estrecho del rango fijado. Se reporta como fallo y no se ajustó.

**Qué sostiene esto.** Que el verificador de disparidad de errores reproduce, conteo por conteo, la auditoría publicada de un segundo equipo, y que sus veredictos coinciden con las conclusiones de ese equipo. **No** valida la Capa 1 ni el dictamen.

Con esta parte, la validación con auditorías publicadas suma **145 de 153 criterios** en 13 conjuntos de datos y cinco equipos auditores: 30 de 34 frente a ProPublica y Bickel et al. (parte 1), 89 de 92 frente a Le Quy et al. (partes 2 y 3) y 26 de 27 frente a Saleiro et al. y Chouldechova (parte 4). La concordancia con AIF360, Aequitas y pyCANON está en `evaluacion/concordancia/`.
