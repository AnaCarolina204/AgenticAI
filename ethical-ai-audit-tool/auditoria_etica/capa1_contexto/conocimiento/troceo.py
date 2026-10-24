"""Troceo de las normativas y síntesis de `base_de_conocimiento/` en pasajes citables.

Cada pasaje (`NormChunk`) lleva un `chunk_id` estable y una cláusula legible
(ej. "ANEXO III, pto. 5(b)"), para que una decisión del agente pueda citar
EXACTAMENTE de dónde sale. Los ids no dependen del orden de indexación.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent.parent.parent / "base_de_conocimiento"
CLEAN_TEXT_DIR = KNOWLEDGE_DIR / "normativas" / "texto_limpio"

MAX_WORDS = 300
MIN_WORDS = 25  # descarta restos de índice/portada que no aportan contenido citable

# standard -> (archivo, tipo de troceo)
PRIMARY_SOURCES: dict[str, tuple[str, str]] = {
    "EU_AI_ACT": ("ReglamentoIAUE.md", "ai_act"),
    "NIST_AI_RMF": ("NIST.AI.100-1.md", "numbered"),
    "IEEE_7000": ("7000-2021.md", "numbered"),
    "ISO_24027": ("ISO-IEC-TR-24027-2021.md", "numbered"),
    # Documento ACADÉMICO (revisión de literatura), no una norma: se rotula como tal ante el LLM.
    "HOYOS_2025": ("HOYOS_2025.md", "academic"),
}
# Nº máximo de cláusula de nivel superior por norma (IEEE 7000: 1-11; NIST AI RMF: 1-6; ISO 24027: 1-8).
_MAX_TOP_CLAUSE = {"NIST_AI_RMF": 6, "IEEE_7000": 11, "ISO_24027": 8, "HOYOS_2025": 4}
SYNTHESIS_SOURCES: dict[str, str] = {
    "IEEE_7000": "IEEE_7000_2021.md",
    "ISO_24027": "ISO_24027_Sintesis.md",
}


@dataclass(frozen=True)
class NormChunk:
    chunk_id: str
    standard: str
    kind: str  # "primary" (texto de la norma) | "synthesis" (síntesis propia, con etiquetas de procedencia)
    source: str
    clause: str
    text: str

    @property
    def citation(self) -> str:
        return f"{self.standard} | {self.clause}"


def _strip_front_matter(text: str) -> str:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[end + 4 :]
    return text


def _slug(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9]+", "-", value).strip("-")
    return value[:48] or "x"


def _split_long(blocks: list[str], max_words: int = MAX_WORDS) -> list[str]:
    """Agrupa bloques (párrafos) en trozos de hasta `max_words`; un bloque enorme se parte por frases."""
    pieces: list[str] = []
    current: list[str] = []
    count = 0
    for block in blocks:
        for part in _sentences(block, max_words):
            words = len(part.split())
            if current and count + words > max_words:
                pieces.append("\n\n".join(current))
                current, count = [], 0
            current.append(part)
            count += words
    if current:
        pieces.append("\n\n".join(current))
    return pieces


def _sentences(block: str, max_words: int) -> list[str]:
    if len(block.split()) <= max_words:
        return [block]
    out: list[str] = []
    buf: list[str] = []
    for sentence in re.split(r"(?<=[.;:])\s+", block):
        buf.append(sentence)
        if len(" ".join(buf).split()) >= max_words:
            out.append(" ".join(buf))
            buf = []
    if buf:
        out.append(" ".join(buf))
    return out


MIN_WORDS_ANNEX_POINT = 5  # los apartados del Anexo III pueden ser muy cortos y son citables por sí solos


def _emit(
    chunks: list[NormChunk], standard: str, kind: str, source: str, base_id: str, clause: str, blocks: list[str],
    min_words: int = MIN_WORDS,
) -> None:
    pieces = _split_long([b for b in blocks if b.strip()])
    for index, piece in enumerate(pieces, start=1):
        if len(piece.split()) < min_words:
            continue
        suffix = "" if len(pieces) == 1 else f"-p{index}"
        label = clause if len(pieces) == 1 else f"{clause} (parte {index}/{len(pieces)})"
        chunks.append(NormChunk(f"{base_id}{suffix}", standard, kind, source, label, piece))


def chunk_synthesis(path: Path, standard: str) -> list[NormChunk]:
    """Una síntesis se trocea por encabezados `##` / `###`, conservando sus etiquetas de procedencia."""
    body = _strip_front_matter(path.read_text(encoding="utf-8"))
    chunks: list[NormChunk] = []
    heading = "Introducción"
    blocks: list[str] = []
    counter = 0

    def flush() -> None:
        nonlocal blocks, counter
        if blocks:
            counter += 1
            _emit(chunks, standard, "synthesis", path.name, f"{standard}-SYN-{counter:02d}-{_slug(heading)}", heading, blocks)
        blocks = []

    for paragraph in re.split(r"\n\s*\n", body):
        first = paragraph.lstrip().split("\n", 1)[0]
        if re.match(r"^#{2,3} ", first):
            flush()
            heading = re.sub(r"^#{2,3} ", "", first).strip()
            rest = paragraph.lstrip().split("\n", 1)[1] if "\n" in paragraph.lstrip() else ""
            if rest.strip():
                blocks.append(rest)
        else:
            blocks.append(paragraph.strip())
    flush()
    return chunks


_ARTICLE = re.compile(r"^### Artículo (\d+[a-z]?): (.+)$")
_ANNEX = re.compile(r"^## ANEXO ([IVX]+): (.+)$")
_CHAPTER = re.compile(r"^## (CAPÍTULO|SECCIÓN) .+$")
_RECITAL = re.compile(r"^\((\d{1,3})\) ")
_ANNEX_POINT = re.compile(r"^(\d{1,2})\. ")
_ANNEX_SUBPOINT = re.compile(r"^([a-z])\) ")


def chunk_ai_act(path: Path) -> list[NormChunk]:
    """Reglamento (UE) 2024/1689: considerandos, artículos y anexos; el Anexo III se trocea por punto/apartado."""
    body = _strip_front_matter(path.read_text(encoding="utf-8"))
    chunks: list[NormChunk] = []
    source = path.name
    kind = "recital"
    base_id, clause = "", ""
    blocks: list[str] = []
    annex = ""
    annex_point = ""
    recital_num = 0
    recital_blocks: list[str] = []

    def flush_recital() -> None:
        nonlocal recital_blocks
        if recital_blocks:
            _emit(chunks, "EU_AI_ACT", "primary", source, f"AIACT-REC-{recital_num}", f"Considerando {recital_num}", ["\n\n".join(recital_blocks)])
        recital_blocks = []

    def flush() -> None:
        nonlocal blocks
        if blocks and kind in ("article", "annex"):
            is_annex_point = kind == "annex" and annex == "III" and bool(annex_point)
            _emit(
                chunks, "EU_AI_ACT", "primary", source, base_id, clause, blocks,
                min_words=MIN_WORDS_ANNEX_POINT if is_annex_point else MIN_WORDS,
            )
        blocks = []

    for paragraph in re.split(r"\n\s*\n", body):
        text = paragraph.strip()
        if not text:
            continue
        if (m := _ARTICLE.match(text)):
            flush()
            kind, base_id, clause, annex, annex_point = "article", f"AIACT-ART-{m.group(1)}", f"Artículo {m.group(1)}: {m.group(2)}", "", ""
            continue
        if (m := _ANNEX.match(text)):
            flush()
            annex, annex_point = m.group(1), ""
            kind, base_id, clause = "annex", f"AIACT-ANNEX-{annex}", f"ANEXO {annex}: {m.group(2)}"
            continue
        if _CHAPTER.match(text):
            flush()
            kind = "chapter"
            continue
        if kind == "recital":
            m = _RECITAL.match(text)
            # Los considerandos son correlativos: un "(14)" fuera de secuencia es un elemento de lista interno.
            if m and int(m.group(1)) == recital_num + 1:
                flush_recital()
                recital_num = int(m.group(1))
            recital_blocks.append(text)
            continue
        if kind == "annex" and annex == "III":
            if (m := _ANNEX_POINT.match(text)):
                flush()
                annex_point = m.group(1)
                base_id, clause = f"AIACT-ANNEX-III-{annex_point}", f"ANEXO III, pto. {annex_point}"
                blocks = [text]
                continue
            if (m := _ANNEX_SUBPOINT.match(text)) and annex_point:
                flush()
                letter = m.group(1)
                base_id, clause = f"AIACT-ANNEX-III-{annex_point}{letter}", f"ANEXO III, pto. {annex_point}({letter})"
                blocks = [text]
                continue
        blocks.append(text)
    flush()
    flush_recital()
    return chunks


_NUMBERED_CLAUSE = re.compile(r"^((?:Annex|Appendix)\s+[A-Z]\b|\d{1,2}(?:\.\d{1,2}){0,3}(?=\.?\s+[A-Z]))")


def chunk_numbered(
    path: Path, standard: str, skip_preamble: bool = False, max_top: int = 12, kind: str = "primary",
    title_in_label: bool = False,
) -> list[NormChunk]:
    """Documentos con secciones numeradas (NIST, IEEE, ISO, tesis): agrupa párrafos bajo la última sección vista.
    `title_in_label` añade el comienzo del encabezado a la etiqueta (útil cuando las secciones solo se distinguen por título)."""
    body = _strip_front_matter(path.read_text(encoding="utf-8"))
    chunks: list[NormChunk] = []
    clause = "Preámbulo"
    heading = ""
    blocks: list[str] = []
    counter = 0

    def flush() -> None:
        nonlocal blocks, counter
        if blocks and not (skip_preamble and clause == "Preámbulo"):
            counter += 1
            label = f"sección {clause}{(': ' + heading) if heading else ''}" if title_in_label else f"cláusula {clause}"
            _emit(chunks, standard, kind, path.name, f"{standard}-{counter:03d}-{_slug(clause + ' ' + heading)}", label, blocks)
        blocks = []

    for paragraph in re.split(r"\n\s*\n", body):
        text = paragraph.strip()
        if not text:
            continue
        m = _NUMBERED_CLAUSE.match(text)
        if m and m.group(1) != clause:
            label = m.group(1)
            is_annex = label.startswith(("Annex", "Appendix"))
            # Evita falsos positivos (números de lista, de página): el nº de cláusula de nivel superior está acotado.
            if is_annex or (len(text.split()) > 3 and int(label.split(".")[0]) <= max_top):
                flush()
                clause = label
                if title_in_label:
                    # El encabezado termina donde empieza la primera oración del cuerpo (palabra con mayúscula).
                    first = re.split(r"(?<=[A-Za-zá-ú0-9\)])\s+(?=[A-ZÁÉÍÓÚ][a-zá-ú])", text[len(m.group(0)):].lstrip(". "), maxsplit=1)[0]
                    heading = first[:70].rsplit(" ", 1)[0] if len(first) > 70 else first
        blocks.append(text)
    flush()
    return chunks


def load_all_chunks(knowledge_dir: Path = KNOWLEDGE_DIR) -> list[NormChunk]:
    """Todos los pasajes disponibles; ignora en silencio las fuentes que no estén en disco."""
    clean_dir = knowledge_dir / "normativas" / "texto_limpio"
    chunks: list[NormChunk] = []
    for standard, (filename, mode) in PRIMARY_SOURCES.items():
        path = clean_dir / filename
        if not path.exists():
            continue
        if mode == "ai_act":
            chunks += chunk_ai_act(path)
        else:
            chunks += chunk_numbered(
                path, standard, skip_preamble=(standard == "IEEE_7000"), max_top=_MAX_TOP_CLAUSE[standard],
                kind="academic" if mode == "academic" else "primary", title_in_label=(mode == "academic"),
            )
    for standard, filename in SYNTHESIS_SOURCES.items():
        path = knowledge_dir / filename
        if path.exists():
            chunks += chunk_synthesis(path, standard)
    return chunks
