# Reporte de decisiones de la Capa 1 (agente de contexto) — para revisión crítica

## 0. Cómo usar este documento
Eres un revisor externo. No conoces el proyecto. Este reporte resume el estado, las decisiones tomadas y sus
motivos, los hallazgos empíricos y las limitaciones. Al final hay preguntas concretas (sección 7). Se pide una
crítica rigurosa: señala errores conceptuales, riesgos de validez y alternativas mejores. No halagues.

## 1. El proyecto
Tesis sobre un sistema multi-agente (LangGraph) de auditoría ética de datos para IA. Hoy existe **una sola capa**:
el **agente de contexto**, que se ejecuta *antes* de analizar los datos. Las capas siguientes (que verificarán con
los datos lo que esta capa sospecha) aún no existen.

## 2. Qué hace la Capa 1
**Entrada (declarada por una persona, no inferida):** dominio de uso, Y\* (lo que realmente se quiere decidir), la
columna Y (lo que está registrado), qué representa Y, y opcionalmente atributo protegido, proxies y
cuasi-identificadores. El agente solo lee la cabecera del CSV para validar que las columnas existan; **no analiza
los valores**.

**Proceso:**
1. *Alcance:* el uso debe caer en una de las 13 áreas de alto riesgo del Anexo III del Reglamento UE 2024/1689
   (mapeadas a mano al apartado exacto). Si no, o si el texto es ambiguo, emite una ficha neutra `OUT_OF_SCOPE`
   (sin riesgo, sin juicio, sin llamar al LLM) que escala a revisión humana.
2. *Reglas deterministas:* piso normativo con cita del texto del Anexo III y antipatrones Y\* vs Y por vocabulario
   (8 casos escritos por el constructor, en 6 dominios).
3. *LLM (Gemini) con RAG:* recibe pasajes recuperados (ChromaDB + embeddings de Gemini, respaldo TF-IDF) de
   Reglamento UE, NIST AI RMF 1.0, IEEE 7000-2021, ISO/IEC TR 24027 (solo vista previa) y el trabajo de grado de
   Hoyos (2025, documento académico, no norma). **Debe citar** los pasajes; una respuesta sin citas válidas se
   descarta y se conserva el resultado de las reglas. El LLM puede subir la categoría de riesgo pero no bajarla, ni
   quitar un antipatrón detectado por las reglas.
4. *Declaración de cobertura* (`coverage_audit`): normas disponibles, consultadas, ausentes, y limitaciones.

**Salida (ficha de contexto, no veredicto):** `framing_bias_suspected` (sospecha, no detección),
`normative_risk_category` (categoría del *tipo de uso*, no del dataset), `affected_dimensions`,
`instructions_for_data_profiler` (qué comprobar en los datos), `decision_trace` (qué decidió cada componente),
`grounding` (citas) y un texto en palabras simples generado de forma determinista.

## 3. Decisiones tomadas y su motivo
1. **La capa 1 comprende el contexto y plantea hipótesis; no emite veredictos.** Se renombraron los campos
   (`detected`→`suspected`; `risk_level`→`normative_risk_category`). *Admisión de límite:* la estructura sigue
   siendo un booleano más una categoría; se propuso una ficha en secciones (uso, naturaleza de Y, marco normativo,
   lista de hipótesis con evidencia y cómo verificarlas, preguntas abiertas), pendiente de decidir.
2. **Cobertura = las áreas del Anexo III, no una clasificación por similitud.** Se probó clasificar por similitud
   léxica con umbral sobre 12 ejemplos: *no separó bien* (casos legítimos puntuaron menos que casos sin relación:
   admisión 0,146 vs. recomendador 0,195; crédito cayó en el apartado equivocado). Se descartó.
3. **Dimensiones éticas:** se adoptan las de Hoyos (2025) y el proyecto se **especializa en dos de cuatro**:
   «Detección y mitigación de sesgos» y «Privacidad diferencial y anonimización». Las otras dos (explicabilidad,
   gobernanza y gestión de riesgos) se declaran *no cubiertas*. Vocabulario cerrado (validado por tipo). Se
   **rechazó** una propuesta de 5 dimensiones atribuidas a Hoyos porque dos de ellas (justicia procedimental,
   autonomía/agencia humana) no aparecen en su trabajo (verificado por búsqueda de texto).
4. **Sesgos que cubre la capa 1:** solo los decidibles *sin mirar los datos*: **encuadre** (Y no mide Y\*),
   **histórico** (Y refleja decisiones o desigualdades pasadas) y **de selección** (Y solo se observa en quien fue
   seleccionado). Los que requieren datos (representación/muestreo, agregación, evaluación) quedan para capas
   siguientes y se declaran fuera de alcance. Medición y bucles de retroalimentación: trabajo futuro.
   *Nota:* «sesgo de encuadre» no es un término de la ISO 24027. **Corrección (2026-10-16):** leído Selbst et al. (2019), su «framing trap» (no modelar todo el sistema sobre el que se aplica el criterio) NO es lo que aquí se llama encuadre; lo que aquí se mide corresponde al *measurement bias* (proxy de un constructo) de Suresh y Guttag (2021, §3.3).
5. **Evaluación como estudio de ablación:** (A) solo reglas, (B) LLM sin normativas, (C) LLM con RAG; se registra
   tanto el resultado final (reglas + LLM) como el juicio del LLM *antes* de fusionarlo, porque el LLM no puede
   quitar lo que detectan las reglas (OR) y el resultado final no aísla su aporte. N=5 repeticiones, variantes de
   redacción del mismo caso (sensibilidad), latencia, validez de citas, acuerdo entre dos etiquetadores (kappa).
6. **Regla metodológica:** los casos de evaluación los etiquetan personas *antes* de ejecutar; no se ajusta el
   agente con ellos. Los 5 casos sintéticos con que se construyó el agente son «de desarrollo» y *no* son evidencia.

## 4. Hallazgos empíricos hasta ahora
- **Caso Adult (UCI, censo de EE. UU. 1994, 48.842 filas):** Y = ingreso > 50.000 USD (23,9 % positivo). Tasa
  positiva: mujeres 10,9 % vs. hombres 30,4 % (razón 0,36); por raza, razón mínima/máxima 0,44. Muestra filtrada
  (solo con ingresos y horas > 0), 7,4 % de filas con faltantes, el umbral son dólares de 1994. **No registra ninguna
  decisión sobre personas**, por lo que la etiqueta de sesgo de encuadre *depende del uso declarado*.
- Con la declaración «Empleo, selección de personal y evaluación socioeconómica / Y\* = capacidad económica, mérito
  o suficiencia», el agente (solo reglas) dio: en cobertura (Anexo III 4(a) y 4(b)), categoría alta,
  `framing_bias_suspected = False`. Un análisis experto (del propio constructor, por tanto *no independiente*) da
  `True` (Y\* compuesto de tres constructos; ingreso ≠ mérito; sesgo histórico; umbral rígido; muestra filtrada).
  **Es un falso negativo de las reglas** (no hay antipatrón para «umbral de ingreso como sustituto de mérito»). No se
  añadió regla para no invalidar el caso como evaluación.
- Prueba de humo con Gemini (4 casos de desarrollo, 1 repetición): falsos positivos en el caso control (Y = pago
  observado en muestra aleatoria) en ambas configuraciones con LLM; latencia media 11,7 s sin normas y 21,2 s con RAG.
  *Con n=4 no es concluyente.*
- Con el uso descriptivo (Y\* = el ingreso), el agente responde fuera de cobertura (razonable).

## 5. Limitaciones y amenazas a la validez (declaradas)
- Los antipatrones y los 5 casos de desarrollo los escribió el constructor: riesgo de circularidad.
- ISO 24027 solo en vista previa (no se puede comprar); el concepto de encuadre se apoya en una síntesis propia y literatura.
- La validación de citas comprueba que el pasaje *exista* entre los recuperados, no que *respalde* la afirmación.
- Toda la Capa 1 depende de lo que declare el auditor (sensibilidad a la redacción: aún sin medir con el LLM).
- **Cuota:** el nivel gratuito de Gemini permite 20 llamadas de generación/día/modelo; la evaluación completa
  (≈100+ llamadas) requiere nivel de pago, otro modelo o repartirse en días. Tras los últimos cambios de esquema y
  prompt **no se ha verificado el comportamiento del modelo real** (los tests lo simulan).
- Cobertura normativa solo UE + marcos internacionales; GDPR Art. 22, ISO 42001, Ley 1581 (Colombia) y el Marco
  Ético de IA de Colombia están declarados como no incorporados.
- Con pocos casos (<30) las métricas son exploratorias.

## 6. Estado técnico
79 tests en verde (con LLM simulado). Corpus indexado: 844 pasajes. Arnés de evaluación implementado y probado de
punta a punta (salvo corrida completa con LLM).

## 7. Preguntas concretas para el revisor
1. **Conjunto de sesgos.** ¿Son encuadre, histórico y de selección una elección coherente y *decidible a partir de
   la declaración*? ¿Se solapan de forma que dificulte etiquetar? ¿Falta alguno decidible sin datos?
2. **Definiciones operativas.** Propón definiciones mutuamente excluyentes y criterios de etiquetado para los tres,
   de modo que dos anotadores independientes coincidan (¿cómo evitar que «histórico» y «encuadre» se confundan en
   un caso como Adult?).
3. **Forma de la salida.** ¿Es mejor una ficha en secciones con hipótesis trazables (y el booleano derivado) o un
   booleano más una explicación? ¿Qué campos de «comprensión del contexto» faltan (partes interesadas, naturaleza
   de Y, tipo de decisión) según estándares como IEEE 7000 (ConOps y exploración de contexto)?
4. **Diseño de la evaluación.** ¿Es válido el estudio de ablación (A/B/C, resultado final vs. juicio solo del LLM)?
   ¿Qué tamaño mínimo de muestra y qué métricas (kappa, F1, sensibilidad a la redacción) son defendibles para una
   tesis? ¿Qué sesgos de evaluación (circularidad, fuga de información del prompt, no determinismo) faltan?
5. **Fuera de cobertura.** ¿Es defendible tratar todo uso fuera del Anexo III como «no clasificable» en lugar de
   dar una categoría? ¿Qué se pierde?
6. **Privacidad.** Si el proyecto se especializa también en privacidad, ¿qué hipótesis *decidibles sin datos* debería
   plantear la Capa 1 (p. ej. riesgo de reidentificación por cuasi-identificadores declarados)?
7. **Casos de estudio.** Para Adult: ¿cómo debería etiquetarse según el uso declarado y por qué? Sugiere 3 a 5
   datasets públicos adicionales con Y\*/Y documentables y etiquetas defendibles (incluyendo controles sin sesgo).
8. **Riesgos no mencionados** que invaliden las conclusiones de la tesis.
