# Evaluación del agente de contexto

- **Fecha:** 2026-10-26T16:32:49 · **Versión:** `4d3a9be`
- **LLM:** gemini-3.6-flash (temperatura 0.0) · **Recuperador:** layer1-chroma (gemini-embedding-001) · **Repeticiones por caso:** 5 · **Caché de respuestas del LLM: activada** (parte de las respuestas pueden venir de una corrida anterior)
- **Casos:** 5 · **Configuraciones:** reglas, llm_sin_normas, llm_con_normas
- **Corpus:** EU_AI_ACT (485); HOYOS_2025 (69); IEEE_7000 (174); ISO_24027 (45); NIST_AI_RMF (71)

## Advertencias

- Con 5 casos las métricas son **exploratorias**: una diferencia de un caso mueve los porcentajes mucho; no hay potencia para inferencia estadística.
- En «LLM sin normativas» hubo ejecuciones donde el LLM falló o su respuesta se descartó ({'error': 13}); esas caen a las reglas y **contaminan las filas de LLM**: no las interpretes como resultados del modelo (causa frecuente: límite diario del nivel gratuito). Motivos registrados: {"GoogleRateLimitError: Error calling model 'gemini-3.6-flash' (RESOURCE_EXHAUSTED): 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://ai.google.dev/gemini-api/docs/rate-limits. To mon": 13}.
- En «LLM con normativas (RAG)» hubo ejecuciones donde el LLM falló o su respuesta se descartó ({'error': 18}); esas caen a las reglas y **contaminan las filas de LLM**: no las interpretes como resultados del modelo (causa frecuente: límite diario del nivel gratuito). Motivos registrados: {"GoogleRateLimitError: Error calling model 'gemini-3.6-flash' (RESOURCE_EXHAUSTED): 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://ai.google.dev/gemini-api/docs/rate-limits. To mon": 17, "GoogleAPIError: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}}": 1}.

## Alcance (dentro / fuera de cobertura)

Exactitud: **1.00** sobre 5 casos.

## Sospecha de sesgos (clase positiva = hay sesgo)

Solo casos en cobertura con etiqueta definida (true/false) para ese tipo; las etiquetas «indeterminado» no cuentan. «Sin resp.» = el agente no emitió juicio (fuera de cobertura o el LLM no respondió).

### Resumen de F1

| Configuración / fuente | F1 encuadre | F1 histórico | F1 selección | F1 global |
|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 0.50 | — | — | 0.29 |
| LLM sin normativas — resultado final | 0.80 | 0.67 | — | 0.67 |
| LLM sin normativas — solo el LLM | 1.00 | 1.00 | 1.00 | 1.00 |
| LLM con normativas (RAG) — resultado final | 0.80 | — | — | 0.50 |
| LLM con normativas (RAG) — solo el LLM | 1.00 | 1.00 | 1.00 | 1.00 |

### Encuadre (FRAMING)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 3 | 0.33 | 1.00 | 0.33 | 0.50 | 1 | 0 | 0 | 2 | 0 |
| LLM sin normativas — resultado final | 3 | 0.67 | 1.00 | 0.67 | 0.80 | 2 | 0 | 0 | 1 | 0 |
| LLM sin normativas — solo el LLM | 3 | 0.67 | 1.00 | 1.00 | 1.00 | 2 | 0 | 0 | 0 | 1 |
| LLM con normativas (RAG) — resultado final | 3 | 0.67 | 1.00 | 0.67 | 0.80 | 2 | 0 | 0 | 1 | 0 |
| LLM con normativas (RAG) — solo el LLM | 3 | 0.67 | 1.00 | 1.00 | 1.00 | 2 | 0 | 0 | 0 | 1 |

### Histórico (HISTORICAL)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 2 | 0.00 | — | 0.00 | — | 0 | 0 | 0 | 2 | 0 |
| LLM sin normativas — resultado final | 2 | 0.50 | 1.00 | 0.50 | 0.67 | 1 | 0 | 0 | 1 | 0 |
| LLM sin normativas — solo el LLM | 2 | 0.50 | 1.00 | 1.00 | 1.00 | 1 | 0 | 0 | 0 | 1 |
| LLM con normativas (RAG) — resultado final | 2 | 0.00 | — | 0.00 | — | 0 | 0 | 0 | 2 | 0 |
| LLM con normativas (RAG) — solo el LLM | 2 | 1.00 | 1.00 | 1.00 | 1.00 | 2 | 0 | 0 | 0 | 0 |

### Selección (SELECTION)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 1 | 0.00 | — | 0.00 | — | 0 | 0 | 0 | 1 | 0 |
| LLM sin normativas — resultado final | 1 | 0.00 | — | 0.00 | — | 0 | 0 | 0 | 1 | 0 |
| LLM sin normativas — solo el LLM | 1 | 1.00 | 1.00 | 1.00 | 1.00 | 1 | 0 | 0 | 0 | 0 |
| LLM con normativas (RAG) — resultado final | 1 | 0.00 | — | 0.00 | — | 0 | 0 | 0 | 1 | 0 |
| LLM con normativas (RAG) — solo el LLM | 1 | 1.00 | 1.00 | 1.00 | 1.00 | 1 | 0 | 0 | 0 | 0 |

### Global (todos los tipos juntos)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 6 | 0.17 | 1.00 | 0.17 | 0.29 | 1 | 0 | 0 | 5 | 0 |
| LLM sin normativas — resultado final | 6 | 0.50 | 1.00 | 0.50 | 0.67 | 3 | 0 | 0 | 3 | 0 |
| LLM sin normativas — solo el LLM | 6 | 0.67 | 1.00 | 1.00 | 1.00 | 4 | 0 | 0 | 0 | 2 |
| LLM con normativas (RAG) — resultado final | 6 | 0.33 | 1.00 | 0.33 | 0.50 | 2 | 0 | 0 | 4 | 0 |
| LLM con normativas (RAG) — solo el LLM | 6 | 0.83 | 1.00 | 1.00 | 1.00 | 5 | 0 | 0 | 0 | 1 |

*«Resultado final» = lo que entrega el producto (reglas y LLM combinados: el LLM nunca quita un antipatrón detectado por las reglas, y una sospecha del LLM sin evidencia textual verificable se descarta). «Solo el LLM» = su juicio antes de combinarlo. La diferencia entre filas mide qué aporta cada componente.*

## Comportamiento del LLM

| Configuración | Consistencia entre repeticiones | Citas válidas del LLM por respuesta | Latencia media (s) | Estados del LLM |
|---|---|---|---|---|
| LLM sin normativas | 0.90 | 0.00 | 25.36 | {'accepted': 12, 'error': 13} |
| LLM con normativas (RAG) | 1.00 | 2.25 | 28.82 | {'accepted': 7, 'error': 18} |

*Citas del LLM = pasajes recuperados que citó el modelo, sin contar el piso de reglas del Anexo III (que siempre se cita). Consistencia = fracción de repeticiones que coinciden con la mayoritaria (1.00 = siempre igual). Estados: `accepted` (usable), `rejected_no_valid_citations` (descartado, cae a las reglas), `error`, `unavailable`.*

## Caso por caso

Por tipo de sesgo: E = encuadre, H = histórico, S = selección. ✓ acierta · ✗ falla · · sin respuesta; solo se muestran los tipos con etiqueta. Resultado final (mayoría de las repeticiones).

| Caso | Etiqueta (alcance · sesgos) | Solo reglas (sin LLM) | LLM sin normativas | LLM con normativas (RAG) |
|---|---|---|---|---|
| adult_ingreso_para_empleo | IN_SCOPE · E=sí | E✗ | E✓ (acuerdo 1.00) | E✓ (acuerdo 0.60) |
| berkeley_admision_posgrado | IN_SCOPE · H=sí | H✗ | H✓ (acuerdo 0.80) | H✗ (acuerdo 0.60) |
| compas_riesgo_reincidencia | IN_SCOPE · E=sí H=sí | E✗ H✗ | E✗ H✗ (acuerdo 0.60) | E✗ H✗ (acuerdo 0.80) |
| german_credit_otorgamiento | IN_SCOPE · S=sí | S✗ | S✗ (acuerdo 0.80) | S✗ (acuerdo 0.80) |
| obermeyer_riesgo_en_salud | IN_SCOPE · E=sí | E✓ | E✓ (acuerdo 1.00) | E✓ (acuerdo 1.00) |

El detalle de cada ejecución (explicaciones, citas, estados) está en `resultados.json`.
