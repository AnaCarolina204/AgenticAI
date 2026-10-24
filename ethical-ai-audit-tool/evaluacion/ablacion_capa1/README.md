# Ablación de la Capa 1 (pendiente de ejecutar)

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

Necesita cuota de Gemini (el nivel gratuito permite 20 generaciones al día) y que el servicio responda. Las reglas para que esto cuente como evidencia (etiquetas fijadas antes de ejecutar, casos independientes de quien construyó los detectores) están en [`../README.md`](../README.md). Los resultados se escriben en `evaluacion/resultados/<fecha>/`; aquí se resume la comparación cuando esté hecha.
