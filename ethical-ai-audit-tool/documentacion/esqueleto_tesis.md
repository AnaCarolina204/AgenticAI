# Esqueleto de la tesis

**Estructura:** la de la plantilla oficial `PlantillaTrabajosGradoASI_Acuerdo006-2022.docx` (preliminares, 1 Presentación, 2 Revisión de literatura, 3 Desarrollo, 4 Conclusiones y recomendaciones, Bibliografía, Anexos).
**Fecha:** 2026-10-26 · **Entrega:** 2026-11-10 · **Cómo leerlo:** cada sección dice qué va, de dónde sacar el material (ruta del repositorio o nota de Obsidian), qué cifras citar y **qué NO se puede afirmar todavía**.

**Estado de cada sección:** ✅ material listo · 🟡 material parcial o por completar · 🔴 depende de algo que no ha pasado (ablación, decisión del director).

---

## 0. Antes de escribir: tres reglas

1. **Los objetivos se copian literales de la propuesta aprobada** (la plantilla lo exige: «deben ser los mismos»). Las notas de Obsidian los parafrasean; el texto exacto está en `~/Descargas/Formato propuesta de trabajo de grado_Ana Carolina Henao.pdf`.
2. **Todo lo que no se hizo se escribe como límite o trabajo futuro, con su motivo.** El informe de evaluación ya está redactado así (`evaluacion/informe_evaluacion.md`); reutilizar su tono.
3. **Cada afirmación lleva cita o cifra con su origen.** Si no la tiene, no entra (principio del proyecto). La columna «Fuente» de cada tabla abajo dice dónde está.

### Lo que NO se puede escribir (hoy)

| No escribir | Por qué | Escribir en su lugar |
|---|---|---|
| «El agente de contexto acierta / mejora a las reglas» | La ablación válida no existe (el intento del 26-oct es inválido por cuota) | «La línea base sin modelo recupera 1 de 6 sesgos documentados; el aporte del modelo y de las normas queda por medir» (o el resultado real si se ejecuta) |
| «Precisión 1,00» de la línea base | No hay etiquetas negativas: es vacía | Reportar solo exhaustividad (0,17 sobre 6 etiquetas) |
| «El ICA es X %» como acierto | Es la coincidencia interna entre capas, no el acierto frente a expertos | «ICA provisional (100 % en las tres corridas): coincidencia entre capas» |
| «El sistema es más eficiente que una auditoría manual» | No se midió ninguna auditoría manual | «No se evaluó la eficiencia frente a procesos manuales» |
| «Implementa las cuatro dimensiones» sin matiz | Dos son núcleo validado; dos son módulos opcionales de alcance limitado y sin validación publicada | «Dos dimensiones núcleo validadas y dos módulos opcionales que solo comprueban documentación, trazabilidad y declaraciones» |
| «Validado con siete datasets de auditores» | Los 5 de Le Quy son descripciones de los datos, no auditorías de una decisión; solo se valida el cálculo de disparidad | Los tres tipos de evidencia, con su alcance (sección 3.5) |
| «El TCD es 50 %» sin explicar | Con criterios Hoyos da entre 24 % y 82 %; el dictamen cuenta 2 de 4 | Reportar ambas lecturas y cuál adoptó el director |
| «Las normas colombianas se cubren» | La Ley 1581 y el Marco Ético para la IA no están incorporadas | Declararlo como límite |
| «Hay una sola base de conocimiento de N pasajes» | Son dos (844 y 2 225) | La distinción explicada en `informe_evaluacion.md` §5, punto 7 |

---

## Preliminares

| Elemento | Qué poner | Estado |
|---|---|---|
| Portada | Título: *Implementación de una herramienta de software utilizando Agentic AI para la evaluación ética de datos en proyectos de IA* · autora: Ana Carolina Henao Villota · programa: Administración de Sistemas Informáticos · UNAL, Facultad de Administración, Dpto. de Informática y Computación, Manizales · modalidad: Trabajos investigativos – Proyecto Final · director: Jheimer Julián Sepúlveda López | 🟡 confirmar el título del director y si hay **grupo de investigación** que nombrar |
| Dedicatoria, agradecimientos | Opcionales | — |
| Resumen (≤ 250 palabras) + Abstract + palabras clave (3 a 7) | Ver borrador abajo | 🔴 la frase de la ablación depende de su resultado |
| Listas de figuras, tablas, símbolos y abreviaturas | Figuras: `documentacion/diagramas/fig1..fig4*.png`. Abreviaturas: ICA, TCD, DIR, SPD, XAI, RAG, LLM, k-anonimato, EU AI Act | ✅ |
| Introducción | 1 a 2 páginas: problema, enfoque, qué entrega el trabajo, estructura del documento. **No repetir 1.1** | 🟡 |

**Palabras clave sugeridas (3 a 7):** Agentic AI · evaluación ética de datos · sesgos algorítmicos · privacidad de datos · sistemas multiagente · auditoría de IA · EU AI Act.

**Borrador del resumen** (rellenar lo marcado; cuidar que no pase de 250 palabras):

> La evaluación ética de los datos de entrenamiento suele hacerse de forma manual y subjetiva, y es difícil de escalar. Este trabajo implementa una herramienta de software basada en Agentic AI —un grafo multiagente en LangGraph— que, antes de entrenar un modelo, evalúa un dataset en las dimensiones de sesgos y privacidad del marco de Hoyos (2025) y, de forma opcional y de alcance limitado, en documentación y gobernanza. Una primera capa con recuperación de normas y un modelo de lenguaje plantea hipótesis de sesgo a partir del contexto declarado; una segunda capa de verificadores deterministas las contrasta con los datos; un orquestador raíz coordina las dimensiones y una tercera capa emite el dictamen y el informe. Cada umbral lleva registrada su fuente. Los verificadores reproducen las cifras publicadas en 43 de 45 criterios de cinco conjuntos de Le Quy et al. (2022) y en COMPAS (12 de 12) y Berkeley (9 de 10); 9 de 11 hallazgos resisten el movimiento del umbral de la razón de tasas entre 0,7 y 0,9. **[RESULTADO DE LA ABLACIÓN: qué aportan el modelo y las normas, o «no se pudo evaluar»]**. No se comparó con una auditoría manual y el índice de coincidencia es provisional. La herramienta no prueba discriminación: señala indicios que una persona debe investigar.

---

## 1. Presentación del trabajo de grado

### 1.1 Planteamiento del problema o situación abordada — 🟡
- **Qué contar:** riesgos éticos por la calidad e integridad de los datos de entrenamiento; la evaluación ética es manual, subjetiva y no escala; presión normativa (EU AI Act, directrices de la Comisión Europea 2019); el vacío que se aborda (pasar del marco a la ejecución).
- **Material:** `~/Documentos/Obsidian Vault/Tesis/01 Propuesta.md` (resumen del problema), `02 Fundamentación.md`, `Hoyos 2025.md`.
- **Pendiente:** las citas del problema (UNESCO 2021, Raji et al., Comisión Europea 2019) vienen de la propuesta; **verificar que cada una esté en la bibliografía** con datos completos.

### 1.2 Objetivo general — ✅
Copiar literal de la propuesta aprobada.

### 1.3 Objetivos específicos — ✅
Copiar literales los cuatro (arquitectura y ontología; protocolos de razonamiento y criterios; núcleo y orquestación; módulo de visualización). **Después de cada objetivo, en el capítulo 3, se muestra qué se hizo (sección 3.1 a 3.4).**

### 1.4 Metodología — 🟡
Las cinco fases de la propuesta, y **qué se hizo en cada una**. Incluir una subsección **«Desviaciones respecto de la propuesta»**, acordada con el director:

| Propuesta | Lo que se hizo | Motivo |
|---|---|---|
| Cuatro dimensiones (equidad, transparencia, responsabilidad, privacidad) | Dos núcleo validadas (sesgos, privacidad); explicabilidad y gobernanza como módulos opcionales de alcance limitado | Alcance y fuentes: son las dimensiones con métodos computables sobre un dataset |
| Prueba de concepto contra una **auditoría manual de control** | Contra **auditorías ya publicadas** (ProPublica, Bickel et al., Le Quy et al., Fabris et al., Obermeyer et al.) | Respaldo en literatura y no depender del criterio propio; la comparación manual no se hizo |
| ICA como acierto frente a validación experta | ICA provisional (coincidencia entre capas) | No hay evaluadores; hoja de etiquetado ciego preparada |
| Planificación dinámica | Flujo fijo del grafo; solo el orden de las comprobaciones de sesgos depende de la Capa 1 | No construida (límite declarado) |
| Chain-of-Thought | **Revisar con el director cómo se materializa:** el sistema usa el modelo para plantear hipótesis con evidencia textual y citas, y código determinista para medir | Confirmar la redacción |

- **Material:** `documentacion/diseno_tecnico.md` §3 (principios), §12 (decisiones pendientes), §13 (trazabilidad con la propuesta).

---

## 2. Revisión de literatura — 🟡 (la más larga; reservar el tiempo)

Principio: **solo se cita lo que se leyó.** El estado de lectura de cada fuente está en `evaluacion/REFERENCIAS.md`; las notas de Obsidian resumen cada una.

| Subsección | Qué va | Fuentes (estado de lectura) | Notas de Obsidian |
|---|---|---|---|
| 2.1 Sesgos en los datos | Tipos de sesgo (histórico, de selección, de medición/encuadre); definiciones de equidad | Suresh y Guttag (completo); Mehrabi et al. (completo); Lakkaraju et al. 2017; Selbst et al. 2019 (leídos antes) | `Sesgo de encuadre`, `Sesgo de selección`, `Sesgo histórico`, `09 Formalización matemática de los sesgos` |
| 2.2 Casos de referencia | COMPAS (ProPublica; Fabris; Northpointe parcial), Berkeley (Bickel et al.), Obermeyer et al. (2019), Adult, German Credit | Leídos; Obermeyer y Northpointe, parcial | `Caso Adult`, `Informe validación con auditorías publicadas` |
| 2.3 Marcos normativos | EU AI Act (art. 10, Anexo III, considerandos 69 y 70), NIST AI RMF 1.0, IEEE 7000-2021, ISO/IEC TR 24027 | En `datos/normas/` (varios ignorados por licencia) | `EU AI Act`, `NIST AI RMF`, `IEEE 7000`, `ISO 24027` |
| 2.4 El marco de Hoyos (2025) | Las cuatro dimensiones y sus 17 criterios | `datos/normas/` | `Hoyos 2025`; `documentacion/diseno_tecnico.md` §14 (tabla de cobertura) |
| 2.5 Privacidad | k-anonimato, clases de equivalencia, riesgo de reidentificación; **tensión privacidad–equidad** | NIST SP 800-188 (completo); El Emam y Dankar 2008 (completo); Veale y Binns 2017 (**parcial**); art. 10(5) (apartado completo). **Sweeney (2002) sin leer; Andrus et al. sin leer** | `Diseño de la Capa 2`, `Fundamentación de los agentes` |
| 2.6 Métricas y umbrales | Regla de los cuatro quintos (29 CFR 1607.4(D)), Feldman et al., Chouldechova, Kim 2017, ASA (2016) | Todos leídos | `Análisis de sensibilidad de umbrales`, `10 Qué se usa y cómo se mide` |
| 2.7 Documentación de datasets | *Datasheets for Datasets* (Gebru et al.) | Leído en sesiones anteriores | `Datasheets for Datasets` |
| 2.8 Agentic AI y sistemas multiagente | Qué es, por qué un grafo con estado compartido, RAG | **Sapkota et al. (citado en la propuesta) y la literatura de Chain-of-Thought no están leídos en este proyecto.** Documentación de LangGraph | `Arquitectura anterior`, `Agente conversacional` |

**Lecturas pendientes antes de escribir esta parte (si se quieren citar como respaldo):** Sapkota et al. y Chain-of-Thought (2.8); Sweeney 2002 (2.5); Rubin 1976, Heckman, Firth, Krinsky–Robb, Katz, Cohen 1988 (métodos de la Capa 2; si no se leen, **no citarlos como respaldo**: `procedencia.py` ya los marca «sin leer»); arts. 9 a 14 del Reglamento completos; SHAP/LIME (si se menciona XAI real). Si necesitas descargar alguno, avísame.

**Cierre del capítulo:** una tabla *«qué cubre cada fuente y qué hueco deja»* que justifique el diseño (por qué dos dimensiones núcleo, por qué umbrales como convención).

---

## 3. Desarrollo

### 3.1 Arquitectura y ontología de comunicación (Objetivo específico 1) — ✅
- **Qué va:** las tres capas y el orquestador raíz; roles de cada agente; el estado compartido; el contrato de cada capa y la ontología de comunicación; los dos módulos opcionales y cómo se conectan.
- **Material:** `documentacion/diseno_tecnico.md` §2 a §5 y §14.7; **figuras** `documentacion/diagramas/fig1_arquitectura.png`, `fig2_ontologia_matriz.png`, `fig3_contratos.png`, `fig4_cobertura_hoyos.png` (y `plano_sistema.pdf`).
- **Cifras:** 4 criterios de Hoyos implementados, 10 parciales, 2 diseñados, 1 no cubierto (de 17); como máximo 14 de 17 evaluables.
- **Citar la estructura final:** la lógica de cada capa vive en su propio módulo (`herramientas/`, `capa3_dictamen/`, `nucleo/configuracion.py`, `esquemas/`), comprobado con resultados idénticos antes y después de reorganizar.

### 3.2 Protocolos de razonamiento y criterios técnicos (Objetivo específico 2) — ✅ / 🟡
- **Qué va:** cómo razona cada agente y con qué criterio decide: hipótesis con evidencia textual literal y citas validadas (Capa 1); pruebas estadísticas por dimensión; veredictos del consolidador; regla del orquestador raíz (art. 10(5) y Veale–Binns, aplicada por analogía); semántica de SUPPORTED / NOT_SUPPORTED / INCONCLUSIVE.
- **Material:** `diseno_tecnico.md` §6; `backend/nucleo/procedencia.py` (cada umbral con su fuente); `evaluacion/sensibilidad_umbrales/informe.md`.
- **Tabla clave:** procedencia de cada umbral (leída / convención / criterio de la autora / sin leer). **Decir cuántos son criterio propio** (9) y mostrar la sensibilidad.
- 🟡 **Pendiente con el director:** cómo nombrar lo que la propuesta llama «Chain-of-Thought» (ver 1.4).

### 3.3 Núcleo de ejecución y orquestación (Objetivo específico 3) — ✅
- **Qué va:** grafo en LangGraph; ejecución en paralelo; tolerancia a fallos (si Gemini cae, los verificadores corren igual y el sistema lo dice); interruptor de módulos; configuración centralizada; caché opcional de respuestas del modelo; umbral k declarable; las dos bases de conocimiento (844 y 2 225).
- **Material:** `diseno_tecnico.md` §7 y §14.7; `README.md` (módulos opcionales, caché, configuración).
- **Límites a declarar:** planificación dinámica no construida; el dictamen se calcula con el plan de la Capa 1 y el reporte cuantitativo, no con los hallazgos de los verificadores ni de los módulos; Capa 1 y Capa 3 de otra autoría (**declarar quién hizo qué**).

### 3.4 Visualización, reportes e indicadores (Objetivo específico 4) — ✅ / 🔴
- **Qué va:** la interfaz (FastAPI + React), el informe por secciones, el datasheet descargable, las preguntas frecuentes de respuesta fija, el panel de módulos; **las tres métricas** y su lectura honesta.
- **Material:** `diseno_tecnico.md` §8 y §9; capturas de la interfaz (**hacerlas** con un caso completo; no hay aún capturas guardadas).
- **Cifras:** corridas del 25-oct: ICA 100 % (provisional), TCD 50 %, latencia 33,8 s (Adult), 53,0 s (Berkeley) y 90,4 s (COMPAS), dominadas por Gemini.
- 🔴 **Decisión del director:** definición del TCD (por dimensiones = 50 %, por criterios = 24 % a 82 %).

### 3.5 Prueba de concepto y evaluación (resultado esperado 4) — 🟡 / 🔴
Copiar la estructura de `evaluacion/informe_evaluacion.md` (ya está escrito con el tono correcto):

| Sub | Contenido | Cifra o resultado | Estado |
|---|---|---|---|
| 3.5.1 | Qué se compara con qué (auditorías publicadas en lugar de manual) y reglas seguidas (criterios antes de ejecutar; enmiendas fechadas) | — | ✅ |
| 3.5.2 | Pruebas automáticas | 576 pruebas herméticas en verde | ✅ |
| 3.5.3 | Validación con auditorías publicadas | COMPAS 12/12 (archivo completo); Berkeley 9/10; Le Quy: Dutch 8/8, Credit Card 11/11, Communities 10/10, Ricci 6/6 (no ciego), Bank 6/8; **43 de 45** en Le Quy; fallos de Bank Marketing con su explicación | ✅ |
| 3.5.4 | Corridas completas con Gemini | Tres casos sin errores; la Capa 1 no es determinista (Berkeley cambió de sospechas entre dos corridas) | ✅ (anteriores a los módulos opcionales) |
| 3.5.5 | Sensibilidad de umbrales | 9 de 11 hallazgos robustos con la razón entre 0,7 y 0,9 | ✅ |
| 3.5.6 | **Ablación de la Capa 1** (reglas / LLM sin normas / LLM con normas) | Hoy solo la línea base: exhaustividad 0,17 sobre 6 etiquetas, sin negativos | 🔴 depende de la cuota de Gemini |
| 3.5.7 | Acuerdo entre etiquetadores | Hoja ciega lista; sin resultados | 🔴 depende de una segunda persona |
| 3.5.8 | ICA, TCD y latencia (ver 3.4) | — | 🔴 |
| 3.5.9 | **Qué demuestra y qué no** | Texto de `informe_evaluacion.md` §4 | ✅ |
| 3.5.10 | Amenazas a la validez | `informe_evaluacion.md` §5 (declaraciones escritas por la autora, etiquetas sin revisión externa, no hay negativos publicados, dependencia de Gemini, umbrales por convención) | ✅ |

**Si la ablación no se ejecuta a tiempo:** 3.5.6 se escribe con la línea base y la nota «el intento con modelo fue inválido por cuota (7 de 10 y 6 de 10 ejecuciones fallaron)», y pasa a trabajo futuro. **No** usar las cifras de `evaluacion/resultados/20261026-101852/`.

---

## 4. Conclusiones y recomendaciones

### 4.1 Conclusiones — 🔴 (se cierran con el resultado de la ablación y las decisiones del director)
Una por objetivo, **solo con lo que la evidencia sostiene**:
- **Obj. 1:** la arquitectura está definida y construida; qué se probó.
- **Obj. 2:** los criterios y umbrales tienen fuente registrada; cuántos son convención y su sensibilidad.
- **Obj. 3:** el sistema corre de punta a punta, tolera fallos y coordina dimensiones; con las limitaciones de 3.3.
- **Obj. 4:** el informe y las tres métricas existen; el ICA es provisional.
- **Sobre el objetivo general:** se implementó una herramienta que evalúa dos dimensiones con validación y dos con alcance limitado; **no** se demostró superioridad frente a una auditoría manual.

### 4.2 Recomendaciones y trabajo futuro — ✅ (la lista ya está hecha)
1. Mitigación de sesgos más allá de la reponderación (módulo opcional que solo propone pesos; faltan las familias durante y después del entrenamiento, que necesitan un modelo, y leer el artículo original de Kamiran y Calders).
2. Explicabilidad real con un modelo entrenado (SHAP, LIME) y verificación de que las políticas se cumplan.
3. Validación publicada de los módulos opcionales.
4. ICA validado por expertos y segundo etiquetador (`utilidades/etiquetado_ciego.py`).
5. Comparación con una auditoría manual cronometrada.
6. Incorporar las normas colombianas (Ley 1581 de 2012, Marco Ético para la IA en Colombia), GDPR art. 22, ISO/IEC 42001.
7. Unificar las dos bases de conocimiento.
8. Planificación dinámica en el orquestador; que el dictamen consuma los hallazgos de los verificadores y módulos.
9. Revisar el uso del nivel gratuito de Gemini con datos reales (el contenido puede usarse para mejorar productos de Google): pasar a un servicio de pago o a un modelo local.

---

## Bibliografía
- **Estilo:** la plantilla admite varios (APA, IEEE, Vancouver…): **preguntar al director cuál**. APA suele ser el predeterminado.
- **Lista de partida:** `evaluacion/REFERENCIAS.md` (con su estado de lectura) y las notas de Obsidian `Fuentes leídas y qué respaldan`.
- **Regla:** solo entran las fuentes que se citan en el texto, y las «sin leer» no se usan como respaldo.

## Anexos (propuestos)
| Anexo | Contenido | Archivo |
|---|---|---|
| A | Documento de diseño técnico | `documentacion/diseno_tecnico.md` |
| B | Informe de evaluación completo | `evaluacion/informe_evaluacion.md` |
| C | Criterios de la validación y enmiendas | `evaluacion/validacion_publicada/criterios.md` |
| D | Plan y resultados del análisis de sensibilidad | `evaluacion/sensibilidad_umbrales/` |
| E | Casos de evaluación y hoja de etiquetado ciego | `evaluacion/casos/`, `evaluacion/etiquetado/` |
| F | Tabla de procedencia de cada umbral | `backend/nucleo/procedencia.py` |
| G | Cómo reproducir | `informe_evaluacion.md` §7 y `README.md` |

---

## Decisiones del director que cambian lo que se escribe

| # | Decisión | Capítulo que afecta |
|---|---|---|
| 1 | Alcance: 2 dimensiones núcleo + 2 módulos opcionales | Resumen, 1.4, 3.1, 4.1 |
| 2 | Definición del TCD | 3.4, 3.5.8, 4.1 |
| 3 | Mitigación: conservar, ampliar o eliminar el módulo limitado de reponderación | 3.1, 4.2 |
| 4 | Quién revisa las etiquetas y hace de segundo etiquetador | 3.5.7 |
| 5 | Autoría de los componentes (`agente_capa1.py`, `evaluador_cuantitativo.py`, `reportero_capa3.py`) | 3.3 |
| 6 | Comparación con auditoría manual: ¿se hace o se declara límite? | 1.4, 3.5, 4.2 |
| 7 | Estilo de citación y grupo de investigación | Portada, Bibliografía |
| 8 | Cómo nombrar lo que la propuesta llama Chain-of-Thought | 1.4, 3.2 |

---

## Plan de escritura (≈ 31 horas)

| Parte | Horas | Cuándo (sugerido) |
|---|---|---|
| Presentación (cap. 1) y portada | 3 | 27–28 oct |
| Revisión de literatura (cap. 2), incluidas lecturas pendientes | 8 | 27 oct – 1 nov |
| Desarrollo 3.1 a 3.4 | 7 | 29 oct – 3 nov |
| Evaluación 3.5 | 4 | 1–5 nov (la ablación, cuando haya cuota) |
| **Congelar el código** | — | ≈ 5 nov |
| Conclusiones y recomendaciones | 3 | 6–7 nov |
| Resumen, abstract, introducción, bibliografía, anexos | 3 | 7–8 nov |
| Formato según la plantilla y revisión final | 3 | 8–9 nov |
| Presentación (grabación de respaldo incluida) | — | 9–10 nov |

**Riesgos de calendario:** la ablación (cuota de Gemini), la respuesta del director a las decisiones, y la lectura de fuentes pendientes. Si falla alguna, el capítulo afectado se escribe con el límite declarado en lugar de esperar.
