# Fuentes de las auditorías publicadas y de los umbrales

Qué documentación hay de cada auditoría previa, cuánto de ella se leyó y para qué se usó. «Completo» = se leyó el texto entero; «parcial» = solo las secciones que se indican; «extracto» = lo devolvió una herramienta de lectura de páginas web (citas literales cortas, no la página completa); «resumen» = solo un resumen de segunda mano; «no leído» = no se pudo abrir.

Los documentos de acceso abierto están descargados en `evaluacion/fuentes/documentos/` (carpeta ignorada por git: no se redistribuyen). Los datos de terceros están en `evaluacion/fuentes/` y `datos/conjuntos/` (también ignorados).

## Casos de la validación

### COMPAS (ProPublica, Broward, 2013–2014)
| Fuente | Qué se leyó | Qué se tomó |
|---|---|---|
| Datos: `propublica/compas-analysis`, `compas-scores-two-years.csv` (7 214 filas) | descargados | los datos del caso |
| ProPublica (2016), «Machine Bias» — propublica.org/article/machine-bias-risk-assessments-in-criminal-sentencing | extracto | «more than 7,000 people»; tabla 44,9 % / 23,5 % (riesgo alto sin reincidir) y 28,0 % / 47,7 % (riesgo bajo y reincidió) |
| ProPublica, «How We Analyzed the COMPAS Recidivism Algorithm» — propublica.org/article/how-we-analyzed-the-compas-recidivism-algorithm | extracto (resumen de la herramienta) | riesgo alto = puntaje ≥ 5 (Medio o Alto); desenlace = nuevo arresto en dos años; muestra de 6 172 para los modelos; tasas 44,85 / 23,45 / 27,99 / 47,72 |
| Chouldechova, arXiv:1610.07524 (v1, 2016), *Fair prediction with disparate impact* | **completo** | identidad FPR = p/(1−p) · (1−PPV)/PPV · (1−FNR); prevalencias 51 % y 39 %; verificada con los datos |
| Corbett-Davies, Pierson, Feller, Goel y Huq, KDD 2017, arXiv:1701.08230v4, *Algorithmic decision making and the cost of fairness* | **parcial**: resumen, introducción, definiciones y descripción de los datos | usa los datos de ProPublica (3 377 personas para reincidencia violenta); define la paridad estadística condicionada por factores «legítimos» y advierte que es difícil restringirse a factores que no se correlacionen con la raza |
| Northpointe / Dieterich et al. (2016), respuesta a ProPublica | **parcial** (PDF de 39 páginas en `documentos/northpointe_dieterich_2016.pdf`; resumen ejecutivo y contenido leídos, no los apéndices) | rechaza que COMPAS sea sesgado contra negros: sostiene «accuracy equity» y paridad predictiva y critica que ProPublica ignore las tasas base (0,39 contra 0,51 de reincidencia general) |

### Berkeley 1973
| Fuente | Qué se leyó | Qué se tomó |
|---|---|---|
| Datos: `UCBAdmissions` de R (Rdatasets), 24 celdas, 4 526 solicitantes | descargados | los datos del caso; 44,5 % de 2 691 hombres y 30,4 % de 1 835 mujeres (documentación de R, vía búsqueda) |
| Bickel, Hammel y O'Connell (1975), *Science* 187(4175):398–404 | **completo** (copia archivada, `documentos/bickel_1975_wayback.pdf`, con errores de reconocimiento de texto) | 12 763 solicitudes a 101 unidades; ~44 % de hombres y ~35 % de mujeres; el resumen confirma la frase «small but statistically significant bias in favor of women» al agrupar por departamento. Nuestro dataset de R es solo el subconjunto de los 6 departamentos más grandes |

### Documentación de los datasets (auditorías publicadas de la documentación)
| Fuente | Qué se leyó | Qué se tomó |
|---|---|---|
| Fabris, Messina, Silvello y Susto (2022), *Algorithmic fairness datasets: the story so far*, Data Mining and Knowledge Discovery, DOI 10.1007/s10618-022-00854-z (arXiv:2202.01711v4) | **parcial**: resumen y §4.1 a 4.4 (Adult, COMPAS, German Credit) | fichas y limitaciones de los tres datasets más usados. Adult: tarea «artificial», umbral de 50 000 $ arbitrario, ~7 % de valores faltantes, subdeclaración de ingresos, topes, categorías raciales obsoletas, filtrado «algo arbitrario». COMPAS: las etiquetas codifican **re-arresto, no re-ofensa**; datos de historial mediados por prácticas policiales; identificadores directos junto a raza e historial. German Credit: error de codificación del sexo |
| Ding, Hardt, Miller y Schmidt, *Retiring Adult: New Datasets for Fair Machine Learning*, arXiv:2108.04884v3 (el PDF no indica el foro; la página de NeurIPS lo lista como presentación oral de NeurIPS 2021 (neurips.cc/virtual/2021/oral/26855, vista en una búsqueda, 2026-10-24)) | **parcial**: resumen | revela idiosincrasias de UCI Adult que limitan su validez externa; propone conjuntos nuevos |
| Obermeyer, Powers, Vogeli y Mullainathan (2019), *Science*, DOI 10.1126/science.aax2342 | **parcial** (texto del artículo, copia de la FTC: `documentos/obermeyer_2019_science.pdf`, leídos resumen, Tabla 2 y discusión; 2026-10-24); además de **segunda mano** se leyó una presentación de curso (K. Markert, Univ. Heidelberg, `documentos/obermeyer_2019_heidelberg.pdf`): «costs not a good proxy label for health → label bias»; con otras etiquetas, % de pacientes negros en el grupo de mayor riesgo: costo total 14,1 %, costo evitable 21,0 %, salud (condiciones crónicas activas) 26,7 %. **La Tabla 2 del artículo confirma esas cifras** (fracción de pacientes negros en el grupo de mayor riesgo: 0,141 / 0,210 / 0,267) y el artículo afirma que con calibración sobre costos «one could call the algorithm unbiased», pero hay sesgo respecto de la salud: sesgo de etiqueta; datos y README del repositorio `gitlab.com/labsysmed/dissecting-bias` leídos | el repositorio publica un conjunto **sintético** que replica sus resultados (48 784 filas, 160 columnas; el original no se puede compartir por privacidad). Lo que se sabe del artículo es de segunda mano: usa el costo como sustituto de la necesidad de salud |
| German Credit (UCI Statlog), `german.doc` | descargado | documentación original del dataset |

### Adult (UCI)
| Fuente | Qué se leyó | Qué se tomó |
|---|---|---|
| `adult.names` (dentro de `pruebas/datos_de_prueba/adult.zip`) | **completo** | la tarea («determine whether a person makes over 50K a year»), la selección de registros, 48 842 filas y 23,93 % de ingresos > 50K |
| Auditorías publicadas de Adult | Fabris et al. (2022) y Ding et al. (2021), arriba | auditan su **documentación y validez**, no una decisión que se haya tomado con él: Adult **no tiene un valor de referencia publicado** (tasas, razones) con el cual comparar |

## Fuentes de los umbrales y del método (todas leídas)
| Fuente | Cuánto | Respalda |
|---|---|---|
| 29 CFR 1607.4(D), regla de los cuatro quintos | completo | umbral 0,8 (norma de empleo de EE. UU.) |
| Feldman et al., KDD 2015, arXiv:1412.3756 | **completo** | regla del 80 % aplicada a aprendizaje automático |
| El Emam y Dankar, JAMIA 15(5), 2008 | **completo** (HTML local) | k = 5 como práctica común; riesgo máximo 1/k |
| NIST SP 800-188 (2023) | **completo** (PDF local) | definición de k-anonimato; el umbral de riesgo lo fija el custodio |
| Sweeney (2002), «k-anonymity: a model for protecting privacy», IJUFKS 10(5):557–570 (14 págs.) | **parcial** (PDF local, copia abierta de UBC): definiciones del cuasi-identificador (def. 2) y del k-anonimato (def. 3): cada secuencia de valores del cuasi-identificador aparece al menos k veces. No se leyeron los ataques de enlace ni las secciones de políticas | definición formal de k-anonimato y de cuasi-identificador |
| Sweeney (2002), «Achieving k-anonymity privacy protection using generalization and suppression», IJUFKS 10(5):571–588 (18 págs.) | **parcial** (PDF local, descargado por la autora): resumen y definiciones 1–6. No se leyeron los algoritmos MinGen, Datafly y µ-Argus ni su comparación | generalización = reemplazar un valor por otro menos específico pero coherente; supresión = no publicar un valor; requisito de k-anonimato de una tabla generalizada (k ≥ 2); generalización k-mínima (def. 4); métrica de precisión Prec (def. 5), que mide la pérdida por generalización y supresión y **requiere una jerarquía de generalización por atributo**; distorsión k-mínima (def. 6) |
| Article 29 Data Protection Working Party (2014), *Opinion 05/2014 on Anonymisation Techniques* (WP216), 37 págs. | **parcial** (PDF local, descargado del sitio de la Comisión Europea): los tres riesgos (aislar, vincular, deducir), k-anonimato (§3.2.1) y ℓ-diversidad y t-cercanía (§3.2.2). No se leyeron las demás técnicas (aleatorización, privacidad diferencial, seudonimización) | tres riesgos de reidentificación: *singling out*, *linkability* e *inference*; el k-anonimato **no previene ninguna inferencia**: si los k registros comparten el valor, deducirlo es trivial; error frecuente: **subir k reduciendo los cuasi-identificadores**; ℓ-diversidad exige al menos ℓ valores distintos por clase, pero **no protege si los valores están repartidos de forma desigual** y sigue expuesta a inferencia probabilística |
| Dankar, El Emam, Neisa y Roffey (2012), *BMC Med Inform Decis Mak* 12:66 | **parcial** (texto completo en XML, Europe PMC, acceso abierto CC BY): resumen, métodos y conclusiones. No se leyeron las fórmulas de los estimadores ni los resultados por conjunto | la unicidad en la población se **estima** cuando solo hay una muestra; **ningún estimador funcionó bien en todas las condiciones** (Zayatz, binomial negativa deslizante, Pitman y µ-Argus); los autores proponen una regla de decisión según la fracción de muestreo; evaluado solo con datos clínicos |
| Machanavajjhala et al., ACM TKDD 1(1), art. 3, 2007 (53 págs.) | **parcial** (PDF local, copia del sitio de un autor): ataque de homogeneidad (§1.1), principio de ℓ-diversidad y definiciones 4.1 y 4.2 (§3–4), y conclusiones y referencias (pp. 43–52). No se leyeron las pruebas, los algoritmos ni los experimentos | ataque de homogeneidad; un bloque es ℓ-diverso si tiene al menos ℓ ≥ 2 valores sensibles «bien representados»; la ℓ-diversidad por entropía (def. 4.1) implica al menos ℓ valores distintos; el artículo no fija un valor de ℓ; no trata varios atributos sensibles ni atributos sensibles continuos |
| Kim (2017), *Restor Dent Endod* 42(2):152–155 | **completo** (XML local) | supuesto del chi-cuadrado; Bonferroni; V de Cramér (0,10 / 0,30 / 0,50) |
| ASA (Wasserstein y Lazar, 2016) | **completo** (copia web, no guardada) | advertencia contra el umbral mecánico p < 0,05 |
| Suresh y Guttag, arXiv:1901.10002; Mehrabi et al., arXiv:1908.09635 | completos (PDF local) | tipos de sesgo; definiciones de equidad |
| Lakkaraju et al., KDD 2017; Selbst et al., FAT* 2019; Gebru et al. (datasheets) | leídos en sesiones anteriores | etiquetas selectivas; abstracciones; datasheet |
| Hoyos (2025), Reglamento de IA de la UE, NIST AI 100-1, IEEE 7000, síntesis de ISO 24027 | en `datos/normas/` (varios ignorados por licencia) | normas y marco de la Capa 1 |

## Sin leer (no usar como respaldo)
Rubin (1976), Heckman, Firth, Krinsky–Robb, Katz, Sweeney (2002), Cohen (1988), (Obermeyer y Northpointe ya se leyeron en parte, ver arriba).

## Búsqueda de etiquetas negativas (2026-10-24)
Se buscó una auditoría publicada que afirme explícitamente **ausencia** de un sesgo para tener controles. Hallazgos: Le Quy et al. (2022, WIREs DMKD, arXiv:2110.00530) describe 15 conjuntos y detecta sesgo histórico respecto a raza en los criminológicos, pero no declara conjuntos «sin sesgo» (leído solo con búsqueda de términos); Obermeyer (vía presentación de curso) ofrece un contraste, no un control: la etiqueta «salud» reduce el sesgo respecto de «costo» pero no lo elimina. No se encontró una auditoría que afirme «no hay sesgo de encuadre/histórico/selección» en un conjunto.

### Skeem y Lowenkamp (PCRA) — hallazgo negativo, de otra categoría
Skeem y Lowenkamp, *Risk, Race, & Recidivism: Predictive Bias and Disparate Impact* (borrador SSRN 2687339, 5-nov-2015, copia en `documentos/skeem_lowenkamp_ssrn2687339.pdf`; **resumen y secciones de métodos leídos con búsqueda, no completo**): con 34 794 delincuentes federales (17 397 negros, 17 397 blancos) encuentran «no real evidence of test bias» para el PCRA frente a re-arresto (un puntaje significa lo mismo en ambos grupos), pero sí diferencia media de puntajes (d = 0,43 en el borrador; la versión publicada en *Criminology* 2016 da otras cifras según una búsqueda: d = 0,34 y 66 %). **Cita solo la versión publicada.** Es un negativo de *sesgo predictivo* (lo que miden las Capas 2 de disparidad de errores), **no** de encuadre, histórico ni selección (el desenlace sigue siendo re-arresto). Los datos no son públicos.

**Actualización (2026-10-24, tarde):** se leyeron Obermeyer (artículo, parcial) y Northpointe (parcial). Skeem y Lowenkamp sigue siendo solo el **borrador de SSRN**; falta la versión de *Criminology*. Northpointe y Skeem son negativos de **sesgo predictivo**, no de las categorías de la Capa 1.

## Fuentes de la regla de coordinación privacidad–sesgos (orquestador raíz)
| Fuente | Cuánto | Respalda |
|---|---|---|
| Reglamento (UE) 2024/1689, **art. 10(5)** (`datos/normas/normativas/texto_limpio/ReglamentoIAUE.md`, líneas 1118–1131) y considerando 70 | **completo el apartado** (letras a–f leídas) | se pueden tratar categorías especiales de datos «en la medida en que sea estrictamente necesario» para detectar y corregir sesgos, si no basta con datos sintéticos o anonimizados y con garantías de seguridad, acceso, no transferencia, borrado y registro de las razones |
| Veale y Binns (2017), *Big Data & Society* 4(2), DOI 10.1177/2053951717743530 (`documentos/veale_binns_2017.pdf`, copia abierta de UCL, 17 págs.) | **parcial**: resumen e introducción (apartado sobre minimización y atributos sensibles, líneas 296–345 del texto extraído); resto no leído | la minimización de datos del RGPD choca con la necesidad de tener atributos sensibles para auditar equidad: «fairness-aware machine learning seems to require organisations to do exactly that»; los autores no resuelven el conflicto legal |
| Andrus et al. (2021), FAccT, arXiv:2011.02282 | **no leído** (solo resumen de búsqueda) | evidencia empírica (38 entrevistas) de la tensión; no usar como respaldo hasta leerlo |

## Parte 2 de la validación (2026-10-25): Le Quy et al. (2022)
| Fuente | Qué se leyó | Qué se tomó |
|---|---|---|
| Le Quy, Roy, Iosifidis, Zhang y Ntoutsi (2022), *A survey on datasets for fairness-aware machine learning*, WIREs DMKD 12(3), DOI 10.1002/widm.1452, arXiv:2110.00530v3 (`documentos/lequy_2110.00530.pdf`) | **parcial**: secciones de Dutch (§3.1.4), Bank (§3.1.5), Credit Card (§3.1.6), Communities (§3.2.2) y Ricci (§3.3.2) | conteos y tasas por grupo de cada conjunto, y las lecturas de su red bayesiana; ver `criterios.md` parte 2 |
| Datos (en `evaluacion/fuentes/lequy/`, ignorada por git) | descargados 2026-10-25 | Dutch: `tailequy/fairness_dataset`; Bank, Credit Card y Communities: UCI (ids 222, 350, 183); Ricci: `Stat2Data::Ricci` en Rdatasets (no es la versión de Le Quy: sin columna `Promoted`) |
