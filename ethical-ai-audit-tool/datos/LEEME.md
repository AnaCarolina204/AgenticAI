# Carpeta `datos/`

| Carpeta | Qué hay | ¿Va a GitHub? |
|---|---|---|
| `conjuntos/` | Datasets de la evaluación y sus declaraciones (`*.context.json`): COMPAS, Adult, Berkeley 1973 y credit_scoring. **No se mueve**: la evaluación, las pruebas y la interfaz apuntan a estas rutas. | credit_scoring sí; COMPAS, Adult y Berkeley no (se regeneran con `utilidades/`) |
| `conjuntos/casos_de_prueba/` | Cinco casos sintéticos de desarrollo (`datos.csv` + `contexto.json`), usados por la evaluación y las pruebas. | sí |
| `pruebas_manuales/` | Guía y archivos para probar el programa a mano: casos sintéticos con nombre propio, entradas malas y qué debería salir. Empieza por `pruebas_manuales/LEEME.md`. | sí |
| `normas/` | Base de conocimiento de la Capa 1 (normas y textos). Las fuentes con derechos de autor (IEEE 7000, síntesis ISO 24027, tesis de Hoyos) no se suben. | parcial |
| `auditorias_guardadas/` | Auditorías hechas desde la interfaz web. | no (`.gitignore`) |
| `cache_llm/` | Respuestas guardadas del modelo (solo con `AUDIT_LLM_CACHE=on`). | no (`.gitignore`) |

La interfaz web lista los CSV que están directamente en `conjuntos/` y los que se suban con el botón de subir archivo.
