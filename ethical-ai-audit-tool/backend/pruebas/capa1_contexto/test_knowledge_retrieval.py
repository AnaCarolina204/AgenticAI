"""Tests del troceo y la recuperación de normativas, con archivos sintéticos (sin depender de las normas reales)."""
from __future__ import annotations

import pytest

from auditoria_etica.capa1_contexto.conocimiento.troceo import chunk_ai_act, chunk_numbered, chunk_synthesis
from auditoria_etica.capa1_contexto.conocimiento.recuperador import TfidfRetriever

AI_ACT = """---
title: x
---

(1) El presente Reglamento tiene por finalidad mejorar el funcionamiento del mercado interior y promover una inteligencia artificial centrada en el ser humano y fiable, garantizando un elevado nivel de protección de la salud, la seguridad y los derechos fundamentales.

(2) segundo considerando con texto suficiente para superar el mínimo de palabras exigido por el troceador de pasajes normativos del proyecto.

## CAPÍTULO I: DISPOSICIONES GENERALES

### Artículo 10: Datos y gobernanza de datos

1. Los sistemas de IA de alto riesgo que utilizan técnicas que implican el entrenamiento de modelos de IA con datos se desarrollarán a partir de conjuntos de datos de entrenamiento, validación y prueba que cumplan los criterios de calidad.

## ANEXO III: Sistemas de IA de alto riesgo

Los sistemas de IA de alto riesgo con arreglo al artículo 6, apartado 2, son los sistemas de IA que formen parte de cualquiera de los ámbitos siguientes en los que se realizan decisiones relevantes.

5. Acceso a servicios privados esenciales y a servicios y prestaciones públicos esenciales y disfrute de estos servicios y prestaciones:

a) Sistemas de IA destinados a ser utilizados por las autoridades públicas para evaluar la admisibilidad de las personas físicas para beneficiarse de servicios y prestaciones esenciales de asistencia pública incluidos los servicios sanitarios

b) Sistemas de IA destinados a ser utilizados para evaluar la solvencia de personas físicas o establecer su calificación crediticia, salvo los sistemas de IA utilizados al objeto de detectar fraudes financieros
"""


def test_ai_act_chunks_have_stable_citable_ids(tmp_path):
    path = tmp_path / "ReglamentoIAUE.md"
    path.write_text(AI_ACT, encoding="utf-8")

    chunks = {c.chunk_id: c for c in chunk_ai_act(path)}

    assert "AIACT-REC-1" in chunks and "AIACT-ART-10" in chunks
    assert chunks["AIACT-ART-10"].clause == "Artículo 10: Datos y gobernanza de datos"
    assert chunks["AIACT-ANNEX-III-5b"].clause == "ANEXO III, pto. 5(b)"
    assert "solvencia" in chunks["AIACT-ANNEX-III-5b"].text
    assert "solvencia" not in chunks["AIACT-ANNEX-III-5a"].text
    assert len({c.chunk_id for c in chunks.values()}) == len(chunks)


def test_recital_out_of_sequence_is_not_split(tmp_path):
    body = AI_ACT.replace("(2) segundo", "(14) elemento de lista que no es un considerando nuevo y que continúa el anterior; segundo")
    path = tmp_path / "ReglamentoIAUE.md"
    path.write_text(body, encoding="utf-8")

    ids = {c.chunk_id for c in chunk_ai_act(path)}

    assert "AIACT-REC-14" not in ids


def test_synthesis_is_chunked_by_heading_and_keeps_provenance_tags(tmp_path):
    path = tmp_path / "ISO_24027_Sintesis.md"
    path.write_text(
        "---\nstandard_id: x\n---\n\n# Título\n\n## 3. Taxonomía\n\n"
        "### 3.1 Sesgo de Encuadre\n\n- **Definición [LIT]:** descalce entre el constructo teórico Y* y la variable registrada Y, "
        "cuando Y representa de forma imprecisa o desigual el objetivo real entre grupos distintos de personas.\n",
        encoding="utf-8",
    )

    chunks = chunk_synthesis(path, "ISO_24027")

    assert len(chunks) == 1
    assert chunks[0].kind == "synthesis" and chunks[0].clause == "3.1 Sesgo de Encuadre"
    assert "[LIT]" in chunks[0].text


def test_numbered_standard_tracks_clause_and_drops_list_numbers(tmp_path):
    path = tmp_path / "7000-2021.md"
    long = " ".join(["palabra"] * 40)
    path.write_text(
        f"9.3 Activities and tasks {long}\n\n42 {long}\n\nAnnex F (informative)\n\nControl over AI systems {long}\n",
        encoding="utf-8",
    )

    clauses = [c.clause for c in chunk_numbered(path, "IEEE_7000", max_top=11)]

    assert clauses[0] == "cláusula 9.3"
    assert "cláusula 42" not in clauses  # un nº de lista fuera de rango no abre cláusula
    assert clauses[-1] == "cláusula Annex F"


def test_tfidf_retriever_finds_the_exact_annex_point_and_filters_by_standard(tmp_path):
    path = tmp_path / "ReglamentoIAUE.md"
    path.write_text(AI_ACT, encoding="utf-8")
    chunks = chunk_ai_act(path)
    other = chunk_synthesis(
        _write(tmp_path / "ISO_24027_Sintesis.md", "## 3. Taxonomía\n\nSesgo de encuadre de la variable objetivo " + "x " * 30),
        "ISO_24027",
    )
    retriever = TfidfRetriever([*chunks, *other])

    hits = retriever.retrieve("evaluar la solvencia crediticia de personas físicas", k=2, standards=["EU_AI_ACT"])

    assert hits[0].chunk.chunk_id == "AIACT-ANNEX-III-5b"
    assert all(h.chunk.standard == "EU_AI_ACT" for h in hits)


def _write(path, content):
    path.write_text(content, encoding="utf-8")
    return path


# --- Apartados cortos del Anexo III ------------------------------------------------------------------

def test_short_annex_iii_points_are_kept_as_citable_passages(tmp_path):
    body = AI_ACT.replace(
        "b) Sistemas de IA destinados a ser utilizados para evaluar la solvencia",
        "c) Sistemas de IA destinados a ser utilizados para el reconocimiento de emociones\n\nb) Sistemas de IA destinados a ser utilizados para evaluar la solvencia",
    )
    path = tmp_path / "ReglamentoIAUE.md"
    path.write_text(body, encoding="utf-8")

    chunks = {c.chunk_id: c for c in chunk_ai_act(path)}

    assert "reconocimiento de emociones" in chunks["AIACT-ANNEX-III-5c"].text  # ~11 palabras: antes se descartaba


# --- Índice incremental de ChromaDB (con embeddings falsos: no gasta cuota) -------------------------------------

class _FakeEmbeddings:
    calls: list[list[str]] = []

    def __init__(self, *args, **kwargs):
        pass

    @staticmethod
    def _vec(text: str) -> list[float]:
        import hashlib

        digest = hashlib.sha256(text.encode()).digest()
        return [b / 255 for b in digest[:8]]

    def embed_documents(self, texts):
        type(self).calls.append(list(texts))
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


@pytest.fixture
def fake_index(tmp_path, monkeypatch):
    import langchain_google_genai

    from auditoria_etica.capa1_contexto.conocimiento import recuperador as retriever

    _FakeEmbeddings.calls = []
    monkeypatch.setattr(langchain_google_genai, "GoogleGenerativeAIEmbeddings", _FakeEmbeddings)
    monkeypatch.setattr(retriever, "CHROMA_DIR", tmp_path / "chroma")
    return retriever


def _chunks(n: int, text_of=lambda i: f"texto del pasaje número {i} " * 5):
    from auditoria_etica.capa1_contexto.conocimiento.troceo import NormChunk

    return [NormChunk(f"X-{i}", "EU_AI_ACT", "primary", "f.md", f"Artículo {i}", text_of(i)) for i in range(n)]


def _embedded_count() -> int:
    return sum(len(batch) for batch in _FakeEmbeddings.calls)


def test_chroma_requires_a_complete_index_and_only_reembeds_what_changed(fake_index):
    IndexNotReady, Chroma = fake_index.IndexNotReady, fake_index.ChromaRetriever
    chunks = _chunks(4)

    with pytest.raises(IndexNotReady):  # sin índice no se indexa durante una auditoría
        Chroma(chunks)
    assert _embedded_count() == 0

    Chroma(chunks, build=True)
    assert _embedded_count() == 4
    Chroma(chunks)  # ya completo: se abre sin llamar a la API para indexar
    assert _embedded_count() == 4

    changed = _chunks(4, lambda i: "texto NUEVO " * 6 if i == 2 else f"texto del pasaje número {i} " * 5)
    with pytest.raises(IndexNotReady):
        Chroma(changed)
    Chroma(changed, build=True)
    assert _embedded_count() == 5  # solo se reembebió el pasaje modificado


def test_chroma_removes_passages_that_left_the_corpus_and_finds_the_right_one(fake_index):
    Chroma = fake_index.ChromaRetriever
    Chroma(_chunks(4), build=True)

    retriever = Chroma(_chunks(3), build=True)

    assert retriever._collection.count() == 3
    hit = retriever.retrieve(f"{_chunks(3)[1].clause}\n{_chunks(3)[1].text}", k=1)[0]
    assert hit.chunk.chunk_id == "X-1"


def test_chroma_reuses_embeddings_from_the_legacy_index_layout(fake_index):
    import chromadb

    from auditoria_etica.capa1_contexto.conocimiento.recuperador import CHROMA_DIR as _unused  # noqa: F401  (se parchea en el fixture)

    chunks = _chunks(3)
    legacy = chromadb.PersistentClient(path=str(fake_index.CHROMA_DIR)).get_or_create_collection(
        "norms_gemini_embedding_001_deadbeef", metadata={"hnsw:space": "cosine"}
    )
    legacy.upsert(
        ids=[c.chunk_id for c in chunks],
        embeddings=[_FakeEmbeddings._vec(f"{c.clause}\n{c.text}") for c in chunks],
        documents=[c.text for c in chunks],
        metadatas=[{"standard": c.standard, "kind": c.kind, "clause": c.clause} for c in chunks],
    )

    fake_index.ChromaRetriever(chunks, build=True)

    assert _embedded_count() == 0  # todo se reaprovechó
    assert "norms_gemini_embedding_001_deadbeef" not in {c.name for c in chromadb.PersistentClient(path=str(fake_index.CHROMA_DIR)).list_collections()}


# --- Fuente académica (trabajo de grado): se rotula como documento académico, no como norma ---------------------

def test_academic_document_is_chunked_with_titled_sections_and_kind_academic(tmp_path):
    from auditoria_etica.capa1_contexto.conocimiento.troceo import chunk_numbered

    path = tmp_path / "HOYOS_2025.md"
    body = " ".join(["detalle"] * 40)
    path.write_text(f"1. Dimensión: detección y mitigación de sesgos Esta dimensión busca {body}\n\n2. Dimensión: Explicabilidad de la IA Esta dimensión {body}\n", encoding="utf-8")

    chunks = chunk_numbered(path, "HOYOS_2025", max_top=4, kind="academic", title_in_label=True)

    assert [c.kind for c in chunks] == ["academic", "academic"]
    assert chunks[0].clause == "sección 1: Dimensión: detección y mitigación de sesgos"
    assert chunks[1].clause == "sección 2: Dimensión: Explicabilidad de la IA"


def test_academic_passages_are_labelled_so_the_llm_cannot_cite_them_as_norm():
    from auditoria_etica.capa1_contexto.fundamentacion import GroundingBundle, render_passages
    from auditoria_etica.capa1_contexto.conocimiento.troceo import NormChunk

    bundle = GroundingBundle(risk_evidence=[
        NormChunk("H-1", "HOYOS_2025", "academic", "h.md", "sección 1", "texto"),
        NormChunk("E-1", "EU_AI_ACT", "primary", "e.md", "Art. 1", "texto"),
    ])

    rendered = render_passages(bundle)

    assert "DOCUMENTO ACADÉMICO (revisión de literatura: respalda criterios, NO es norma)" in rendered
    assert "NORMA (texto de la norma)" in rendered
