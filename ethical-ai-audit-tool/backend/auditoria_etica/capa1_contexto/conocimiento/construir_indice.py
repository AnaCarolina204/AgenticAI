"""Construye (o reanuda) el índice ChromaDB de las normativas.

    python -m auditoria_etica.capa1_contexto.conocimiento.construir_indice

Con el nivel gratuito de Gemini (100 textos de embedding/minuto) la primera vez tarda unos
minutos; es reanudable y el índice queda persistido en `base_de_conocimiento/.chroma/`. Se
reconstruye solo lo que falte cuando cambian los archivos fuente.
"""
from __future__ import annotations

import logging

from ...nucleo.llm.cliente import is_llm_available
from .recuperador import ChromaRetriever, corpus


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if not is_llm_available():
        raise SystemExit("Configura GOOGLE_API_KEY en .env: los embeddings usan Gemini.")
    chunks = list(corpus().values())
    if not chunks:
        raise SystemExit("No hay normativas en base_de_conocimiento/ para indexar.")
    retriever = ChromaRetriever(chunks, build=True)
    print(f"Índice listo: {retriever._collection.count()} pasajes en {retriever._name}.")


if __name__ == "__main__":
    main()
