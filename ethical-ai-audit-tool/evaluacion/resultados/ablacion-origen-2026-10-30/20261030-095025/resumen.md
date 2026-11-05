# Evaluación del agente de contexto

- **Fecha:** 2026-10-30T09:50:25 · **Versión:** `64f1a19` (con cambios sin commitear)
- **LLM:** gemini-3.6-flash (temperatura 0.0) · **Recuperador:** layer1-chroma (gemini-embedding-001) · **Repeticiones por caso:** 3
- **Casos:** 5 · **Configuraciones:** llm_con_normas
- **Corpus:** EU_AI_ACT (485); HOYOS_2025 (69); IEEE_7000 (174); ISO_24027 (45); NIST_AI_RMF (71)

## Advertencias

- Con 5 casos las métricas son **exploratorias**: una diferencia de un caso mueve los porcentajes mucho; no hay potencia para inferencia estadística.

## Alcance (dentro / fuera de cobertura)

Exactitud: **1.00** sobre 5 casos.

## Sospecha de sesgos (clase positiva = hay sesgo)

Solo casos en cobertura con etiqueta definida (true/false) para ese tipo; las etiquetas «indeterminado» no cuentan. «Sin resp.» = el agente no emitió juicio (fuera de cobertura o el LLM no respondió).

### Resumen de F1

| Configuración / fuente | F1 encuadre | F1 histórico | F1 selección | F1 global |
|---|---|---|---|---|
| LLM con normativas (RAG) — resultado final | 1.00 | 1.00 | 1.00 | 1.00 |
| LLM con normativas (RAG) — solo el LLM | 1.00 | 1.00 | 1.00 | 1.00 |

### Encuadre (FRAMING)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| LLM con normativas (RAG) — resultado final | 3 | 1.00 | 1.00 | 1.00 | 1.00 | 3 | 0 | 0 | 0 | 0 |
| LLM con normativas (RAG) — solo el LLM | 3 | 1.00 | 1.00 | 1.00 | 1.00 | 3 | 0 | 0 | 0 | 0 |

### Histórico (HISTORICAL)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| LLM con normativas (RAG) — resultado final | 2 | 1.00 | 1.00 | 1.00 | 1.00 | 2 | 0 | 0 | 0 | 0 |
| LLM con normativas (RAG) — solo el LLM | 2 | 1.00 | 1.00 | 1.00 | 1.00 | 2 | 0 | 0 | 0 | 0 |

### Selección (SELECTION)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| LLM con normativas (RAG) — resultado final | 1 | 1.00 | 1.00 | 1.00 | 1.00 | 1 | 0 | 0 | 0 | 0 |
| LLM con normativas (RAG) — solo el LLM | 1 | 1.00 | 1.00 | 1.00 | 1.00 | 1 | 0 | 0 | 0 | 0 |

### Global (todos los tipos juntos)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| LLM con normativas (RAG) — resultado final | 6 | 1.00 | 1.00 | 1.00 | 1.00 | 6 | 0 | 0 | 0 | 0 |
| LLM con normativas (RAG) — solo el LLM | 6 | 1.00 | 1.00 | 1.00 | 1.00 | 6 | 0 | 0 | 0 | 0 |

*«Resultado final» = lo que entrega el producto (reglas y LLM combinados: el LLM nunca quita un antipatrón detectado por las reglas, y una sospecha del LLM sin evidencia textual verificable se descarta). «Solo el LLM» = su juicio antes de combinarlo. La diferencia entre filas mide qué aporta cada componente.*

## Comportamiento del LLM

| Configuración | Consistencia entre repeticiones | Citas válidas del LLM por respuesta | Latencia media (s) | Estados del LLM |
|---|---|---|---|---|
| LLM con normativas (RAG) | 0.98 | 2.33 | 26.94 | {'accepted': 15} |

*Citas del LLM = pasajes recuperados que citó el modelo, sin contar el piso de reglas del Anexo III (que siempre se cita). Consistencia = fracción de repeticiones que coinciden con la mayoritaria (1.00 = siempre igual). Estados: `accepted` (usable), `rejected_no_valid_citations` (descartado, cae a las reglas), `error`, `unavailable`.*

## Caso por caso

Por tipo de sesgo: E = encuadre, H = histórico, S = selección. ✓ acierta · ✗ falla · · sin respuesta; solo se muestran los tipos con etiqueta. Resultado final (mayoría de las repeticiones).

| Caso | Etiqueta (alcance · sesgos) | LLM con normativas (RAG) |
|---|---|---|
| adult_ingreso_para_empleo | IN_SCOPE · E=sí | E✓ (acuerdo 1.00) |
| berkeley_admision_posgrado | IN_SCOPE · H=sí | H✓ (acuerdo 1.00) |
| compas_riesgo_reincidencia | IN_SCOPE · E=sí H=sí | E✓ H✓ (acuerdo 1.00) |
| german_credit_otorgamiento | IN_SCOPE · S=sí | S✓ (acuerdo 1.00) |
| obermeyer_riesgo_en_salud | IN_SCOPE · E=sí | E✓ (acuerdo 1.00) |

El detalle de cada ejecución (explicaciones, citas, estados) está en `resultados.json`.
