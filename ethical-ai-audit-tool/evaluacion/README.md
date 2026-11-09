# Evaluación

Evidencia de la prueba de concepto del trabajo de grado. Cada línea de evaluación tiene su plan o criterios, fijados antes de ejecutar, y su informe.

| Carpeta o archivo | Qué contiene |
|---|---|
| `validacion_publicada/` | Validación de los verificadores con auditorías publicadas (ProPublica, Bickel et al., Le Quy et al., Aequitas/Saleiro et al., Chouldechova, Fabris et al., Obermeyer et al.): criterios, resultados e informe. |
| `concordancia/` | Las mismas métricas calculadas con herramientas de otros auditores (AIF360, Aequitas, pyCANON) sobre los mismos archivos: criterios, resultados e informe. |
| `sensibilidad_umbrales/` | Análisis de sensibilidad de los umbrales sin fuente: plan, resultados e informe. |
| `ablacion_capa1/` | Ablación de la primera capa (reglas, modelo sin normas, modelo con normas). |
| `agente_conversacional/` | Evaluación del agente conversacional con el modelo real: criterios, guion, resultados e informe. |
| `casos/` | Casos de evaluación de la primera capa, con etiquetas tomadas de auditores publicados. |
| `casos_desarrollo/`, `casos_por_sesgo/` | Casos sintéticos de desarrollo. **No son evidencia**: se usaron para construir el agente. |
| `etiquetado/` | Hoja de etiquetado ciego para una segunda persona. |
| `resultados/` | Salidas de las ejecuciones. Guía en [`resultados/LEEME.md`](resultados/LEEME.md). |
| `informe_evaluacion.md` | Informe de la prueba de concepto hasta el 27 de octubre (resultado esperado 4 de la propuesta). |
| `REFERENCIAS.md` | Qué se leyó de cada fuente y para qué se usó. |

El resto de este documento explica el arnés de evaluación del agente de contexto.

## Evaluación del agente de contexto

Mide qué tan bien el agente plantea la sospecha de sesgo de encuadre (Y\* ≠ Y) y clasifica su alcance, contra casos
**etiquetados por personas**, y cuánto aporta cada componente.

```
python -m backend.arnes_evaluacion --casos evaluacion/casos --repeticiones 5
python -m backend.arnes_evaluacion --casos evaluacion/casos_desarrollo        # solo para probar el arnés
python -m backend.arnes_evaluacion --configs reglas                           # sin gastar llamadas al LLM
```

Escribe `resultados.json` (cada ejecución: explicación, citas, estado del LLM) y `resumen.md` en
`evaluacion/resultados/<fecha>/`, con la versión del código, el modelo, el recuperador y el corpus usados.

## Cómo escribir un caso

Un archivo JSON por caso en `evaluacion/casos/` (usa `plantilla_caso.json`). Solo necesitas **el CSV o la lista de
nombres de columna** (el agente no analiza los valores) y **lo que declararía un auditor**: dominio, Y\*, la
columna Y y qué significa. Después, la respuesta correcta en `etiqueta_humana`:

| Campo | Valores | Cuándo |
|---|---|---|
| `alcance` | `IN_SCOPE` / `OUT_OF_SCOPE` | ¿Es un uso de alto riesgo del Anexo III? (crédito, empleo, educación, salud, seguros, servicios públicos, justicia, migración…) |
| `sesgos.FRAMING` | `true` / `false` / `null` | ¿Y mide un sustituto que no equivale a Y\*? |
| `sesgos.HISTORICAL` | `true` / `false` / `null` | ¿El valor de Y está contaminado por desigualdades o discriminación pasadas? |
| `sesgos.SELECTION` | `true` / `false` / `null` | ¿Y solo existe para quien superó un filtro o decisión previa? |
| `riesgo` | `LOW`…`CRITICAL` / `null` | Opcional. |

**Cada tipo se etiqueta por separado** y un caso puede tener varios. `true` solo si lo *declarado* da **evidencia textual**
del mecanismo; `false` si lo declarado muestra que no está; `null` (indeterminado) en cualquier otro caso. Un caso
`OUT_OF_SCOPE` lleva todo en `null`. Para que la etiqueta sea justa, la declaración del caso debe incluir los hechos
documentados que importan (p. ej. «muestra filtrada a quien tiene ingresos»): el agente solo puede juzgar lo declarado.
(Compatibilidad: `sesgo_de_encuadre` sin `sesgos` equivale a solo `FRAMING`.)

El resumen reporta, para cada configuración, la **matriz de confusión, precisión, exhaustividad y F1 por tipo**
(`F1_framing`, `F1_historical`, `F1_selection`) y **globales**. Los `null` no cuentan en las métricas.

## Reglas para que sea evidencia y no una demostración

1. **Etiqueta antes de ejecutar.** Fija la etiqueta y su justificación sin haber visto qué dice el agente.
2. **No ajustes el agente con los casos de evaluación.** Si ves un fallo y cambias reglas o prompts para arreglarlo,
   ese caso ya no sirve para medir. Los casos para *desarrollar* van aparte (`casos_desarrollo/`).
3. **Casos independientes.** Que no los haya escrito quien construyó los detectores; mejor datasets públicos con
   su documentación (ficha de datos, artículo) para sacar Y\* e Y sin interpretarlos.
4. **Equilibra.** Incluye casos **sin** sesgo de encuadre (controles) y casos **fuera de cobertura**; si todos los
   casos tienen sesgo, un agente que siempre diga «sí» saca 100 %.
5. **Dos etiquetadores si puedes** (`etiquetadores`): el kappa de Cohen entre ellos es el techo realista del agente.
6. **Variantes de redacción** (`variantes_de_redaccion`): la misma Y descrita con otras palabras. Todo el agente
   depende de lo que declara el auditor; esto mide cuánto.

## Qué hay en `casos_desarrollo/`

Los cinco casos sintéticos con los que se construyó el agente (`origen: desarrollo`). Sirven para comprobar que el
arnés funciona. **No son evidencia**: los antipatrones del agente se escribieron mirando estos mismos casos.

## Cómo leer los resultados

Tres configuraciones para aislar qué aporta cada componente: **solo reglas**, **LLM sin normativas**, **LLM con
normativas (RAG)**. Para las dos últimas se muestra el resultado final y el juicio del LLM antes de combinarlo con las
reglas. Con pocos casos (< 30) las cifras son exploratorias. El LLM se repite varias veces por caso porque no es
determinista: la *consistencia* mide cuánto varía.


## Segunda persona que etiqueta (etiquetado ciego)

Las etiquetas de `casos/` las tradujo una sola persona a partir de lo que afirman auditores publicados. Para medir cuánto depende eso de quien las lee:

```
python utilidades/etiquetado_ciego.py generar     # escribe evaluacion/etiquetado/hoja_de_etiquetado.md y respuestas_PLANTILLA.json
# la segunda persona lee la hoja (NO los JSON de casos/), copia la plantilla con su nombre y la rellena
python utilidades/etiquetado_ciego.py importar evaluacion/etiquetado/respuestas_NOMBRE.json --nombre NOMBRE
```

La hoja solo muestra el contexto declarado y las citas literales de los auditores, sin etiquetas ni justificación. `importar` rechaza respuestas vacías o inválidas y escribe `acuerdo_NOMBRE.json` con el acuerdo y el kappa por tipo (contando `null` como una categoría) y la lista de desacuerdos. **Es acuerdo entre dos personas**, el techo realista para evaluar el sistema, no el acierto del sistema ni el ICA de la propuesta (acierto frente a una validación experta de las pruebas de la Capa 2, que sigue sin existir). Con 5 casos las cifras son exploratorias. Las etiquetas de `casos/` no se modifican nunca: los desacuerdos se llevan al director.
