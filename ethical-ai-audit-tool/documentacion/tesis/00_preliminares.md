# Implementación de una herramienta de software utilizando Agentic AI para la evaluación ética de datos en proyectos de Inteligencia Artificial

**Ana Carolina Henao Villota**

**Director propuesto:** Jheimer Julián Sepúlveda López

Universidad Nacional de Colombia, sede Manizales
Facultad de Administración · Departamento de Informática y Computación
Programa curricular: Administración de Sistemas Informáticos
Modalidad: Trabajos investigativos, proyecto final (Acuerdo 006 de 2022 del Consejo de Facultad de Administración)

Manizales, 2026

[PENDIENTE: confirmar con el director el grupo de investigación y el texto exacto de la portada que pide la plantilla.]

---

## Resumen

La evaluación ética de los datos de entrenamiento suele hacerse de forma manual y subjetiva, y es difícil de repetir y de escalar. Este trabajo implementa una herramienta de software basada en Agentic AI, un grafo multiagente en LangGraph con tres capas y un orquestador raíz, que evalúa un conjunto de datos tabular antes de entrenar un modelo. Evalúa dos dimensiones del marco de Hoyos (2025), la detección de sesgos y la privacidad, y, como módulos opcionales de alcance limitado, la explicabilidad, la gobernanza, la mitigación y tres módulos más de privacidad. Una primera capa con modelo de lenguaje y recuperación de normas clasifica el uso frente al Reglamento (UE) 2024/1689 y plantea hipótesis de sesgo; verificadores deterministas las contrastan con los datos; y una tercera capa emite un dictamen con tres métricas. La evaluación se hizo contra auditorías publicadas, no contra una auditoría manual. Los verificadores de disparidad reproducen las cifras de COMPAS, Berkeley y cinco conjuntos de Le Quy et al. (43 de 45 criterios, con los fallos reportados sin ajustar umbrales). Una ablación exploratoria de cinco casos muestra que el modelo recupera los seis sesgos documentados frente a uno que recuperan las reglas, sin casos negativos con los que medir falsos positivos. El sistema corre de punta a punta en 22 a 28 segundos. No se evaluó la eficiencia frente a una auditoría manual, el índice de coincidencia es provisional y la mitigación solo propone una reponderación sin medir su efecto en un modelo.

**Palabras clave:** Agentic AI, evaluación ética de datos, sesgos algorítmicos, privacidad de datos, sistemas multiagente, auditoría de IA, Reglamento de IA de la Unión Europea.

## Abstract

The ethical assessment of training data is usually manual, subjective and hard to repeat or scale. This work implements a software tool based on Agentic AI, a multi-agent graph built with LangGraph with three layers and a root orchestrator, that assesses a tabular dataset before a model is trained. It evaluates two dimensions of the framework of Hoyos (2025), bias detection and privacy, and, as optional modules of limited scope, explainability, governance, mitigation and three further privacy modules. A first layer, using a language model and retrieval of norms, classifies the use case under Regulation (EU) 2024/1689 and raises bias hypotheses; deterministic verifiers test them against the data; and a third layer issues a verdict with three metrics. The evaluation was carried out against published audits, not against a manual audit. The disparity verifiers reproduce the figures of COMPAS, Berkeley and five datasets from Le Quy et al. (43 of 45 criteria, with failures reported without adjusting thresholds). An exploratory ablation with five cases shows that the language model recovers all six documented biases, against one recovered by rules alone, with no negative cases to measure false positives. The system runs end to end in 22 to 28 seconds. Efficiency against a manual audit was not evaluated, the audit coincidence index is provisional, and the mitigation module only proposes a reweighing without measuring its effect on a model.

**Keywords:** Agentic AI, ethical data assessment, algorithmic bias, data privacy, multi-agent systems, AI auditing, EU AI Act.

---

## Lista de abreviaturas

| Sigla | Significado |
|---|---|
| ICA | Índice de Coincidencia de Auditoría |
| TCD | Tasa de Cobertura de Dimensiones |
| DIR | *Disparate Impact Ratio*, razón de impacto dispar (razón entre la tasa favorable de un grupo y la del grupo de referencia) |
| SPD | *Statistical Parity Difference*, diferencia de paridad estadística |
| TPR, FPR | Tasas de verdaderos y de falsos positivos |
| XAI | *Explainable AI*, explicabilidad de la IA |
| RAG | *Retrieval-Augmented Generation*, generación aumentada por recuperación |
| LLM | *Large Language Model*, modelo de lenguaje de gran escala |
| SDLC | *Software Development Life Cycle*, ciclo de vida de desarrollo de software |
| EU AI Act | Reglamento (UE) 2024/1689 sobre inteligencia artificial |
| k-anonimato | Propiedad de un conjunto de datos en la que cada registro es indistinguible de al menos k−1 otros respecto de un conjunto de cuasi-identificadores |
| Y, Y\* | Y es la variable que el dataset registra; Y\* es lo que realmente se quiere decidir |

---

## Introducción

Los sistemas de inteligencia artificial aprenden de datos, y buena parte de los riesgos éticos de esos sistemas nace antes del entrenamiento: en lo que los datos registran, en lo que omiten y en cómo lo miden para cada grupo de personas. Cuando un modelo aprende de datos que reflejan desigualdades pasadas, puede reproducirlas sin que ninguna métrica posterior lo advierta, porque esas métricas se calculan contra los mismos datos. Existen marcos que dicen qué debería evaluarse en esos datos, pero ejecutar la evaluación sigue dependiendo de una revisión humana que no escala ni se repite fácilmente.

Este trabajo construye una herramienta de software que ejecuta esa evaluación. Parte de un marco ya existente, el de Hoyos (2025), y no propone uno nuevo. Recibe un conjunto de datos tabular y las declaraciones de la persona que audita (qué se quiere decidir, qué columna lo registra, qué atributo es protegido), y devuelve indicios medidos con los datos, un dictamen, tres métricas y una ficha del conjunto. La herramienta se organiza como un sistema multiagente (Agentic AI): una capa que razona sobre el contexto del problema con apoyo de un modelo de lenguaje y de normas publicadas, una capa de verificadores que miden con los datos, y una capa que consolida el dictamen. Un principio atraviesa todo el diseño: el modelo de lenguaje propone y redacta, y el código calcula y valida; ningún número lo produce el modelo.

El trabajo declara con la misma claridad lo que hace y lo que no hace. Evalúa con validación dos dimensiones del marco de Hoyos, sesgos y privacidad, y ofrece otras seis piezas (explicabilidad, gobernanza, mitigación y tres de privacidad) como módulos opcionales de alcance limitado y sin validación publicada. La comparación con una auditoría manual que prevé la propuesta no se realizó; en su lugar, el sistema se contrastó con auditorías ya publicadas. Cuando un resultado no se puede afirmar, el documento lo dice y explica por qué.

El documento se organiza así. El capítulo 1 presenta el problema, los objetivos, la metodología con lo propuesto y lo realizado en cada fase, las desviaciones respecto de la propuesta y los resultados esperados. El capítulo 2 revisa la literatura que fundamenta cada decisión. El capítulo 3 describe el desarrollo, un objetivo específico por sección (3.1 a 3.4), y la evaluación de la prueba de concepto (3.5). El capítulo 4 recoge las conclusiones y el trabajo futuro. Los anexos remiten a los documentos y al código que permiten reproducir los resultados.
