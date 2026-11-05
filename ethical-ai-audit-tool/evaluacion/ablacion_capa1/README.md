# Ablación de la Capa 1

Mide cuánto aporta cada componente del agente de contexto, con las tres configuraciones del arnés (`backend/arnes_evaluacion/ejecutor.py`):

| Configuración | Qué es |
|---|---|
| `reglas` | Solo las reglas deterministas (sin modelo de lenguaje). |
| `llm_sin_normas` | Modelo de lenguaje sin recuperar normas (sin RAG). |
| `llm_con_normas` | Modelo de lenguaje con RAG sobre las normas (el producto completo). |

```
python -m backend.arnes_evaluacion --casos evaluacion/casos --repeticiones 5
python -m backend.arnes_evaluacion --configs reglas        # sin gastar llamadas al modelo
```

Necesita cuota de Gemini (el nivel gratuito permite 20 generaciones al día) y que el servicio responda. Las reglas para que esto cuente como evidencia (etiquetas fijadas antes de ejecutar, casos independientes de quien construyó los detectores) están en [`../README.md`](../README.md). Los resultados se escriben en `evaluacion/resultados/<fecha>/`.

## Estado (actualizado el 5 de noviembre de 2026)

Ejecutada. La corrida válida es `evaluacion/resultados/20261026-170014/` (5 repeticiones por caso) y la línea base solo con reglas, `evaluacion/resultados/20261025-211657/`. Los intentos fallidos por cuota están en `evaluacion/resultados/historico/`. La lectura de los resultados está en `evaluacion/informe_evaluacion.md`, sección 3.5, y en la tesis, Tabla 6.

## Casos (2026-10-24)

Cinco casos en `evaluacion/casos/` (COMPAS, Berkeley, Adult, German Credit, Obermeyer). Cada etiqueta `true` es una afirmación de un auditor publicado, citada textualmente; donde ningún auditor dijo nada es `null`, nunca `false`. Lo que sigue siendo de la autora: traducir su afirmación a FRAMING/HISTORICAL/SELECTION y el uso declarado en `contexto` (revisión del director pendiente).

Límites: no hay etiquetas negativas ni casos fuera de cobertura (ningún auditor los publicó), así que no se puede medir falsos positivos (regla 4 de `../README.md`); con 5 casos y muchos `null` las cifras son solo exploratorias. Obermeyer usa el conjunto SINTÉTICO publicado por los autores. `etiqueta_privacidad_metadatos` solo existe para COMPAS (Fabris); el arnés de la Capa 1 la ignora.

Nota de procedimiento: se hizo una corrida de humo de `reglas` (sin LLM) para comprobar que los casos cargan; se vio el resultado y se borró; no se cambió ninguna regla por ello.
