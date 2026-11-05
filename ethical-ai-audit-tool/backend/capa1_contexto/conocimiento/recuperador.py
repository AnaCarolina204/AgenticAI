"""Recuperación de pasajes normativos: ChromaDB (embeddings Gemini) con respaldo TF-IDF local.

- `ChromaRetriever`: búsqueda semántica multilingüe (el corpus mezcla español e inglés). Se usa
  cuando hay `GOOGLE_API_KEY`. La colección se persiste en `normas/.chroma/` y se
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

from ...nucleo.llm.cliente import is_llm_available
from .troceo import KNOWLEDGE_DIR, NormChunk, load_all_chunks
from ...nucleo.configuracion import recuperador_forzado_tfidf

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


def _embedding_text(chunk: NormChunk) -> str:
    return f"{chunk.clause}\n{chunk.text}"


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


class ChromaRetriever:
    backend = "chroma+gemini"

    def __init__(self, chunks: Sequence[NormChunk], build: bool = False):
        """`build=False` (uso en auditorías): exige un índice completo y actualizado y NO llama a la API de
        embeddings para indexar (solo para la consulta). `build=True` (comando `build_index`): lo construye o
        reanuda. Cada pasaje guarda la huella de su texto: solo se reindexa lo nuevo o modificado, de modo que
        añadir una norma o corregir un pasaje no obliga a rehacer los embeddings (que consumen cuota)."""
        import chromadb
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        self._by_id = {c.chunk_id: c for c in chunks}
        self._chunks = list(chunks)
        self._embeddings = GoogleGenerativeAIEmbeddings(model=EMBEDDING_MODEL)
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        # Nombre estable por modelo: cambiar de modelo nunca mezcla vectores de distintos espacios.
        self._name = f"norms_{EMBEDDING_MODEL.split('/')[-1].replace('-', '_')}"
        self._collection = self._client.get_or_create_collection(self._name, metadata={"hnsw:space": "cosine"})

        pending, stale = self._diff()
        if pending or stale:
            if not build:
                raise IndexNotReady(
                    f"Índice incompleto o desactualizado ({len(pending)} pasajes por indexar, {len(stale)} obsoletos). "
                    "Ejecuta: python -m backend.capa1_contexto.conocimiento.construir_indice"
                )
            pending = self._migrate_legacy(pending)
            self._build(pending)
            if stale:
                self._collection.delete(ids=stale)

    def _diff(self) -> tuple[list[NormChunk], list[str]]:
        """Pasajes por indexar (nuevos o con texto distinto) e ids obsoletos (ya no están en el corpus)."""
        stored = self._collection.get(include=["metadatas"])
        hashes = {i: (m or {}).get("hash") for i, m in zip(stored["ids"], stored["metadatas"])}
        pending = [c for c in self._chunks if hashes.get(c.chunk_id) != _text_hash(_embedding_text(c))]
        stale = [i for i in hashes if i not in self._by_id]
        return pending, stale

    def _migrate_legacy(self, pending: list[NormChunk]) -> list[NormChunk]:
        """Reaprovecha los embeddings del esquema anterior (colección con huella global en el nombre)."""
        legacy = [c.name for c in self._client.list_collections() if c.name.startswith(self._name + "_")]
        if not legacy:
            return pending
        wanted = {c.chunk_id: _text_hash(_embedding_text(c)) for c in pending}
        reused: set[str] = set()
        for name in legacy:
            old = self._client.get_collection(name).get(include=["embeddings", "documents", "metadatas"])
            ids, vectors, metas = [], [], []
            for i, vec, doc, meta in zip(old["ids"], old["embeddings"], old["documents"], old["metadatas"]):
                text_hash = _text_hash(f"{(meta or {}).get('clause', '')}\n{doc}")
                if i in wanted and wanted[i] == text_hash and i not in reused:
                    ids.append(i)
                    vectors.append([float(x) for x in vec])
                    metas.append({**(meta or {}), "hash": text_hash})
                    reused.add(i)
            if ids:
                self._collection.upsert(ids=ids, embeddings=vectors, metadatas=metas,
                                        documents=[self._by_id[i].text for i in ids])
            self._client.delete_collection(name)
        logger.info("Reutilizados %d embeddings del índice anterior.", len(reused))
        return [c for c in pending if c.chunk_id not in reused]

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

    def _build(self, pending: list[NormChunk]) -> None:
        """Indexación reanudable: solo lo pendiente, paceando las llamadas a la API."""
        logger.info("Indexando %d pasajes pendientes (de %d).", len(pending), len(self._chunks))
        for start in range(0, len(pending), _EMBED_BATCH):
            batch = pending[start : start + _EMBED_BATCH]
            texts = [_embedding_text(c) for c in batch]
            vectors = self._embed_with_retry(texts)
            self._collection.upsert(
                ids=[c.chunk_id for c in batch],
                embeddings=vectors,
                documents=[c.text for c in batch],
                metadatas=[
                    {"standard": c.standard, "kind": c.kind, "clause": c.clause, "hash": _text_hash(t)}
                    for c, t in zip(batch, texts)
                ],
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
    if recuperador_forzado_tfidf():
        return _tfidf()
    return _chroma() or _tfidf()
