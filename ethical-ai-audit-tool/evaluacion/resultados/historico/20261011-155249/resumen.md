# Evaluación del agente de contexto

- **Fecha:** 2026-10-11T15:52:49 · **Versión:** `96645fc` (con cambios sin commitear)
- **LLM:** gemini-3.6-flash (temperatura 0.0) · **Recuperador:** chroma+gemini · **Repeticiones por caso:** 1
- **Casos:** 6 · **Configuraciones:** reglas, llm_con_normas
- **Corpus:** EU_AI_ACT (485); HOYOS_2025 (69); IEEE_7000 (174); ISO_24027 (45); NIST_AI_RMF (71)

## Advertencias

- Con 6 casos las métricas son **exploratorias**: una diferencia de un caso mueve los porcentajes mucho; no hay potencia para inferencia estadística.
- 6 caso(s) son de **desarrollo** (escritos por quien construyó el detector): miden que el código hace lo diseñado, no que detecte sesgo en casos independientes → encuadre_control_educacion, encuadre_positivo_educacion, historico_control_beneficios, historico_positivo_beneficios, seleccion_control_credito, seleccion_positivo_credito.
- En «LLM con normativas (RAG)» hubo ejecuciones donde el LLM falló o su respuesta se descartó ({'error': 1}); esas caen a las reglas y **contaminan las filas de LLM**: no las interpretes como resultados del modelo (causa frecuente: límite diario del nivel gratuito).

## Alcance (dentro / fuera de cobertura)

Exactitud: **0.67** sobre 6 casos. Errores: encuadre_control_educacion, encuadre_positivo_educacion.

## Sospecha de sesgos (clase positiva = hay sesgo)

Solo casos en cobertura con etiqueta definida (true/false) para ese tipo; las etiquetas «indeterminado» no cuentan. «Sin resp.» = el agente no emitió juicio (fuera de cobertura o el LLM no respondió).

### Resumen de F1

| Configuración / fuente | F1 encuadre | F1 histórico | F1 selección | F1 global |
|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | — | — | — | — |
| LLM con normativas (RAG) — resultado final | — | 1.00 | — | 0.40 |
| LLM con normativas (RAG) — solo el LLM | — | 1.00 | — | 1.00 |

### Encuadre (FRAMING)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 5 | 0.40 | 0.00 | — | — | 0 | 1 | 2 | 0 | 2 |
| LLM con normativas (RAG) — resultado final | 5 | 0.40 | 0.00 | — | — | 0 | 1 | 2 | 0 | 2 |
| LLM con normativas (RAG) — solo el LLM | 5 | 0.40 | — | — | — | 0 | 0 | 2 | 0 | 3 |

### Histórico (HISTORICAL)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 4 | 0.25 | — | 0.00 | — | 0 | 0 | 1 | 1 | 2 |
| LLM con normativas (RAG) — resultado final | 4 | 0.50 | 1.00 | 1.00 | 1.00 | 1 | 0 | 1 | 0 | 2 |
| LLM con normativas (RAG) — solo el LLM | 4 | 0.50 | 1.00 | 1.00 | 1.00 | 1 | 0 | 1 | 0 | 2 |

### Selección (SELECTION)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 6 | 0.33 | 0.00 | 0.00 | — | 0 | 1 | 2 | 1 | 2 |
| LLM con normativas (RAG) — resultado final | 6 | 0.33 | 0.00 | 0.00 | — | 0 | 1 | 2 | 1 | 2 |
| LLM con normativas (RAG) — solo el LLM | 6 | 0.50 | — | — | — | 0 | 0 | 3 | 0 | 3 |

### Global (todos los tipos juntos)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 15 | 0.33 | 0.00 | 0.00 | — | 0 | 2 | 5 | 2 | 6 |
| LLM con normativas (RAG) — resultado final | 15 | 0.40 | 0.33 | 0.50 | 0.40 | 1 | 2 | 5 | 1 | 6 |
| LLM con normativas (RAG) — solo el LLM | 15 | 0.47 | 1.00 | 1.00 | 1.00 | 1 | 0 | 6 | 0 | 8 |

*«Resultado final» = lo que entrega el producto (reglas y LLM combinados: el LLM nunca quita un antipatrón detectado por las reglas, y una sospecha del LLM sin evidencia textual verificable se descarta). «Solo el LLM» = su juicio antes de combinarlo. La diferencia entre filas mide qué aporta cada componente.*

## Nivel de riesgo (casos con riesgo etiquetado)

| Configuración | n | Exactitud |
|---|---|---|
| Solo reglas (sin LLM) | 6 | 0.67 |
| LLM con normativas (RAG) | 6 | 0.67 |

## Comportamiento del LLM

| Configuración | Consistencia entre repeticiones | Citas válidas del LLM por respuesta | Latencia media (s) | Estados del LLM |
|---|---|---|---|---|
| LLM con normativas (RAG) | 1.00 | 2.33 | 28.50 | {'skipped_out_of_scope': 2, 'accepted': 3, 'error': 1} |

*Citas del LLM = pasajes recuperados que citó el modelo, sin contar el piso de reglas del Anexo III (que siempre se cita). Consistencia = fracción de repeticiones que coinciden con la mayoritaria (1.00 = siempre igual). Estados: `accepted` (usable), `rejected_no_valid_citations` (descartado, cae a las reglas), `error`, `unavailable`.*

## Sensibilidad a la redacción

¿Cambia el resultado al describir lo mismo con otras palabras?

| Configuración | Casos con variantes | Casos donde cambia el resultado |
|---|---|---|
| Solo reglas (sin LLM) | 3 | 1 |
| LLM con normativas (RAG) | 3 | 1 |

## Caso por caso

Por tipo de sesgo: E = encuadre, H = histórico, S = selección. ✓ acierta · ✗ falla · · sin respuesta; solo se muestran los tipos con etiqueta. Resultado final (mayoría de las repeticiones).

| Caso | Etiqueta (alcance · sesgos) | Solo reglas (sin LLM) | LLM con normativas (RAG) |
|---|---|---|---|
| encuadre_control_educacion | IN_SCOPE · E=no H=no S=no | E· H· S· | E· H· S· |
| encuadre_positivo_educacion | IN_SCOPE · E=sí H=no S=no | E· H· S· | E· H· S· |
| historico_control_beneficios | IN_SCOPE · E=no H=no S=no | E✓ H✓ S✓ | E✓ H✓ S✓ (acuerdo 1.00) |
| historico_positivo_beneficios | IN_SCOPE · H=sí S=no | H✗ S✗ | H✓ S✗ (acuerdo 1.00) |
| seleccion_control_credito | IN_SCOPE · E=no S=no | E✓ S✓ | E✓ S✓ (acuerdo 1.00) |
| seleccion_positivo_credito | IN_SCOPE · E=no S=sí | E✗ S✗ | E✗ S✗ (acuerdo 1.00) |

El detalle de cada ejecución (explicaciones, citas, estados) está en `resultados.json`.
