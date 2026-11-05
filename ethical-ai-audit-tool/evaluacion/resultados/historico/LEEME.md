# Corridas intermedias (histórico)

Ejecuciones anteriores a las finales. Se conservan porque documentan cómo se llegó a los resultados y la variación del modelo entre corridas, pero **sus cifras no se citan como resultado**.

## Ensayos de la ablación de la primera capa

| Carpeta | Estado |
|---|---|
| `20261011-155249/` | Primera evaluación del agente de contexto (6 casos, 1 repetición), con una versión anterior del sistema. |
| `20261026-101852/` | **Inválido:** la cuota de Gemini se agotó a mitad de la corrida. |
| `20261026-155229/`, `20261026-155704/` | **Incompletos:** errores de cuota (429) y del servicio (503). |
| `20261026-163249/` | **Incompleto:** primer intento con 5 repeticiones; fallaron la mayoría de las ejecuciones con modelo. |

El detalle de cada intento está en `evaluacion/informe_evaluacion.md`, sección 3.5. La ablación válida es `../20261026-170014/`.

## Corridas completas intermedias

| Archivos | Qué son |
|---|---|
| `*-2026-10-19-completo.json`, `*-2026-10-21-completo.json`, `*-2026-10-25-completo.json` | Auditorías completas con versiones anteriores del sistema. |
| `compas-2026-10-21-intento1-sin-llm.json`, `compas-2026-10-25-intento1-sin-llm.json` | Intentos en que la primera capa corrió sin el modelo (solo reglas). |
| `*-2026-10-27-completo.json` | Corridas del 27 de octubre sobre los conjuntos conocidos y los cinco casos sintéticos de desarrollo. |
