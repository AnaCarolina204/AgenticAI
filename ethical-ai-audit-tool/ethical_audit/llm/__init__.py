"""Cliente del LLM (Google Gemini) usado por el agente de contexto.

Es OPCIONAL: sin `GOOGLE_API_KEY` el agente de contexto sigue funcionando con su análisis
determinista (piso de riesgo respaldado por las normativas y antipatrones por vocabulario);
el LLM solo añade el juicio semántico sobre Y* vs Y, y su respuesta se rechaza si no cita
pasajes de las normativas recuperadas.
"""
