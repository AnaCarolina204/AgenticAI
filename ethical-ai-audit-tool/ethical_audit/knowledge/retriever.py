"""Recuperación de pasajes normativos: ChromaDB (embeddings Gemini) con respaldo TF-IDF local.

- `ChromaRetriever`: búsqueda semántica multilingüe (el corpus mezcla español e inglés). Se usa
  cuando hay `GOOGLE_API_KEY`. La colección se persiste en `base_de_conocimiento/.chroma/` y se
  reconstruye sola si cambian los archivos fuente (huella en los metadatos de la colección).
- `TfidfRetriever`: léxico, determinista y 100% local (scikit-learn). Es el respaldo sin clave o
  si Chroma/Gemini fallan; nunca rompe la auditoría.

Ambos exponen la misma interfaz y devuelven `RetrievedChunk` con el pasaje y su puntuación.
"""
from __future__ import annotations

import functools
import hashlib
import logging
import os
import re
import time
from dataclasses import dataclass
from typing import Optional, Protocol, Sequence

from ..llm.client import is_llm_available
from .chunking import KNOWLEDGE_DIR, NormChunk, load_all_chunks

logger = logging.getLogger(__name__)

CHROMA_DIR = KNOWLEDGE_DIR / ".chroma"
EMBEDDING_MODEL = "models/gemini-embedding-001"
# Nivel gratuito de Gemini: 100 textos de embedding por minuto. Se pacea por debajo de ese tope.
_EMBED_BATCH = 90
_EMBED_PAUSE_SECONDS = 62
_EMBED_MAX_RETRIES = 5


class IndexNotReady(RuntimeError):
    """El índice de Chroma no está construido (o está desactualizado): ejecutar `build_index`."""


@dataclass(frozen=True)
class RetrievedChunk:
    chunk: NormChunk
    score: float  # mayor = más relevante (similitud coseno)


class Retriever(Protocol):
    backend: str

    def retrieve(self, query: str, k: int = 4, standards: Optional[Sequence[str]] = None) -> list[RetrievedChunk]: ...


@functools.lru_cache(maxsize=1)
def corpus() -> dict[str, NormChunk]:
    """Todos los pasajes indexables, por `chunk_id` (permite resolver una cita exacta sin búsqueda)."""
    return {c.chunk_id: c for c in load_all_chunks()}


def get_chunk(chunk_id: str) -> Optional[NormChunk]:
    return corpus().get(chunk_id)


def _fingerprint(chunks: Sequence[NormChunk]) -> str:
    digest = hashlib.sha256()
    for chunk in sorted(chunks, key=lambda c: c.chunk_id):
        digest.update(chunk.chunk_id.encode())
        digest.update(hashlib.sha256(chunk.text.encode()).digest())
    return digest.hexdigest()[:16]


class TfidfRetriever:
    backend = "tfidf"

    def __init__(self, chunks: Sequence[NormChunk]):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self._chunks = list(chunks)
        self._vectorizer = TfidfVectorizer(
            strip_accents="unicode", lowercase=True, sublinear_tf=True, ngram_range=(1, 2), min_df=1
        )
        self._matrix = self._vectorizer.fit_transform(f"{c.clause} {c.text}" for c in self._chunks)

    def retrieve(self, query: str, k: int = 4, standards: Optional[Sequence[str]] = None) -> list[RetrievedChunk]:
        from sklearn.metrics.pairwise import linear_kernel

        scores = linear_kernel(self._vectorizer.transform([query]), self._matrix).ravel()
        ranked = sorted(range(len(self._chunks)), key=lambda i: (-scores[i], self._chunks[i].chunk_id))
        out: list[RetrievedChunk] = []
        for i in ranked:
            chunk = self._chunks[i]
            if standards and chunk.standard not in standards:
                continue
            if scores[i] <= 0:
                break
            out.append(RetrievedChunk(chunk, float(scores[i])))
            if len(out) == k:
                break
        return out


class ChromaRetriever:
    backend = "chroma+gemini"

    def __init__(self, chunks: Sequence[NormChunk], build: bool = False):
        """`build=False` (uso en auditorías): exige un índice completo y NO llama a la API de embeddings
        para indexar (solo para la consulta). `build=True` (comando `build_index`): lo construye/reanuda."""
        import chromadb
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        self._by_id = {c.chunk_id: c for c in chunks}
        self._chunks = list(chunks)
        self._embeddings = GoogleGenerativeAIEmbeddings(model=EMBEDDING_MODEL)
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        # El nombre incluye modelo y huella: cambiar de modelo o de fuentes nunca mezcla vectores.
        self._name = f"norms_{EMBEDDING_MODEL.split('/')[-1].replace('-', '_')}_{_fingerprint(chunks)}"
        self._collection = self._client.get_or_create_collection(self._name, metadata={"hnsw:space": "cosine"})
        if self._collection.count() < len(self._chunks):
            if not build:
                raise IndexNotReady(
                    f"Índice incompleto ({self._collection.count()}/{len(self._chunks)} pasajes). "
                    "Ejecuta: python -m ethical_audit.knowledge.build_index"
                )
            self._build()
        if build:
            for stale in {c.name for c in self._client.list_collections()} - {self._name}:
                if stale.startswith("norms_"):
                    self._client.delete_collection(stale)

    def _embed_with_retry(self, texts: list[str]) -> list[list[float]]:
        for attempt in range(1, _EMBED_MAX_RETRIES + 1):
            try:
                return self._embeddings.embed_documents(texts)
            except Exception as exc:  # noqa: BLE001
                if "RESOURCE_EXHAUSTED" not in str(exc) or attempt == _EMBED_MAX_RETRIES:
                    raise
                match = re.search(r"retry in ([\d.]+)s", str(exc))
                wait = float(match.group(1)) + 2 if match else _EMBED_PAUSE_SECONDS
                logger.info("Cuota de embeddings agotada; reintento en %.0fs (intento %d).", wait, attempt)
                time.sleep(wait)
        raise RuntimeError("unreachable")

    def _build(self) -> None:
        """Indexación reanudable: omite los pasajes ya presentes y pacea las llamadas a la API."""
        present = set(self._collection.get(include=[])["ids"])
        pending = [c for c in self._chunks if c.chunk_id not in present]
        logger.info("Indexando %d pasajes pendientes (de %d).", len(pending), len(self._chunks))
        for start in range(0, len(pending), _EMBED_BATCH):
            batch = pending[start : start + _EMBED_BATCH]
            vectors = self._embed_with_retry([f"{c.clause}\n{c.text}" for c in batch])
            self._collection.upsert(
                ids=[c.chunk_id for c in batch],
                embeddings=vectors,
                documents=[c.text for c in batch],
                metadatas=[{"standard": c.standard, "kind": c.kind, "clause": c.clause} for c in batch],
            )
            logger.info("  indexados %d/%d", min(start + _EMBED_BATCH, len(pending)), len(pending))
            if start + _EMBED_BATCH < len(pending):
                time.sleep(_EMBED_PAUSE_SECONDS)

    def retrieve(self, query: str, k: int = 4, standards: Optional[Sequence[str]] = None) -> list[RetrievedChunk]:
        where = {"standard": {"$in": list(standards)}} if standards else None
        result = self._collection.query(
            query_embeddings=[self._embeddings.embed_query(query)], n_results=k, where=where
        )
        out: list[RetrievedChunk] = []
        for chunk_id, distance in zip(result["ids"][0], result["distances"][0]):
            chunk = self._by_id.get(chunk_id)
            if chunk is not None:
                out.append(RetrievedChunk(chunk, 1.0 - float(distance)))
        return out


@functools.lru_cache(maxsize=1)
def _tfidf() -> Optional[TfidfRetriever]:
    chunks = list(corpus().values())
    return TfidfRetriever(chunks) if chunks else None


@functools.lru_cache(maxsize=1)
def _chroma() -> Optional[ChromaRetriever]:
    chunks = list(corpus().values())
    if not chunks or not is_llm_available():
        return None
    try:
        return ChromaRetriever(chunks)
    except IndexNotReady as exc:
        logger.warning("%s Se usa el respaldo TF-IDF local.", exc)
        return None
    except Exception:  # noqa: BLE001 - degradar al respaldo local, nunca romper la auditoría
        logger.warning("ChromaRetriever no disponible, se usa TF-IDF local.", exc_info=True)
        return None


def fallback_retriever() -> Optional[Retriever]:
    """Respaldo local (TF-IDF) para cuando falle la consulta a Chroma/Gemini en pleno análisis."""
    return _tfidf()


def get_retriever() -> Optional[Retriever]:
    """Chroma+Gemini si es posible; si no, TF-IDF local; `None` si no hay normativas en disco.

    `NORMS_RETRIEVER=tfidf` fuerza el respaldo local (útil sin red, en CI o mientras se reindexa)."""
    if os.getenv("NORMS_RETRIEVER", "auto").strip().lower() == "tfidf":
        return _tfidf()
    return _chroma() or _tfidf()
