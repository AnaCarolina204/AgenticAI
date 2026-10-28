# Fuentes por descargar

Lista de lo que hay que descargar y leer antes de implementar los verificadores nuevos de sesgos y privacidad, y para cerrar las referencias que la tesis cita sin haber leído. Preparada el 27 de octubre de 2026.

**Cómo usar este documento**

1. Guarda cada archivo en `evaluacion/fuentes/documentos/` con el nombre sugerido. Esa carpeta no se sube a GitHub (ver `.gitignore`).
2. Léelo, o al menos el apartado que se indica en «Qué buscar». Una fuente solo cuenta como respaldo si se leyó, y `REFERENCIAS.md` registra cuánto.
3. Avísame cuando estén; yo los leo, anoto en `REFERENCIAS.md` qué se tomó de cada uno (completo, parcial o solo resumen) y recién entonces los uso como respaldo de un umbral o de un criterio.

**Estado de verificación.** La columna «Verif.» dice qué comprobé:
- ✔ la referencia (autores, título, año, revista, DOI o identificador) se comprobó en la web el 27-oct-2026;
- ◐ está escrita de memoria y **no** se comprobó: confirma los datos al descargar, antes de citarla.

Las direcciones web están tal como las encontré; no abrí todas las páginas, así que una puede estar caída o pedir acceso institucional (la biblioteca de la UNAL suele resolverlo).

## Qué ya está respaldado y qué se desbloquea con estas descargas

Los tres verificadores propuestos (diversidad-l, simulación de anonimización y representación) **ya tienen respaldo en lo que leímos**: NIST SP 800-188 (diversidad-l, supresión y generalización), Suresh y Guttag y Mehrabi et al. (sesgo de representación). Las descargas del nivel 1 permiten respaldarlos de primera mano en vez de «según NIST». Las del nivel 2 desbloquean verificadores que hoy **no** se pueden hacer con respaldo.

## Nivel 1. Privacidad: respaldo de primera mano

| # | Referencia | Para qué | Dónde | Acceso | Verif. | Archivo sugerido |
|---|---|---|---|---|---|---|
| 1 | Machanavajjhala, A., Kifer, D., Gehrke, J., & Venkitasubramaniam, M. (2007). ℓ-diversity: Privacy beyond k-anonymity. *ACM Transactions on Knowledge Discovery from Data, 1*(1), Art. 3. DOI 10.1145/1217299.1217302. (Versión previa: ICDE 2006.) | Verificador de diversidad-l: definición y por qué k-anonimato no basta si todos comparten el valor sensible. | **Ya descargado el 27-oct** (copia abierta del sitio de un autor: [cs.rochester.edu](https://www.cs.rochester.edu/~muthuv/ldiversity-TKDD.pdf)) y leído en parte; ver `REFERENCIAS.md` | abierto | ✔ | `machanavajjhala_2007_ldiversity_tkdd.pdf` |
| 2 | Sweeney, L. (2002). k-anonymity: A model for protecting privacy. *International Journal on Uncertainty, Fuzziness and Knowledge-Based Systems, 10*(5), 557–570. DOI 10.1142/S0218488502001648. | Origen del k-anonimato y de la generalización y supresión. Hoy la tesis la lista como «mencionada y no leída». | **Ya descargado el 27-oct** (copia abierta: [cs.ubc.ca](https://www.cs.ubc.ca/~laks/cpsc504/kanonymity.pdf)) y leído en parte; ver `REFERENCIAS.md` | abierto | ✔ | `sweeney_2002_kanonymity_modelo.pdf` |
| 3 | Article 29 Data Protection Working Party. (2014). *Opinion 05/2014 on Anonymisation Techniques* (WP216), adoptada el 10 de abril de 2014. | Criterios europeos de anonimización: aislar a una persona (*singling out*), vincular registros y deducir atributos (*inference*). Respalda a la vez el k-anonimato y la diversidad-l. | **Ya descargado el 27-oct** (sitio de la Comisión Europea) y leído en parte; ver `REFERENCIAS.md` | abierto | ✔ | `wp216_2014_anonymisation.pdf` |
| 4 | Dankar, F. K., El Emam, K., Neisa, A., & Roffey, T. (2012). Estimating the re-identification risk of clinical data sets. *BMC Medical Informatics and Decision Making, 12*, Art. 66. DOI 10.1186/1472-6947-12-66. | Estimar la unicidad **en la población** a partir de una muestra, que hoy es un límite declarado. Solo si decidimos implementarlo. | **Ya descargado el 27-oct** (texto completo en XML, Europe PMC) y leído en parte; ver `REFERENCIAS.md`. Conclusión: estimar la unicidad en la población es costoso y no hay un estimador único, así que **no** se implementa; sirve para respaldar el límite declarado | abierto (CC BY) | ✔ | `dankar_2012_unicidad.xml` |
| 5 | Li, N., Li, T., & Venkatasubramanian, S. (2007). t-Closeness: Privacy beyond k-anonymity and ℓ-diversity. *Proceedings of the 23rd IEEE International Conference on Data Engineering (ICDE 2007)*. | Solo si queremos ir más allá de la diversidad-l: la distribución del atributo sensible en cada clase debe parecerse a la global. | [cs.purdue.edu](https://www.cs.purdue.edu/homes/ninghui/papers/t_closeness_icde07.pdf) (no la abrí); copia: [CERIAS TR 2007-78](https://www.cerias.purdue.edu/assets/pdf/bibtex_archive/2007-78.pdf) | abierto | ✔ | `li_2007_tcloseness.pdf` |

Qué buscar: en (1), la definición de ℓ-diversidad y el ataque de homogeneidad. En (2), el apartado de generalización y supresión. En (3), los tres riesgos que evalúa para cada técnica. En (4), qué regla de decisión recomienda y bajo qué fracción de muestreo.

## Nivel 2. Sesgos: lo que desbloquea la disparidad interseccional y los proxies

Hoy **no** hay verificador de disparidad interseccional (por ejemplo, raza por sexo) porque ninguna fuente leída lo respalda. Con estas descargas sí se podría.

| # | Referencia | Para qué | Dónde | Acceso | Verif. | Archivo sugerido |
|---|---|---|---|---|---|---|
| 6 | Kearns, M., Neel, S., Roth, A., & Wu, Z. S. (2018). Preventing fairness gerrymandering: Auditing and learning for subgroup fairness. arXiv:1711.05144 (v5). | Por qué auditar solo cada atributo protegido por separado deja pasar subgrupos. Respalda el verificador interseccional. | [arxiv.org/abs/1711.05144](https://arxiv.org/abs/1711.05144) | abierto | ✔ | `kearns_1711.05144.pdf` |
| 7 | Foulds, J., Islam, R., Keya, K. N., & Pan, S. (2018). An intersectional definition of fairness. arXiv:1807.08362 (v3, 2019). | Una definición operativa de equidad interseccional con una razón entre subgrupos. | [arxiv.org/abs/1807.08362](https://arxiv.org/abs/1807.08362) | abierto | ✔ | `foulds_1807.08362.pdf` |
| 8 | Buolamwini, J., & Gebru, T. (2018). Gender shades: Intersectional accuracy disparities in commercial gender classification. *Proceedings of Machine Learning Research, 81*, 77–91 (FAT\* 2018). | Evidencia publicada de que la disparidad interseccional es mayor que la de cada atributo. Sirve como caso de contraste. | [proceedings.mlr.press](https://proceedings.mlr.press/v81/buolamwini18a.html) | abierto | ✔ | `buolamwini_gebru_2018.pdf` |
| 9 | Datta, A., Fredrikson, M., Ko, G., Mardziel, P., & Sen, S. (2017). Proxy non-discrimination in data-driven systems. arXiv:1707.08120. | Definición de proxy y de no discriminación por proxy, para respaldar la detección de variables que delatan el atributo protegido. | [arxiv.org/abs/1707.08120](https://arxiv.org/abs/1707.08120) | abierto | ✔ | `datta_1707.08120.pdf` |
| 10 | Holland, S., Hosny, A., Newman, S., Joseph, J., & Chmielinski, K. (2018). The dataset nutrition label: A framework to drive higher data quality standards. arXiv:1805.03677. | Documentación de qué hay en un dataset (representación, composición). Opcional, apoya el verificador de representación. | [arxiv.org/abs/1805.03677](https://arxiv.org/abs/1805.03677) | abierto | ✔ | `holland_1805.03677.pdf` |
| 11 | Crenshaw, K. (1989). Demarginalizing the intersection of race and sex: A black feminist critique of antidiscrimination doctrine, feminist theory and antiracist politics. *University of Chicago Legal Forum*, 1989(1), 139–167. | Origen del concepto de interseccionalidad. Para citarlo en el marco teórico. | buscar en la biblioteca | variable | ◐ | `crenshaw_1989.pdf` |

Qué buscar: en (6), la definición de subgrupo y por qué el número de subgrupos crece. En (7), la fórmula de la razón interseccional. En (9), la definición de proxy.

## Nivel 3. Cerrar lo que la tesis cita sin haber leído

La tesis (bibliografía, «Mencionadas y no leídas») cita estas fuentes como origen de métodos que el sistema usa o menciona. Hoy no se usan como respaldo; leyéndolas pasan a serlo.

| # | Referencia | Qué respalda en el sistema | Dónde | Acceso | Verif. | Archivo sugerido |
|---|---|---|---|---|---|---|
| 12 | Kamiran, F., & Calders, T. (2012). Data preprocessing techniques for classification without discrimination. *Knowledge and Information Systems, 33*(1), 1–33. DOI 10.1007/s10115-011-0463-8. | **La fórmula de reponderación del módulo de mitigación.** Es la más importante de este nivel. | [link.springer.com](https://link.springer.com/article/10.1007/s10115-011-0463-8); copia: [core.ac.uk](https://files.core.ac.uk/download/pdf/81728147.pdf) | abierto | ✔ | `kamiran_calders_2012.pdf` |
| 13 | Rubin, D. B. (1976). Inference and missing data. *Biometrika, 63*(3), 581–592. DOI 10.2307/2335739. | Los tipos de datos faltantes (MCAR, MAR, MNAR) que usa el verificador de faltantes. | [dash.harvard.edu](https://dash.harvard.edu/entities/publication/73120378-8764-6bd4-e053-0100007fdf3b) | variable | ✔ | `rubin_1976.pdf` |
| 14 | Heckman, J. J. (1979). Sample selection bias as a specification error. *Econometrica, 47*(1), 153–162. | **Revisar antes de descargar:** la tesis la lista entre los métodos que «se usan», pero **no encontré a Heckman en el código** (el verificador de faltantes no aplica su corrección). O se descarga y se lee para citarla en el marco teórico, o se quita de esa frase. Si se cita, las páginas son 153–162 (no 153–161). | [versión de trabajo, NBER](https://www.nber.org/papers/w0172.pdf); la del artículo está en JSTOR | la de trabajo es abierta | ✔ | `heckman_1979.pdf` |
| 15 | Firth, D. (1993). Bias reduction of maximum likelihood estimates. *Biometrika, 80*(1), 27–38. | La corrección para separación en la regresión logística de la disparidad condicionada. | por Biometrika (Oxford) o la biblioteca | variable | ◐ (páginas y DOI sin comprobar) | `firth_1993.pdf` |
| 16 | Katz, D., Baptista, J., Azen, S. P., & Pike, M. C. (1978). Obtaining confidence intervals for the risk ratio in cohort studies. *Biometrics, 34*(3), 469–474. DOI 10.2307/2530610. | El intervalo de confianza de la razón de tasas. | JSTOR / biblioteca | de pago | ✔ | `katz_1978.pdf` |
| 17 | Krinsky, I., & Robb, A. L. (1986). On approximating the statistical properties of elasticities. *The Review of Economics and Statistics, 68*(4), 715–719. | El intervalo por simulación de parámetros. (Hay una versión de trabajo en [McMaster](https://macsphere.mcmaster.ca/handle/11375/5438) con otro título; para citar, usa la del artículo.) | JSTOR / biblioteca | de pago | ✔ | `krinsky_robb_1986.pdf` |
| 18 | Cohen, J. (1988). *Statistical power analysis for the behavioral sciences* (2.ª ed.). Lawrence Erlbaum. | Los umbrales de tamaño del efecto (V de Cramér). | biblioteca | libro | ◐ | `cohen_1988.pdf` |

## Nivel 4. Normas y marco jurídico

| # | Fuente | Para qué | Dónde | Verif. |
|---|---|---|---|---|
| 19 | **Ley 1581 de 2012** (Colombia), protección de datos personales. Diario Oficial n.º 48.587, 18-oct-2012; reglamentada parcialmente por el Decreto 1377 de 2013. | Norma local de privacidad. La tesis la propone como trabajo futuro y la base de conocimiento no la tiene. | [Secretaría del Senado](https://www.secretariasenado.gov.co/senado/basedoc/ley_1581_2012.html) (no la abrí); [Diario Oficial, PDF](https://sidn.ramajudicial.gov.co/SIDN/NORMATIVA/TEXTOS_COMPLETOS/7_LEYES/LEYES%202012%20(1505-1607)/Ley%201581%20de%202012%20(Protecci%C3%B2n%20de%20datos%20personales).pdf) | ✔ |
| 20 | **Marco Ético para la Inteligencia Artificial en Colombia** (Presidencia de la República, versión 1, mayo de 2021). | Marco local de IA. Su portada lo describe como guía de adopción voluntaria. Hay fuentes posteriores que hablan de una versión obligatoria para el sector público (CONPES 4144 y una Guía Ética); **confirma cuál está vigente antes de citarlo.** | repositorio del Dapre (`dapre.presidencia.gov.co/TD/MARCO-ETICO-PARA-LA-INTELIGENCIA-ARTIFICIAL-EN-COLOMBIA-2021.pdf`, según una referencia; no la abrí) | ✔ (existencia); ◐ (vigencia) |
| 21 | Reglamento (UE) 2016/679 (RGPD): artículo 22 y considerando 26 (qué es información anonimizada). | Respaldo europeo de la anonimización y de las decisiones automatizadas. La tesis lo propone como trabajo futuro. | EUR-Lex | ◐ |
| 22 | ISO/IEC 42001:2023 (sistemas de gestión de IA) e ISO/IEC 20889:2018 (técnicas de desidentificación). | Solo si el director las pide: son de pago y no se redistribuyen. | tienda de ISO | ◐ |
| 23 | Barocas, S., & Selbst, A. D. (2016). Big data's disparate impact. *California Law Review, 104*, 671–732. | Marco jurídico de la disparidad de impacto y del proxy. | [SSRN 2477899](https://papers.ssrn.com/abstract=2477899); PDF: [eScholarship](https://escholarship.org/content/qt31b8c97t/qt31b8c97t.pdf) | ✔ (el rango de páginas, ◐) |
| 24 | Hardt, M., Price, E., & Srebro, N. (2016). Equality of opportunity in supervised learning. arXiv:1610.02413. | Respaldo del criterio de igualdad en los errores (la disparidad de errores). Hoy se respalda con Chouldechova y Corbett-Davies. | [arxiv.org/abs/1610.02413](https://arxiv.org/abs/1610.02413) | ✔ |

## Opcionales, solo si el director lo pide

| # | Referencia | Dónde | Verif. |
|---|---|---|---|
| 25 | Dwork, C., & Roth, A. (2014). The algorithmic foundations of differential privacy. *Foundations and Trends in Theoretical Computer Science, 9*(3–4), 211–407. DOI 10.1561/0400000042. Solo para decir con respaldo qué es privacidad diferencial y por qué el sistema **no** la verifica. | [cis.upenn.edu (PDF)](https://www.cis.upenn.edu/~aaroth/Papers/privacybook.pdf) | ✔ |
| 26 | Rocher, L., Hendrickx, J. M., & de Montjoye, Y.-A. (2019). Estimating the success of re-identifications in incomplete datasets using generative models. *Nature Communications, 10*, Art. 3069. DOI 10.1038/s41467-019-10933-3. Muestra que una muestra incompleta no protege. Útil para justificar el límite «la unicidad se mide en la muestra». | [nature.com](https://www.nature.com/articles/s41467-019-10933-3) | ✔ |
| 27 | Sweeney, L. (2002). Achieving k-anonymity privacy protection using generalization and suppression. *International Journal on Uncertainty, Fuzziness and Knowledge-Based Systems, 10*(5), 571–588. Compañero del n.º 2. | **Ya descargado** (por la autora, 27-oct) y leído en parte; ver `REFERENCIAS.md`. Pasa a ser **nivel 1**: respalda la simulación de anonimización | ✔ (confirmado con el PDF: pp. 571–588) |
| 28 | Samarati, P. (2001). Protecting respondents' identities in microdata release. *IEEE Transactions on Knowledge and Data Engineering, 13*(6), 1010–1027. | por IEEE o la biblioteca | ◐ |

## Referencias que solo hay que verificar (no descargar)

Estas ya están en la bibliografía de la tesis marcadas con «[VERIFICAR]». No hace falta leerlas: hay que comprobar los datos de la referencia. Puedo hacerlo yo con búsquedas en la web si me lo pides; quedarían anotadas como comprobadas.

- Dieterich, Mendoza y Brennan (2016), título y autores.
- ProPublica (2016), autores (Angwin, Larson, Mattu y Kirchner) y fecha.
- Obermeyer et al. (2019), volumen y páginas.
- UNESCO (2021), Recomendación sobre la ética de la inteligencia artificial.
- Gebru et al. (2021), *Datasheets for datasets*.
- Wasserstein y Lazar (2016), declaración de la ASA sobre los valores p.
- Selbst et al. (2019), *Fairness and abstraction in sociotechnical systems*.
- Lakkaraju et al. (2017), problema de las etiquetas selectivas.
- Raji et al. (2020), la propuesta la cita con título y autores incompletos.
- Mehrabi et al. (2021), número de artículo de *ACM Computing Surveys*.
- El Emam y Dankar (2008): comprobé en el PDF local que es el volumen 15, número 5, primera página 627 (DOI 10.1197/jamia.M2716); falta confirmar la última página.

**Ya resueltas con lo que tenemos:**
- NIST SP 800-188 (2023): el título exacto es *De-Identifying Government Datasets: Techniques and Governance* (septiembre de 2023); autores Simson Garfinkel, Joseph Near, Aref N. Dajani, Phyllis Singer y Barbara Guttman; DOI 10.6028/NIST.SP.800-188. El título de la bibliografía ya es correcto (en minúscula, como pide APA 7), así que se puede quitar el «[VERIFICAR]». Falta decidir si se cita con el NIST como autor corporativo (como está) o con los cinco autores.

## Si solo puedes descargar unos pocos

Para destrabar lo que propuse, en este orden:

1. **Kamiran y Calders (n.º 12).** Ya hay un módulo construido sobre su fórmula y todavía no se leyó.
2. **Machanavajjhala (n.º 1), Sweeney (n.º 2) y WP216 (n.º 3).** Con estas tres, los verificadores de privacidad nuevos quedan respaldados de primera mano.
3. **Kearns (n.º 6) y Foulds (n.º 7).** Con estas dos se puede hacer el verificador interseccional.
4. **Ley 1581 (n.º 19).** Cierra la norma local.
