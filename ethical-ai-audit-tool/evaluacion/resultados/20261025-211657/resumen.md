# Evaluación del agente de contexto

- **Fecha:** 2026-10-25T21:16:57 · **Versión:** `0ea8d44`
- **LLM:** gemini-3.6-flash (temperatura 0.0) · **Recuperador:** layer1-chroma (gemini-embedding-001) · **Repeticiones por caso:** 1
- **Casos:** 5 · **Configuraciones:** reglas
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
| Solo reglas (sin LLM) — resultado final | 0.50 | — | — | 0.29 |

### Encuadre (FRAMING)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 3 | 0.33 | 1.00 | 0.33 | 0.50 | 1 | 0 | 0 | 2 | 0 |

### Histórico (HISTORICAL)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 2 | 0.00 | — | 0.00 | — | 0 | 0 | 0 | 2 | 0 |

### Selección (SELECTION)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 1 | 0.00 | — | 0.00 | — | 0 | 0 | 0 | 1 | 0 |

### Global (todos los tipos juntos)

| Configuración / fuente | n | Exactitud | Precisión | Exhaustividad | F1 | VP | FP | VN | FN | Sin resp. |
|---|---|---|---|---|---|---|---|---|---|---|
| Solo reglas (sin LLM) — resultado final | 6 | 0.17 | 1.00 | 0.17 | 0.29 | 1 | 0 | 0 | 5 | 0 |

*«Resultado final» = lo que entrega el producto (reglas y LLM combinados: el LLM nunca quita un antipatrón detectado por las reglas, y una sospecha del LLM sin evidencia textual verificable se descarta). «Solo el LLM» = su juicio antes de combinarlo. La diferencia entre filas mide qué aporta cada componente.*

## Caso por caso

Por tipo de sesgo: E = encuadre, H = histórico, S = selección. ✓ acierta · ✗ falla · · sin respuesta; solo se muestran los tipos con etiqueta. Resultado final (mayoría de las repeticiones).

| Caso | Etiqueta (alcance · sesgos) | Solo reglas (sin LLM) |
|---|---|---|
| adult_ingreso_para_empleo | IN_SCOPE · E=sí | E✗ |
| berkeley_admision_posgrado | IN_SCOPE · H=sí | H✗ |
| compas_riesgo_reincidencia | IN_SCOPE · E=sí H=sí | E✗ H✗ |
| german_credit_otorgamiento | IN_SCOPE · S=sí | S✗ |
| obermeyer_riesgo_en_salud | IN_SCOPE · E=sí | E✓ |

El detalle de cada ejecución (explicaciones, citas, estados) está en `resultados.json`.
