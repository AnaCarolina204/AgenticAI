"""Grounding normativo: recupera los pasajes de las normativas sobre los que el agente puede decidir.

Cuatro facetas, cada una contra la norma que la gobierna (la consulta va en el idioma de la norma):
  1. clasificación de riesgo del dominio  -> Reglamento (UE) 2024/1689 (Anexo III)
  2. encuadre Y* vs Y / tipos de sesgo   -> ISO/IEC TR 24027
  3. valores -> requisitos -> trazabilidad -> IEEE 7000-2021
  4. gestión de riesgo (Map/Measure)      -> NIST AI RMF 1.0

Además resuelve el piso de riesgo con los pasajes EXACTOS del Anexo III que cita la base de
conocimiento (`norm_chunk_ids`): si existen en el corpus, el piso está respaldado por texto
normativo y se cita; si no, se marca como no verificado.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .conocimiento.troceo import NormChunk
import logging

from .conocimiento.recuperador import RetrievedChunk, Retriever, fallback_retriever, get_chunk
from .base_de_dominios import get_domain_entry
from ..esquemas.contexto import ProblemContextInput

logger = logging.getLogger(__name__)

EXCERPT_CHARS = 280


@dataclass
class GroundingBundle:
    backend: str = "none"
    passages: dict[str, RetrievedChunk] = field(default_factory=dict)  # recuperados (unión de facetas)
    risk_evidence: list[NormChunk] = field(default_factory=list)  # Anexo III exacto del dominio
    facets: dict[str, list[str]] = field(default_factory=dict)

    @property
    def citable_ids(self) -> set[str]:
        return set(self.passages) | {c.chunk_id for c in self.risk_evidence}

    def resolve(self, chunk_id: str) -> Optional[NormChunk]:
        if chunk_id in self.passages:
            return self.passages[chunk_id].chunk
        return next((c for c in self.risk_evidence if c.chunk_id == chunk_id), None)

    def all_chunks(self) -> list[NormChunk]:
        seen: dict[str, NormChunk] = {c.chunk_id: c for c in self.risk_evidence}
        for chunk_id, hit in self.passages.items():
            seen.setdefault(chunk_id, hit.chunk)
        return list(seen.values())


def excerpt(text: str, limit: int = EXCERPT_CHARS) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1].rstrip() + "…"


def _facet_queries(inputs: ProblemContextInput) -> list[tuple[str, str, list[str], int]]:
    entry = get_domain_entry(inputs.application_domain)
    objective = f"{inputs.intended_objective} {inputs.target_description}".strip()
    return [
        ("risk_classification",
         f"sistemas de IA de alto riesgo Anexo III {entry['label']} {objective}", ["EU_AI_ACT"], 4),
        ("framing_bias",
         f"framing bias target variable proxy measurement construct validity historical decision label "
         f"{objective} sesgo de encuadre", ["ISO_24027"], 4),
        ("value_traceability",
         f"ethical value requirements traceability measurement target acceptance criteria stakeholders "
         f"fairness discrimination {inputs.intended_objective}", ["IEEE_7000"], 4),
        ("risk_management",
         f"map context risks harms impacts bias fairness {entry['label']}", ["NIST_AI_RMF"], 3),
        ("ethical_data_management",
         f"criterios éticos gestión de datos sesgos explicabilidad privacidad gobernanza riesgos {objective}", ["HOYOS_2025"], 2),
    ]


def build_grounding(inputs: ProblemContextInput, retriever: Optional[Retriever]) -> GroundingBundle:
    """Reúne la evidencia normativa. Sin normativas en disco devuelve un bundle vacío (no lanza)."""
    bundle = GroundingBundle()
    entry = get_domain_entry(inputs.application_domain)
    bundle.risk_evidence = [c for c in (get_chunk(i) for i in entry["norm_chunk_ids"]) if c is not None]

    if retriever is None:
        return bundle

    try:
        _retrieve_all(inputs, retriever, bundle)
    except Exception:  # noqa: BLE001 - p. ej. cuota/clave de embeddings: degradar al respaldo local
        logger.warning("Recuperación con %s falló; se usa el respaldo TF-IDF.", retriever.backend, exc_info=True)
        backup = fallback_retriever()
        bundle.passages.clear()
        bundle.facets.clear()
        if backup is not None:
            _retrieve_all(inputs, backup, bundle)
    return bundle


def _retrieve_all(inputs: ProblemContextInput, retriever: Retriever, bundle: GroundingBundle) -> None:
    bundle.backend = retriever.backend
    for facet, query, standards, k in _facet_queries(inputs):
        hits = retriever.retrieve(query, k=k, standards=standards)
        bundle.facets[facet] = [h.chunk.chunk_id for h in hits]
        for hit in hits:
            bundle.passages.setdefault(hit.chunk.chunk_id, hit)


def render_passages(bundle: GroundingBundle) -> str:
    """Pasajes para el prompt. Los de síntesis se rotulan: solo el texto con etiqueta [ISO-V]/[IEEE §] es norma."""
    blocks = []
    for chunk in bundle.all_chunks():
        provenance = {
            "primary": "NORMA (texto de la norma)",
            "academic": "DOCUMENTO ACADÉMICO (revisión de literatura: respalda criterios, NO es norma)",
        }.get(chunk.kind, "SÍNTESIS PROPIA (solo lo etiquetado [ISO-V]/[IEEE §x] es norma; [LIT]/[MAPEO] NO lo es)")
        blocks.append(f"[{chunk.chunk_id}] {chunk.standard} | {chunk.clause} | {provenance}\n{chunk.text}")
    return "\n\n".join(blocks) if blocks else "(sin pasajes recuperados)"
