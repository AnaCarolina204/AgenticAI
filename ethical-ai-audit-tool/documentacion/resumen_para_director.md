# Resumen para la reunión con el director

**Trabajo de grado:** Implementación de una herramienta de software utilizando Agentic AI para la evaluación ética de datos en proyectos de IA · **Estudiante:** Ana Carolina Henao Villota · **Fecha del estado:** 2026-10-26 · **Entrega de la presentación:** 2026-11-10

## 1. Dónde estamos
**Hecho y con evidencia**

- **Sistema:** tres capas (contexto con RAG y modelo de lenguaje, verificadores deterministas de sesgos y privacidad, dictamen) más un orquestador raíz, sobre un grafo de LangGraph. 630 pruebas automáticas en verde. Corre de punta a punta con Gemini sobre Adult, COMPAS y Berkeley.
- **Validación con auditorías publicadas:** los verificadores reproducen las cifras de COMPAS (ProPublica), Berkeley (Bickel et al.) y cinco conjuntos de Le Quy et al. (2022). Criterios fijados antes de ejecutar; los 2 fallos (Bank Marketing) y los criterios originales fallidos se reportan sin ajustar umbrales.
- **Estructura completa:** ya no queda ningún archivo que exista solo como nombre. La lógica de la Capa 3, el cálculo estadístico de sesgos y privacidad, la configuración y el vocabulario de declaraciones viven en su propio módulo. Se comprobó que **no cambió ningún resultado**: la salida completa de todos los verificadores sobre COMPAS, Berkeley, Adult y un conjunto sintético es idéntica byte a byte antes y después, y el dictamen es idéntico en 5 variantes. Esto toca componentes de otra autoría (ver decisión 6).
- **Utilidades para la evaluación:** umbral de k-anonimato que puede declarar quien audita (lo fija el custodio de los datos, NIST SP 800-188); caché opcional de las respuestas del modelo (para repetir la ablación sin gastar cuota); preguntas frecuentes con respuestas fijas en la interfaz; hoja de **etiquetado ciego** para una segunda persona, con cálculo del acuerdo (decisión 4); cronómetro por nodo; plan previo de la auditoría (qué se puede evaluar con lo declarado); informe completo exportable en Markdown; y el dictamen ahora **contrasta su estado con los hallazgos de los verificadores** y muestra la segunda lectura del TCD por criterios (decisión 2). Ninguno cambia lo que calculan los verificadores.
- **Sensibilidad de umbrales:** con la razón de 0,8 movida entre 0,7 y 0,9, 9 de 11 hallazgos reales no cambian.
- **Diseño y las cuatro dimensiones:** documento de diseño técnico con arquitectura, ontología de comunicación y las cuatro dimensiones de Hoyos. Sesgos y privacidad son el núcleo, validado. Explicabilidad y gobernanza están implementadas como **módulos opcionales de alcance limitado, que se conectan o desconectan** (documentación y trazabilidad del dataset; comprobación de declaraciones; y, si hay una brecha, una propuesta de reponderación de registros; no explican modelos, no verifican cumplimiento y la propuesta no se aplica ni se mide en un modelo) y **sin validación publicada**. Diagramas e informe de evaluación parcial.

**No hecho**

- **Ablación de la Capa 1 (hecha el 26-oct, válida, exploratoria):** con modelo el sistema recupera los 6 sesgos documentados frente a 1 de las reglas (exhaustividad 1,00 frente a 0,17). No hay negativos, así que la precisión no se reporta. La recuperación de normas no mejora la exhaustividad (techo en 1,00); aporta citas (2,3 por respuesta) y duplica la latencia. Los intentos anteriores fueron inválidos por cuota y no se usan.
- **ICA validado por expertos** (el actual es la coincidencia interna entre capas).
- **Comparación con una auditoría manual** y, por tanto, la eficiencia frente a procesos manuales.
- **Mitigación más allá de proponer pesos** (las familias que necesitan un modelo); explicabilidad real con un modelo entrenado (SHAP, LIME) y verificación de que las políticas se cumplan.
- **Escritura de la tesis y la presentación.**

## 2. Decisiones que necesito de usted
| # | Decisión | Mi propuesta | Si no se decide |
|---|---|---|---|
| 1 | **Alcance.** La introducción dice que el sistema analiza «cuatro dimensiones» y los antecedentes que materializa el marco de Hoyos (que las tiene): eso sugiere implementarlas. El objetivo 1, la metodología y el resultado 2 (diseño) las nombran; los objetivos 2 a 4 y el resultado del prototipo no. El TCD se define como una *proporción* de criterios evaluados, lo que admite cobertura parcial | Núcleo validado en dos dimensiones (sesgos, privacidad) y las otras dos como módulos opcionales de alcance limitado, dicho con claridad en la introducción, el título y los objetivos | Puede leerse como incumplimiento de lo que sugiere la introducción |
| 2 | **Definición del TCD.** La propuesta: criterios de Hoyos evaluados sobre el total. El código: dimensiones evaluadas / 4 (50 %). Por criterios (17), con los módulos opcionales: 24 % (solo implementados) a 82 % (con parciales, máximo posible) | Calcularlo por criterios (el orquestador raíz ya lo calcula en cada corrida) y reportar ambas lecturas | Tres cifras distintas para la misma idea |
| 3 | **Mitigación de sesgos.** La dimensión de Hoyos incluye la mitigación. Hay un módulo opcional de alcance limitado: si hay brecha, propone **reponderar los registros** por grupo y resultado (Bellamy et al., 2018; Hoyos, 2025), sin cambiar los datos ni medir el efecto en un modelo. El artículo original (Kamiran y Calders, 2012) no se leyó | Conservarlo como módulo limitado, o eliminarlo (se desconecta o se borra un solo módulo); las otras familias de mitigación (durante y después del entrenamiento) necesitan un modelo: trabajo futuro | Puede leerse que la dimensión «detección y mitigación» solo detecta |
| 4 | **ICA real** (validación experta) | Que usted u otra persona rotule los 5 casos como segundo etiquetador (hoja ciega y cálculo del acuerdo ya preparados: `utilidades/etiquetado_ciego.py`); si no hay tiempo, declararlo trabajo futuro. Aclaración: el acuerdo entre dos personas es el techo del sistema, no el ICA de la propuesta | El ICA queda como indicador provisional |
| 5 | **Etiquetas de los 5 casos de ablación:** cada `true` cita a un auditor publicado, pero la traducción a encuadre, histórico y selección es mía; no hay negativos publicados | Revisión suya de los 5 casos; reportar solo exhaustividad | La ablación no es independiente |
| 6 | **Autoría de componentes:** `agente_capa1.py`, `evaluador_cuantitativo.py` y `reportero_capa3.py` tienen una autoría distinta de los verificadores | Declarar quién hizo qué en la tesis | Atribución ambigua |
| 7 | **Auditoría manual:** no existe línea base para la latencia ni para comparar hallazgos | Declararlo como límite; o cronometrar una auditoría manual de un dataset | La propuesta pide esta comparación |
| 8 | **Regla del orquestador raíz** (art. 10(5) del Reglamento de IA, aplicada por analogía) | Confirmar que es suficiente como única regla de coordinación | — |
| 9 | **Umbrales sin fuente** (9 son criterio mío) | Mantenerlos como decisiones de diseño con su sensibilidad; ya puede declararse el k de privacidad; la razón de 0,8 sigue fija | — |

## 3. Plan hasta el 10 de noviembre
| Cuándo | Qué |
|---|---|
| Esta semana | Reunión con usted (la ablación ya está hecha) |
| Hasta ≈ 5 nov | Congelar el código; cerrar el informe de evaluación |
| 1 a 9 nov | Escritura de la tesis (unas 30 a 35 horas) |
| 10 nov | Presentación (grabación de respaldo) |

## 4. Dónde ver cada cosa
`documentacion/diseno_tecnico.md` (diseño) · `documentacion/plano_sistema.pdf` (diagramas) · `evaluacion/informe_evaluacion.md` (evaluación) · `evaluacion/validacion_publicada/` (validación y criterios) · `evaluacion/sensibilidad_umbrales/` · `evaluacion/REFERENCIAS.md` (qué fuentes se leyeron y cuánto).
