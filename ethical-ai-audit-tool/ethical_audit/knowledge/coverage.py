"""Cobertura de la base de conocimiento: qué normas hay, cuáles faltan y qué limitaciones tienen.

Es lo que el agente declara en cada dictamen (`coverage_audit`) para que quien lo lee sepa en qué se apoyó
la decisión y en qué NO pudo apoyarse. Se calcula del disco en cada ejecución: si una norma se añade o se
quita, el informe lo refleja sin tocar código.
"""
from __future__ import annotations

import re
from typing import Any

from .chunking import CLEAN_TEXT_DIR, PRIMARY_SOURCES
from .retriever import corpus

STANDARD_LABELS = {
    "EU_AI_ACT": "Reglamento (UE) 2024/1689 (EU AI Act)",
    "NIST_AI_RMF": "NIST AI RMF 1.0",
    "IEEE_7000": "IEEE Std 7000-2021",
    "ISO_24027": "ISO/IEC TR 24027:2021",
    "HOYOS_2025": "Trabajo de grado de Hoyos (2025), UNAL (documento académico, no norma)",
}

# Normas que el proyecto aún NO ha incorporado y que un revisor podría esperar. Se declaran para que su
# ausencia sea explícita y no se confunda con "no aplica".
NOT_YET_INDEXED = [
    "GDPR, Art. 22 (decisiones individuales automatizadas y derecho a explicación)",
    "ISO/IEC 42001 (sistema de gestión de IA)",
    "Ley 1581 de 2012 (protección de datos personales, Colombia)",
    "Marco Ético para la Inteligencia Artificial en Colombia",
]


def _source_note(standard: str) -> str:
    """`note:` del front matter del texto limpio (p. ej. 'solo vista previa'), si existe."""
    filename = PRIMARY_SOURCES[standard][0]
    path = CLEAN_TEXT_DIR / filename
    if not path.exists():
        return ""
    head = path.read_text(encoding="utf-8")[:1500]
    match = re.search(r"^note:\s*(.+)$", head, re.M)
    return match.group(1).strip() if match else ""


def coverage_snapshot() -> dict[str, Any]:
    """Normas disponibles en disco (con nº de pasajes y notas) y normas esperadas que faltan."""
    counts: dict[str, dict[str, int]] = {}
    for chunk in corpus().values():
        entry = counts.setdefault(chunk.standard, {"primary": 0, "synthesis": 0, "academic": 0})
        entry[chunk.kind] += 1
    available = [
        {
            "standard": std,
            "label": STANDARD_LABELS.get(std, std),
            "primary_passages": c["primary"] + c["academic"],  # texto original del documento (norma o tesis)
            "synthesis_passages": c["synthesis"],
            "document_type": "academic" if c["academic"] else "norm",
            "note": _source_note(std) if std in PRIMARY_SOURCES else "",
        }
        for std, c in sorted(counts.items())
    ]
    missing = [
        {"standard": std, "label": STANDARD_LABELS.get(std, std)}
        for std in PRIMARY_SOURCES
        if counts.get(std, {}).get("primary", 0) + counts.get(std, {}).get("academic", 0) == 0
    ]
    return {"available": available, "missing_from_disk": missing, "not_yet_indexed": list(NOT_YET_INDEXED)}
