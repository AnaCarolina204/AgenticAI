
---

# 1. Presentación del trabajo de grado

## 1.1 Planteamiento del problema o situación abordada

Los sistemas de inteligencia artificial aprenden de datos, y los riesgos éticos de esos sistemas nacen con frecuencia en los datos de entrenamiento: su calidad, su integridad y lo que registran sobre el mundo. Como señala la UNESCO (2021), los sesgos inherentes a los conjuntos de datos pueden causar discriminaciones estructurales. [VERIFICAR: la propuesta apoya este punto en UNESCO (2021); confirmar la cita completa y el pasaje.] Cuando los datos reflejan desigualdades pasadas o miden de forma distinta a distintos grupos, el modelo puede reproducirlas sin que ninguna métrica posterior lo advierta, porque esas métricas se calculan contra los mismos datos (Suresh y Guttag, 2021).

La evaluación ética de los datos se ha hecho, en buena medida, de forma manual, subjetiva y difícil de repetir o escalar. [VERIFICAR: la propuesta apoya esta afirmación en Raji et al. (2020) sobre auditoría algorítmica interna; confirmar que el DOI y la afirmación coinciden.] A la vez, el marco normativo europeo exige tratar este problema desde el entrenamiento: el Reglamento (UE) 2024/1689 pide, para los sistemas de alto riesgo, examinar los datos en busca de posibles sesgos y adoptar medidas adecuadas para detectarlos, prevenirlos y mitigarlos (art. 10, apartado 2, letras f y g).

Existen marcos que dicen **qué** debe evaluarse (NIST, 2023; IEEE, 2021; Hoyos, 2025), pero ejecutar esa evaluación sigue dependiendo de una revisión humana que no escala. Este trabajo aborda esa brecha: construye una herramienta que **ejecuta**, sobre un conjunto de datos concreto y antes de entrenar un modelo, la evaluación que un marco ya existente describe, y que dice con claridad qué pudo y qué no pudo evaluar. No propone un marco ético nuevo.

La pregunta que orienta el trabajo es si una arquitectura multiagente (Agentic AI), con una capa que razona sobre el contexto del problema, verificadores que miden con los datos y una capa que consolida el dictamen, puede dar una evaluación ética de datos **trazable**: en la que cada conclusión indique su fuente, sus límites y qué decisión corresponde a una persona.

## 1.2 Objetivo general

Implementación de una herramienta de software utilizando Agentic AI para la evaluación ética de datos en proyectos de Inteligencia Artificial.

## 1.3 Objetivos específicos

1. Definir la arquitectura del sistema basado en un modelo de Agentic AI, estableciendo los roles funcionales del sistema y la ontología de comunicación interna, fundamentado en las dimensiones éticas de equidad, transparencia, responsabilidad y privacidad.
2. Diseñar los protocolos de razonamiento y planificación de agentes, estableciendo los criterios técnicos de evaluación que permitan al sistema identificar de forma autónoma riesgos éticos dentro de los conjuntos de datos.
3. Desarrollar el núcleo de ejecución autónoma y la lógica de orquestación central, permitiendo que el software ejecute procesos coordinados de auditoría y validación según los patrones identificados en los datos.
4. Implementar un módulo de visualización de reportes que traduzca el razonamiento técnico de los agentes en indicadores de cumplimiento ético, facilitando la interpretación de resultados para la toma de decisiones en la gobernanza de datos.

(Los objetivos se transcriben literalmente de la propuesta aprobada. En el capítulo 3 cada uno tiene su sección: 3.1 a 3.4.)

## 1.4 Metodología

El trabajo se desarrolló bajo un enfoque de investigación aplicada, con una metodología de ingeniería de software orientada a sistemas inteligentes, en las cinco fases de la propuesta.

**Fase 1: arquitectura y ontología de comunicación.** Se definieron tres capas y un orquestador raíz sobre un grafo de estado compartido, los roles de cada agente y los contratos de comunicación entre ellos (sección 3.1).

**Fase 2: protocolos de razonamiento y criterios.** Se fijó, para cada agente, cómo decide y con qué criterio. Cada umbral y cada criterio lleva registrada su fuente y su grado de respaldo (fuente leída, convención, criterio de la autora o fuente sin leer) (sección 3.2).

**Fase 3: desarrollo técnico e integración.** Implementación en Python con LangGraph para el grafo, un modelo de lenguaje con recuperación de normas (RAG) en la primera capa y código determinista para todo cálculo, bajo control de versiones con git (sección 3.3).

**Fase 4: visualización y reportes.** Una interfaz web y un informe que presentan el dictamen y las métricas ICA, TCD y latencia, junto con los límites de cada hallazgo (sección 3.4).

**Fase 5: prueba de concepto.** La propuesta prevé comparar el sistema con una auditoría manual de control. **No se hizo una auditoría manual propia.** Como estándar de comparación se usaron auditorías ya publicadas (ProPublica, Bickel et al., Le Quy et al., Fabris et al., Obermeyer et al.), por dos razones: están fundamentadas en la literatura y no dependen del criterio de la autora. Por eso lo que se evaluó es si el sistema **reproduce lo que esos auditores publicaron**, no si encuentra riesgos que ellos no vieron. Los criterios de aceptación se escribieron antes de ejecutar; los que fallaron se reportaron sin ajustar umbrales, con enmiendas fechadas que dejan visibles los criterios originales (sección 3.5).

**Reglas de trabajo.** Tres reglas guiaron las decisiones y explican varias de las desviaciones de abajo: (1) todo umbral, criterio o etiqueta se respalda en literatura, normas o auditorías publicadas, y lo que no tiene respaldo se rotula como criterio de la autora; (2) el modelo de lenguaje propone y redacta, y el código calcula y valida; (3) una conclusión de «no se pudo evaluar» es una respuesta válida y nunca se rellena.

### Desviaciones respecto de la propuesta

1. **Alcance de las dimensiones.** La propuesta enuncia cuatro dimensiones (equidad, transparencia, responsabilidad y privacidad). Se implementaron con validación dos, que corresponden a la detección de sesgos y a la privacidad en el marco de Hoyos (2025); las otras dos (explicabilidad y gobernanza) existen como módulos opcionales de alcance limitado, sin validación publicada, y se agregaron módulos opcionales de mitigación y de privacidad (sensibilidad a los cuasi-identificadores, diversidad-l y simulación de anonimización). La correspondencia entre los nombres de la propuesta y los de Hoyos (2025) es una interpretación de la autora (sección 3.1). [PENDIENTE: acuerdo del director sobre este alcance y sobre cómo se refleja en el título y los objetivos.]
2. **Comparación con una auditoría manual.** No se hizo; se sustituyó por la comparación con auditorías publicadas. Por tanto, no se evaluó la eficiencia frente a procesos manuales.
3. **Índice de Coincidencia de Auditoría (ICA).** La propuesta lo define frente a una validación experta. Esa validación no existe; el ICA que calcula el sistema es la coincidencia entre lo que la primera capa previó y lo que la segunda reprobó, y se rotula como provisional.
4. **Tasa de Cobertura de Dimensiones (TCD).** La propuesta la define como la proporción de criterios del marco de Hoyos evaluados sobre el total de la taxonomía. El dictamen la calcula por dimensiones (dos de cuatro, 50 %) y ofrece como segunda lectura la proporción por criterios (de 17 criterios). [PENDIENTE: el director elige cuál adoptar.]
5. **Planificación dinámica y cadenas de pensamiento.** La propuesta habla de planificación dinámica y de definir cadenas de pensamiento (Chain-of-Thought). El flujo del grafo es fijo; un plan previo anticipa qué se podrá evaluar con lo declarado, pero no decide qué agentes corren. El modelo produce un resumen de su razonamiento, y la lógica de decisión que sigue el sistema es determinista y está documentada (sección 3.2). [PENDIENTE: acordar con el director cómo se nombra lo que la propuesta llama Chain-of-Thought.]
6. **Mitigación de riesgos.** La propuesta menciona la mitigación de riesgos técnicos y legales. Se implementó solo una propuesta de reponderación de registros, que no se aplica ni se mide en un modelo.
7. **Fuentes de la propuesta que no se pudieron usar tal como están citadas.** Varias referencias de la propuesta no coinciden con las fuentes reales (sección «Bibliografía»); se corrigieron o se retiraron.
