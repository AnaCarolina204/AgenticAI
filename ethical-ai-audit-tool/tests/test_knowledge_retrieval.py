"""Tests del troceo y la recuperación de normativas, con archivos sintéticos (sin depender de las normas reales)."""
from __future__ import annotations

from ethical_audit.knowledge.chunking import chunk_ai_act, chunk_numbered, chunk_synthesis
from ethical_audit.knowledge.retriever import TfidfRetriever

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
