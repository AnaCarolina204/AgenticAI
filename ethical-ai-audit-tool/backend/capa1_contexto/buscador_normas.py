"""Punto de entrada único para buscar en las normas. No contiene lógica propia: reexporta, con nombres que dicen para qué sirve cada una, las
dos bases de conocimiento que conviven en la Capa 1 (son distintas, con troceo distinto; ver `documentacion/diseno_tecnico.md`, sección 5/6).

- **Base de las reglas (844 pasajes):** corpus, recuperador (Chroma con respaldo TF-IDF) y búsqueda de un pasaje por identificador.
  La usan el piso determinista, la línea base y la propuesta de variable objetivo.
- **Base del agente con modelo (2 225 fragmentos):** índice vectorial y consulta por nivel de la jerarquía (ley, estándar, académico).
  La usa el agente de la Capa 1 con Gemini.

Unificarlas en un solo índice queda como trabajo futuro: reconstruir el índice del agente cuesta días de cuota.
"""
from __future__ import annotations

from .agente_capa1 import abrir_vector_store as abrir_indice_del_agente
from .agente_capa1 import consultar_base_conocimiento as consultar_indice_del_agente
from .conocimiento.recuperador import corpus as corpus_de_reglas
from .conocimiento.recuperador import fallback_retriever as buscador_local_de_reglas
from .conocimiento.recuperador import get_chunk as pasaje_por_id
from .conocimiento.recuperador import get_retriever as buscador_de_reglas

__all__ = [
    "abrir_indice_del_agente", "consultar_indice_del_agente",
    "corpus_de_reglas", "buscador_de_reglas", "buscador_local_de_reglas", "pasaje_por_id",
]
