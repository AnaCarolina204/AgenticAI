# Resumen para la reunión con el director

**Trabajo de grado:** Implementación de una herramienta de software utilizando Agentic AI para la evaluación ética de datos en proyectos de IA · **Estudiante:** Ana Carolina Henao Villota · **Fecha del estado:** 2026-10-25 (commit `e8f30aa` más los módulos opcionales) · **Entrega de la presentación:** 2026-11-10

## 1. Dónde estamos
**Hecho y con evidencia**

- **Sistema:** tres capas (contexto con RAG y modelo de lenguaje, verificadores deterministas de sesgos y privacidad, dictamen) más un orquestador raíz, sobre un grafo de LangGraph. 547 pruebas automáticas en verde. Corre de punta a punta con Gemini sobre Adult, COMPAS y Berkeley.
- **Validación con auditorías publicadas:** los verificadores reproducen las cifras de COMPAS (ProPublica), Berkeley (Bickel et al.) y cinco conjuntos de Le Quy et al. (2022). Criterios fijados antes de ejecutar; los 2 fallos (Bank Marketing) y los criterios originales fallidos se reportan sin ajustar umbrales.
- **Sensibilidad de umbrales:** con la razón de 0,8 movida entre 0,7 y 0,9, 9 de 11 hallazgos reales no cambian.
- **Diseño y las cuatro dimensiones:** documento de diseño técnico con arquitectura, ontología de comunicación y las cuatro dimensiones de Hoyos. Sesgos y privacidad son el núcleo, validado. Explicabilidad y gobernanza están implementadas como **módulos opcionales de alcance limitado, que se conectan o desconectan** (documentación y trazabilidad del dataset; comprobación de declaraciones; no explican modelos ni verifican cumplimiento) y **sin validación publicada**. Diagramas e informe de evaluación parcial.

**No hecho**

- **Ablación de la Capa 1 con modelo de lenguaje** (solo existe la línea base sin modelo: exhaustividad 0,17 sobre 6 etiquetas, sin negativos).
- **ICA validado por expertos** (el actual es la coincidencia interna entre capas).
- **Comparación con una auditoría manual** y, por tanto, la eficiencia frente a procesos manuales.
- **Mitigación de sesgos**; explicabilidad real con un modelo entrenado (SHAP, LIME) y verificación de que las políticas se cumplan.
- **Escritura de la tesis y la presentación.**

## 2. Decisiones que necesito de usted
| # | Decisión | Mi propuesta | Si no se decide |
|---|---|---|---|
| 1 | **Alcance.** La introducción dice que el sistema analiza «cuatro dimensiones» y los antecedentes que materializa el marco de Hoyos (que las tiene): eso sugiere implementarlas. El objetivo 1, la metodología y el resultado 2 (diseño) las nombran; los objetivos 2 a 4 y el resultado del prototipo no. El TCD se define como una *proporción* de criterios evaluados, lo que admite cobertura parcial | Núcleo validado en dos dimensiones (sesgos, privacidad) y las otras dos como módulos opcionales de alcance limitado, dicho con claridad en la introducción, el título y los objetivos | Puede leerse como incumplimiento de lo que sugiere la introducción |
| 2 | **Definición del TCD.** La propuesta: criterios de Hoyos evaluados sobre el total. El código: dimensiones evaluadas / 4 (50 %). Por criterios (17), con los módulos opcionales: 24 % (solo implementados) a 82 % (con parciales, máximo posible) | Calcularlo por criterios (el orquestador raíz ya lo calcula en cada corrida) y reportar ambas lecturas | Tres cifras distintas para la misma idea |
| 3 | **Mitigación de sesgos** (sin fuentes leídas) | Declararla trabajo futuro | Hay que construirla con fuentes que aún no se han leído |
| 4 | **ICA real** (validación experta) | Que usted u otra persona rotule los 5 casos como segundo etiquetador; si no hay tiempo, declararlo trabajo futuro | El ICA queda como indicador provisional |
| 5 | **Etiquetas de los 5 casos de ablación:** cada `true` cita a un auditor publicado, pero la traducción a encuadre, histórico y selección es mía; no hay negativos publicados | Revisión suya de los 5 casos; reportar solo exhaustividad | La ablación no es independiente |
| 6 | **Autoría de componentes:** `agente_capa1.py`, `evaluador_cuantitativo.py` y `reportero_capa3.py` tienen una autoría distinta de los verificadores | Declarar quién hizo qué en la tesis | Atribución ambigua |
| 7 | **Auditoría manual:** no existe línea base para la latencia ni para comparar hallazgos | Declararlo como límite; o cronometrar una auditoría manual de un dataset | La propuesta pide esta comparación |
| 8 | **Regla del orquestador raíz** (art. 10(5) del Reglamento de IA, aplicada por analogía) | Confirmar que es suficiente como única regla de coordinación | — |
| 9 | **Umbrales sin fuente** (9 son criterio mío) | Mantenerlos como decisiones de diseño con su sensibilidad; opcional: que los declare quien audita | — |

## 3. Plan hasta el 10 de noviembre
| Cuándo | Qué |
|---|---|
| Esta semana | Reunión con usted; ablación con modelo (unas 20 generaciones de Gemini con 2 repeticiones; depende de que el servicio responda) |
| Hasta ≈ 5 nov | Congelar el código; cerrar el informe de evaluación |
| 1 a 9 nov | Escritura de la tesis (unas 30 a 35 horas) |
| 10 nov | Presentación (grabación de respaldo) |

## 4. Dónde ver cada cosa
`documentacion/diseno_tecnico.md` (diseño) · `documentacion/plano_sistema.pdf` (diagramas) · `evaluacion/informe_evaluacion.md` (evaluación) · `evaluacion/validacion_publicada/` (validación y criterios) · `evaluacion/sensibilidad_umbrales/` · `evaluacion/REFERENCIAS.md` (qué fuentes se leyeron y cuánto).
