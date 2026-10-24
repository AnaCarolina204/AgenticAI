# Consulta para revisión crítica: sustituir palabras clave por un cuestionario estandarizado

Eres un revisor externo. No conoces el proyecto. Se pide una crítica rigurosa: señala errores conceptuales, riesgos de validez y alternativas mejores. **No halagues. Si no estás seguro de algo o no puedes verificar una referencia, dilo; no inventes citas.**

## 1. El proyecto
Trabajo de grado de Administración de Sistemas Informáticos: sistema multiagente que audita éticamente un dataset **antes** de entrenar un modelo. Se especializa en la dimensión «detección y mitigación de sesgos» (marco de Hoyos, 2025, revisión de literatura) y en privacidad.

- **Capa 1 (agente de contexto):** no mira las filas. Lee lo que una persona **declara** (para qué se usará el modelo, qué se quiere decidir Y\*, qué columna lo registra Y, qué representa Y y cómo se generó) y formula **hipótesis** de tres sesgos decidibles solo con esa declaración:
  - **Encuadre:** Y no mide Y\* (sustituto).
  - **Histórico:** Y refleja decisiones o desigualdades pasadas.
  - **Selección:** Y solo existe para quien superó un filtro previo.
- **Capa 2:** verifica esas hipótesis con los datos, con estadística determinista (razón de tasas entre grupos, disparidad condicionada, patrón de valores faltantes). Sin LLM.

## 2. El problema que quiero resolver
Hoy la Capa 1 decide con (a) una **lista de palabras clave** que escribí yo, sin fuente, aplicada con búsqueda de texto sobre la declaración, y (b) un LLM con recuperación de normas y exigencia de evidencia literal. Los resultados que ya vi:
- Falso negativo: «umbral de ingreso usado como sustituto de mérito» no estaba en ninguna lista.
- Sensibilidad a la redacción: «aprobación» activa la regla y «aceptación» no.
- Las palabras las elegí yo: un jurado diría que es un criterio propio y sin fundamento.

## 3. Propuesta que quiero que critiques
Sustituir el texto libre por un **cuestionario estandarizado**: *Datasheets for Datasets* (Gebru et al., arXiv:1803.09010v8). Las respuestas serían campos cerrados y una **regla determinista** las traduciría a hipótesis, cada regla citando la pregunta y la definición del sesgo. El LLM solo interpretaría respuestas ambiguas en texto libre y explicaría. Las palabras clave quedarían como línea base de un estudio de ablación, no como parte del producto.

Mapa tentativo (mío, sin validar):

| Pregunta del datasheet (sección) | Hipótesis |
|---|---|
| ¿El dato asociado a cada instancia fue observable, reportado por sujetos o **inferido/derivado** de otros? (Collection) | Encuadre |
| ¿Hay una etiqueta o variable objetivo y qué es? (Composition) | Encuadre (contexto) |
| ¿El dataset contiene **todas** las instancias o es una **muestra**? ¿Qué estrategia de muestreo? ¿Es representativo? (Composition / Collection) | Selección |
| ¿Se **eliminaron instancias** o se trataron faltantes? (Preprocessing) | Selección |
| ¿Falta información en instancias individuales? (Composition) | Selección |
| ¿Algo en la composición o recolección puede llevar a **trato injusto** de grupos? (Uses) | Histórico |
| ¿Quién participó en la recolección y en qué periodo? (Collection) | Histórico |

El artículo advierte que **crear** un datasheet no debe automatizarse; mi uso **consume** uno ya escrito.

## 4. Preguntas concretas
1. **Validez del mapa.** ¿Qué preguntas del datasheet discriminan realmente cada tipo de sesgo? ¿Cuáles de mi tabla no sirven o confunden encuadre con histórico? ¿Falta alguna?
2. **Alternativas.** ¿Hay cuestionarios, marcos o estándares más adecuados para derivar hipótesis de sesgo a partir de la documentación (p. ej. *Data Statements*, *Dataset Nutrition Label*, *Model Cards*, ISO/IEC 5259, marcos del NIST)? Cita **solo lo que puedas verificar**, indica qué no puedes verificar.
3. **Reglas vs. juicio del LLM.** ¿Es más defendible una regla determinista sobre respuestas cerradas que un juicio semántico con evidencia? ¿Qué se pierde (cobertura, matices) y qué se gana (reproducibilidad, trazabilidad)?
4. **Circularidad.** Si uso datasheets publicados como entrada **y** como fuente de la etiqueta esperada, ¿se contaminan? ¿Cómo diseñar la evaluación para que no lo hagan (F1 por tipo de sesgo, kappa entre etiquetadores, casos independientes)?
5. **Garbage in.** Todo depende de lo que la persona responda. ¿Cómo formular la afirmación de la tesis para que sea honesta («formula hipótesis a partir de documentación declarada», no «detecta sesgos»)? ¿Qué limitaciones hay que declarar?
6. **Granularidad.** ¿Son tres tipos de sesgo (encuadre, histórico, selección) una partición razonable de lo que se puede sospechar sin ver filas? ¿Se solapan de forma que impida etiquetar?
7. **Riesgos no mencionados** que debilitarían esta decisión ante un jurado.

## 5. Formato de respuesta pedido
Responde numerado, 1 a 7, con: tu veredicto en una línea, la razón y, si aplica, la referencia verificable o la advertencia de que no puedes verificarla.
