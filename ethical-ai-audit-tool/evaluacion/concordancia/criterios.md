# Concordancia con herramientas de otros auditores — criterios

Fijados el 2026-11-08, ANTES de ejecutar ninguna comparación.

## Para qué
La herramienta calcula sus métricas con su propio código y con Fairlearn (Microsoft). Para comprobar que los números no dependen de esa implementación, se calculan las mismas cantidades sobre los mismos datos con tres herramientas desarrolladas por otros equipos, que no comparten código con la herramienta:

| Herramienta | Autoría | Qué se compara |
|---|---|---|
| AIF360 0.6.1 | IBM Research (Bellamy et al., 2018) | tasas de resultado favorable por grupo; TPR y FPR por grupo |
| Aequitas 1.1.0 | Center for Data Science and Public Policy, Universidad de Chicago (Saleiro et al., 2018) | tasas por grupo (`pprev`); matriz de confusión, TPR y FPR por grupo |
| pyCANON 1.3.6 | IFCA-CSIC (Sáinz-Pardo Díaz y López García, 2022) | k del k-anonimato; ℓ de la diversidad-ℓ; ℓ por entropía; número de clases de equivalencia |

Las tres se instalan en un entorno aparte (`requisitos_referencia.txt`) para que no se mezclen con las versiones del proyecto.

## Escenarios
Cada escenario es un conjunto, una variable de resultado y un atributo. Los datos son los de `datos/conjuntos/` y las versiones limpias de Le Quy et al. en `evaluacion/fuentes/lequy/` (ignorada por git).

**Disparidad de tasas** (resultado favorable → grupo): Adult original (> 50K; sexo, raza) · COMPAS (riesgo bajo; raza, sexo, edad) · German credit (bueno; sexo, edad ≤ 25) · Law school (aprueba; raza, sexo) · OULAD (Pass; sexo, discapacidad) · Student Matemáticas y Portugués (High; sexo) · Diabetes (> 30; sexo, raza) · Dutch census (ocupación alta; sexo) · Credit Card Clients (no impago; sexo, educación) · Bank Marketing (yes; estado civil) · Ricci (promovido = puntaje combinado ≥ 70, como en Le Quy et al.; raza) · Berkeley 1973 (admitido; sexo).

**Disparidad de errores** (decisión, resultado real → grupo): COMPAS (riesgo medio o alto, reincide; raza, sexo, edad). Para los demás conjuntos, que no traen decisiones de un modelo, se generan predicciones con una regresión logística con validación cruzada de 5 particiones (`random_state = 0`, umbral 0,5, variables: todas salvo el resultado y el atributo protegido, categóricas en *one-hot*): German (sexo, edad), Adult (sexo, raza), Law school (raza), Credit Card (sexo), Bank (estado civil), Diabetes (sexo). Las predicciones se guardan en un archivo y las cuatro herramientas leen el mismo archivo: el modelo no se evalúa, solo sirve para tener decisiones reales sobre las que medir errores.

**Privacidad** (cuasi-identificadores; atributo sensible): Adult con la configuración del ejemplo publicado de pyCANON (age, education, occupation, relationship, sex, native-country; income) · Adult (age, sex, race; occupation) · COMPAS (age, sex, race; c_charge_degree) · German (age, sex, marital-status; purpose) · Diabetes (age, gender, race; readmitted) · Student Portugués (age, sex, address, famsize; health) · Law school (age, male, race; pass_bar) · OULAD (age_band, gender, region, imd_band; disability) · Credit Card (AGE, SEX, EDUCATION, MARRIAGE; default) · Bank (age, job, marital, education; y). Los valores faltantes de los cuasi-identificadores se reemplazan por la etiqueta «(faltante)» en el archivo que leen ambas herramientas, porque pyCANON descarta las filas con faltantes y la herramienta no.

## Criterios
1. **Tamaño de cada grupo:** idéntico en todas las herramientas.
2. **Tasa por grupo, TPR y FPR:** diferencia absoluta ≤ 10⁻⁹ entre la herramienta y cada referencia (son cocientes de los mismos enteros).
3. **Razón y diferencia entre la tasa más baja y la más alta** (entre los grupos que la herramienta considera comparables): la herramienta las redondea a 4 decimales, así que la diferencia con la referencia debe ser ≤ 0,00005.
4. **k, ℓ y número de clases de equivalencia:** idénticos.
5. **ℓ por entropía:** pyCANON devuelve la parte entera de exp(H mínima); la herramienta la redondea a 3 decimales. Concuerdan si la parte entera de la cifra de la herramienta es igual a la de pyCANON.

Cada escenario cuenta como un criterio que se cumple solo si concuerdan TODAS sus cantidades con TODAS las referencias que aplican. Se informa además el número de valores individuales comparados.

## Qué cuenta como éxito global
Se reporta cuántos escenarios concuerdan. Una discrepancia se investiga y se explica, pero no se corrige el criterio después de verla.

## Enmiendas
1. (2026-11-08, al ejecutar por primera vez, antes de ver ningún resultado de comparación) El escenario de privacidad de Law school fijado arriba usa `age`, pero el archivo de Le Quy et al. no tiene esa columna. Se reemplaza por los cuasi-identificadores `male`, `race`, `fam_inc`, `tier` con el mismo atributo sensible (aprobar el examen). El escenario original no se pudo ejecutar.
