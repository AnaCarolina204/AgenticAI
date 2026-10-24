"""Alcance del dictamen: ¿el uso declarado cae dentro de lo que el agente sabe clasificar?

La cobertura se define por las áreas de alto riesgo del Anexo III del Reglamento (UE) 2024/1689, mapeadas a
mano y verificables contra el texto (`knowledge_base.DOMAIN_KNOWLEDGE_BASE`). Todo lo demás queda FUERA DE
COBERTURA: el agente no inventa un riesgo medio, emite un dictamen neutro y escala a revisión humana.

Por qué no se clasifica por recuperación léxica/semántica con un umbral: se calibró con ejemplos y NO separa
bien (casos legítimos puntuaban por debajo de casos sin relación, y crédito caía en el apartado equivocado),
así que un umbral produciría falsos "alto riesgo" y falsos "fuera de alcance". En su lugar, los apartados
del Anexo III más parecidos se adjuntan solo como PISTA para el revisor, nunca como clasificación.
"""
from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from .conocimiento.recuperador import TfidfRetriever, corpus
from .base_de_dominios import resolve_domain
from ..esquemas.contexto import ProblemContextInput

IN_SCOPE = "IN_SCOPE"
OUT_OF_SCOPE = "OUT_OF_SCOPE"
ESCALATION_STATUS = "OUT_OF_SCOPE — Requiere Evaluación Cualitativa Humana"
_ANNEX_POINT = re.compile(r"AIACT-ANNEX-III-\d+[a-z]$")
CANDIDATES = 3


@dataclass
class ScopeDecision:
    status: str
    basis: str  # catalogued_domain | ambiguous_domain | uncatalogued_domain
    domain_key: Optional[str]
    reason: str
    candidate_areas: list[str] = field(default_factory=list)
    suggested_annex_points: list[dict[str, Any]] = field(default_factory=list)


@functools.lru_cache(maxsize=1)
def _annex_index() -> Optional[TfidfRetriever]:
    points = [c for c in corpus().values() if _ANNEX_POINT.match(c.chunk_id)]
    return TfidfRetriever(points) if points else None


def _suggest_annex_points(inputs: ProblemContextInput) -> list[dict[str, Any]]:
    """Apartados del Anexo III léxicamente más parecidos al uso declarado. Solo una pista para el revisor."""
    index = _annex_index()
    if index is None:
        return []
    query = f"{inputs.application_domain} {inputs.intended_objective} {inputs.target_description}"
    return [
        {"chunk_id": h.chunk.chunk_id, "clause": h.chunk.clause, "similarity": round(h.score, 3)}
        for h in index.retrieve(query, k=CANDIDATES)
    ]


def classify_scope(inputs: ProblemContextInput) -> ScopeDecision:
    key, candidates = resolve_domain(inputs.application_domain)
    if key:
        return ScopeDecision(IN_SCOPE, "catalogued_domain", key, f"El uso corresponde al área catalogada «{key}» del Anexo III.")
    if candidates:
        return ScopeDecision(
            OUT_OF_SCOPE, "ambiguous_domain", None,
            f"«{inputs.application_domain}» encaja con más de un área ({', '.join(candidates)}): precisa cuál es el uso principal.",
            candidate_areas=candidates, suggested_annex_points=_suggest_annex_points(inputs),
        )
    return ScopeDecision(
        OUT_OF_SCOPE, "uncatalogued_domain", None,
        f"El uso «{inputs.application_domain}» no corresponde a ninguna de las áreas de alto riesgo del Anexo III que el agente cubre. "
        "Eso no significa que no tenga riesgos: significa que el agente no puede clasificarlo.",
        suggested_annex_points=_suggest_annex_points(inputs),
    )
