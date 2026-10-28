
---

# 4. Conclusiones y recomendaciones

## 4.1 Conclusiones

Las conclusiones se formulan por objetivo y solo con lo que la evidencia del capítulo 3 sostiene.

**Objetivo específico 1: arquitectura y ontología.** La arquitectura está definida y construida: tres capas y un orquestador raíz sobre un estado compartido tipado, con 20 roles funcionales, contratos explícitos para los hallazgos y para la primera capa, y vocabularios cerrados. Las cuatro dimensiones del marco de Hoyos (2025) tienen un rol: dos son el núcleo validado (detección de sesgos y privacidad) y seis piezas son módulos opcionales de alcance limitado (explicabilidad, gobernanza, mitigación y tres de privacidad). De los 17 criterios del marco, 4 se evalúan por completo, 10 de forma parcial, 2 quedaron solo diseñados porque necesitan un modelo entrenado y 1 no se cubre. La correspondencia entre los nombres de las dimensiones de la propuesta y los de Hoyos es una interpretación que el director debe confirmar.

**Objetivo específico 2: protocolos y criterios.** El razonamiento de cada agente está documentado, y cada umbral y criterio tiene su fuente y su estado de respaldo registrados. 19 umbrales o criterios del registro son decisión de la autora sin fuente; el análisis de sensibilidad indica que 9 de 11 hallazgos sobre datos reales no cambian de estado al mover el umbral principal entre 0,7 y 0,9. La lógica de decisión del sistema es determinista y trazable; lo que la propuesta llama cadenas de pensamiento se concreta en un resumen del razonamiento del modelo, validado por código, más esa lógica determinista, lo que constituye una desviación respecto de la propuesta que debe acordarse con el director.

**Objetivo específico 3: núcleo de ejecución y orquestación.** El sistema corre de punta a punta, ejecuta en paralelo las comprobaciones, tolera fallos (incluida la caída del modelo de lenguaje, de lo cual informa) y coordina las dimensiones con una regla con fuente, el artículo 10(5) del Reglamento de IA, aplicada por analogía. Hay 733 pruebas automáticas y las corridas completas toman de 22 a 28 segundos en los tres conjuntos conocidos. Los límites son que el flujo es fijo (no hay planificación dinámica en sentido fuerte), que el estado del dictamen no se calcula con los hallazgos de los verificadores sino que se contrasta con ellos, y que hay dos bases de conocimiento en lugar de una.

**Objetivo específico 4: visualización e indicadores.** La interfaz y el informe traducen los hallazgos a un dictamen y a tres métricas, con los límites y la procedencia de cada hallazgo. El ICA es provisional, porque mide la coincidencia entre capas y no el acierto frente a una validación experta; el TCD admite tres lecturas (50 % por dimensiones, 76 % a 82 % por criterios con parciales, 18 % a 24 % solo completos), y la latencia se midió, pero sin una auditoría manual de referencia.

**Sobre el objetivo general.** Se implementó una herramienta de software con Agentic AI que evalúa, antes del entrenamiento, un conjunto de datos en dos dimensiones del marco de Hoyos con validación, y en otras seis piezas con alcance limitado y sin validación publicada. Lo que la evidencia sostiene es lo siguiente. Los verificadores de disparidad reproducen las cifras de COMPAS, Berkeley y cinco conjuntos de Le Quy et al. (43 de 45 criterios, con los fallos reportados sin ajustar umbrales). Con modelo de lenguaje, la primera capa detectó las seis etiquetas de sesgo documentado por auditores publicados, frente a una que detectaron las reglas solas. El sistema dice cuándo no puede evaluar algo y por qué.

**Lo que el trabajo no demuestra.** No demuestra que el sistema sea más eficiente ni mejor que una auditoría manual, porque no se hizo una; no demuestra que el ICA mida acierto; no demuestra que la primera capa no sospeche de más, porque no hay casos negativos publicados con los que medirlo y hay indicios de sobresospecha en un control (repetida en dos corridas); no demuestra que la recuperación de normas mejore la detección (el modelo ya llegaba al techo sin ellas en cinco casos); y no demuestra que la reponderación propuesta mejore la equidad de un modelo.

**Hallazgos del propio proceso de evaluación.** Evaluar el sistema contra datos de varios tipos permitió encontrar fallas que las pruebas unitarias no habían mostrado: una discrepancia entre dos cálculos del k-anonimato, que podía hacer decir «riesgo bajo» a un dictamen mientras un verificador decía «no cumple», y una propuesta de mitigación que no distinguía una brecha explicada por factores legítimos. Ambas se corrigieron y quedaron documentadas. La salida de la primera capa varía entre corridas con las mismas entradas, lo que justifica que la decisión final no dependa del modelo.

**Aporte.** El aporte del trabajo es pasar del «qué» al «cómo»: una infraestructura ejecutable, trazable y honesta sobre sus límites que materializa parte de un marco de evaluación ya existente, y una evaluación que contrasta el sistema con lo que otros auditores publicaron y reporta lo que no pudo medir.

## 4.2 Recomendaciones y trabajo futuro

1. **Obtener controles negativos y ampliar los casos de ablación.** Sin casos donde un auditor afirme que no hay sesgo, no se puede medir la precisión de la primera capa. Conviene construirlos con criterios fijados antes y con un segundo etiquetador (hay una hoja de etiquetado ciego ya preparada).
2. **Obtener un ICA validado por expertos** y una **comparación con una auditoría manual cronometrada**, que son los dos elementos de la propuesta que no se pudieron cumplir.
3. **Ampliar la mitigación** más allá de la reponderación: las familias durante y después del entrenamiento necesitan un modelo entrenado; y medir el efecto de los pesos en la equidad de un modelo, lo cual este trabajo no hizo. Leer el artículo original de Kamiran y Calders (2012) antes de citarlo como respaldo.
4. **Explicabilidad real** con un modelo entrenado (SHAP, LIME) y **verificación de que las políticas declaradas se cumplan**, en lugar de comprobar solo que existan las declaraciones.
5. **Validación publicada de los módulos opcionales**, cuando exista una referencia contra la cual compararlos.
6. **Incorporar normas locales**, en particular la Ley 1581 de 2012 y el Marco Ético para la Inteligencia Artificial en Colombia, además del RGPD (art. 22) y la ISO/IEC 42001, que no están en las bases de conocimiento.
7. **Unificar las dos bases de conocimiento** de la primera capa y reevaluar la ablación con la base única.
8. **Planificación dinámica en el orquestador,** de modo que decida qué agentes correr según el caso, y **que el dictamen consuma los hallazgos** de los verificadores y de los módulos, en lugar de contrastarlos. Incluye emitir un dictamen parcial, marcado como tal, cuando la primera capa no esté disponible.
9. **Datos reales y servicio del modelo.** Revisar las condiciones de uso del servicio gratuito del modelo antes de auditar datos reales, y evaluar un servicio de pago o un modelo local.
10. **Evaluar con usuarios.** Una prueba de usabilidad con personas que administren datos permitiría juzgar si el informe se interpreta como se pretende.
11. **Ampliar la privacidad y los sesgos con fuentes que aún no se leyeron a fondo.** La t-cercanía (Li et al., 2007) y la estimación de la unicidad en la población (Dankar et al., 2012: ningún estimador funciona en todas las condiciones) para la privacidad; la disparidad interseccional (Kearns et al., 2018; Foulds et al., 2018) y el sesgo de representación para los sesgos. Sin sus fuentes leídas no se implementaron.
