"""Convierte los PDFs de `datos/base_de_conocimiento/normativas/` en Markdown limpio.

Los originales no se modifican. La salida va a `normativas/texto_limpio/*.md`,
pensada para que un agente (o un índice de búsqueda) lea texto continuo en
vez de ruido de maquetación: encabezados/pies repetidos, números de página,
marcas de agua, puntos guía del índice, guiones de fin de línea y saltos de
línea dentro de un mismo párrafo.

Uso (requiere `pdftotext`, de poppler-utils):
    python backend/herramientas/clean_normativas.py
"""
from __future__ import annotations

import re
import subprocess
import unicodedata
from collections import Counter
from pathlib import Path

NORMATIVAS_DIR = Path(__file__).resolve().parents[2] / "datos" / "base_de_conocimiento" / "normativas"
OUTPUT_DIR = NORMATIVAS_DIR / "texto_limpio"

# Documentos cuyo nombre de archivo es largo: se guardan con un nombre corto y estable.
HOYOS_STEM = "TRABAJO DE GRADO SANTIAGO HOYOS GÓMEZ 2025-1 v2"
OUTPUT_NAMES = {HOYOS_STEM: "HOYOS_2025"}

# Líneas completas que son ruido de maquetación, por documento.
_NOISE_PATTERNS: dict[str, list[str]] = {
    HOYOS_STEM: [
        r"Evaluación ética y criterios de selección para la gestión de datos en proyectos",
        r"de Inteligencia Artificial en educación",
        r"\d{1,3}",  # número de página
    ],
    "NIST.AI.100-1": [r"NIST AI 100-1", r"AI RMF 1\.0", r"Page \d+", r"Continued on next page"],
    "ReglamentoIAUE": [
        r"ELI: http://data\.europa\.eu/eli/reg/2024/1689/oj",
        r"ES",
        r"DO L de 12\.7\.2024",
        r"\d+/144",
    ],
    "7000-2021": [r"IEEE Std 7000-2021", r"IEEE Standard Model Process for Addressing Ethical Concerns during System Design"],
    "ISO-IEC-TR-24027-2021": [
        r"iTeh Standards",
        r"\(https://standards\.iteh\.ai\)",
        r"https://standards\.iteh\.ai/\S+",
        r"Document Preview",
        r"Document",
        r"Preview",
        r"© ISO/IEC 2021 – All rights reserved",
        r"ISO/IEC TR 24027:2021(\(E\))?",
        r"[ivx]+",
    ],
}

# Pasada previa sobre el texto crudo, para ruido fragmentado en varias líneas.
# IEEE Xplore estampa en cada página un pie de licencia (con el nombre de la
# institución licenciataria) entremezclado con el número de página.
_PRE_CLEAN: dict[str, list[tuple[str, str]]] = {
    # Se descarta lo anterior al resumen (portada, dedicatoria y agradecimientos personales): no aportan contenido.
    HOYOS_STEM: [(r"(?s)\A.*?(?=Resumen\nEste trabajo de grado presenta)", "")],
    "7000-2021": [
        (
            r"(?:\n\d{1,3}\n)?[ \t\n]*© 2021Downloaded\nIEEE\. All rights\nreserved\.\n"
            r"Authorized licensed use limited to:[^\n]*\n[^\n]*\non October\n[^\n]*Restrictions apply\.\n",
            "\n",
        ),
        (r"Authorized licensed use limited to:[^\n]*Restrictions apply\.", ""),
    ],
}

_METADATA: dict[str, dict[str, str]] = {
    HOYOS_STEM: {
        "title": "Hoyos Gómez, S. (2025). Evaluación ética y criterios de selección para la gestión de datos en proyectos de IA en educación. Trabajo de grado, Universidad Nacional de Colombia (Manizales)",
        "language": "es",
        "note": "Trabajo de grado (revisión sistemática de literatura): es un documento ACADÉMICO, no una norma. Sus cuatro dimensiones son detección y mitigación de sesgos, explicabilidad, privacidad diferencial y anonimización, y gobernanza y gestión de riesgos de IA.",
    },
    "7000-2021": {
        "title": "IEEE Std 7000-2021: Model Process for Addressing Ethical Concerns during System Design",
        "language": "en",
        "note": "Texto completo (82 páginas). Norma con licencia: uso interno, no redistribuir.",
    },
    "NIST.AI.100-1": {
        "title": "NIST AI 100-1: Artificial Intelligence Risk Management Framework (AI RMF 1.0)",
        "language": "en",
        "note": "Texto completo (enero 2023).",
    },
    "ReglamentoIAUE": {
        "title": "Reglamento (UE) 2024/1689 (Reglamento de Inteligencia Artificial / EU AI Act)",
        "language": "es",
        "note": "Texto completo del DOUE de 12.7.2024. Anexo III = sistemas de IA de alto riesgo.",
    },
    "ISO-IEC-TR-24027-2021": {
        "title": "ISO/IEC TR 24027:2021: Bias in AI systems and AI aided decision making",
        "language": "en",
        "note": "ADVERTENCIA: el PDF fuente es solo una vista previa (iTeh, 12 páginas): portada, índice y "
        "primeras secciones. No contiene el cuerpo de la norma.",
    },
}

# Marcador de párrafo/lista que pdftotext deja solo en su línea ("1.", "a)", "—").
_LONE_MARKER = re.compile(r"^(\(?[0-9]{1,3}[\).]?|\(?[a-z]{1,3}\)|—|–|•|●)$")
# Línea que inicia un bloque nuevo y por tanto no debe unirse a la anterior.
_BLOCK_START = re.compile(
    r"^(#{1,4} |\(?[0-9]{1,3}[\).] |\(?[a-z]{1,3}\) |[—–•] |CAPÍTULO |SECCIÓN |ANEXO |Artículo \d+|"
    r"\d+(\.\d+)+ |Annex |Table |Figure |Tabla |GOVERN|MAP|MEASURE|MANAGE)"
)
_TOC_LEADER = re.compile(r"\s*[.\ufffd]{4,}\s*[0-9ivx]*\s*$")
# Encabezado legal que pdftotext deja solo en su línea; el título va en la línea siguiente.
_LEGAL_HEADING = re.compile(r"^(CAPÍTULO [IVX]+|ANEXO [IVX]+|SECCIÓN \d+|Artículo \d+(\s?[a-z])?)$")


def _pdftotext(pdf: Path) -> str:
    return subprocess.run(
        ["pdftotext", str(pdf), "-"], check=True, capture_output=True, text=True
    ).stdout


def _drop_noise(lines: list[str], patterns: list[str]) -> list[str]:
    noise = [re.compile(rf"^{p}$") for p in patterns]
    kept = []
    for line in lines:
        text = line.replace("﻿", "").replace("\f", "").strip()
        if any(rx.match(text) for rx in noise):
            continue
        kept.append(_TOC_LEADER.sub("", text))
    return kept


def _merge_lone_markers(lines: list[str]) -> list[str]:
    """'1.' / 'a)' sueltos en su línea se pegan al texto que les sigue."""
    merged: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line and _LONE_MARKER.match(line):
            j = i + 1
            while j < len(lines) and not lines[j]:
                j += 1
            if j < len(lines):
                merged.append(f"{line} {lines[j]}")
                i = j + 1
                continue
        merged.append(line)
        i += 1
    return merged


def _reflow(lines: list[str], stem: str = "") -> str:
    """Une las líneas de un mismo párrafo; los bloques se separan por línea en blanco."""
    words = Counter(re.findall(r"[a-záéíóúñü]+", "\n".join(lines).lower()))
    paragraphs: list[str] = []
    current = ""
    pending_heading: str | None = None

    def flush() -> None:
        nonlocal current
        if current:
            paragraphs.append(current)
            current = ""

    for line in lines:
        if not line:
            if pending_heading is None:  # el título puede venir tras una línea en blanco
                flush()
            continue
        if pending_heading is not None:
            level = "###" if pending_heading.startswith("Artículo") else "##"
            current = f"{level} {pending_heading}: {line}"
            pending_heading = None
            flush()
            continue
        if stem == "ReglamentoIAUE" and _LEGAL_HEADING.match(line):
            flush()
            pending_heading = line
            continue
        if not current or _BLOCK_START.match(line):
            flush()
            current = line
        elif current.endswith("-") and re.search(r"[A-Za-zÁ-ú]-$", current) and line[:1].islower():
            head, _, tail = current.rpartition(" ")
            stem = tail[:-1]
            first = line.split(" ", 1)
            joined = stem + first[0]
            # Guion de sílaba (la palabra unida existe en el documento) vs. compuesto real.
            sep = "" if words[re.sub(r"[^a-záéíóúñü]", "", joined.lower())] > 1 else "-"
            current = f"{head} {stem}{sep}{first[0]}".strip()
            if len(first) > 1:
                current += f" {first[1]}"
        else:
            current += f" {line}"
    flush()
    return "\n\n".join(re.sub(r"[ \t]+", " ", p) for p in paragraphs)


def clean_pdf(pdf: Path) -> Path:
    stem = unicodedata.normalize("NFC", pdf.stem)
    meta = _METADATA.get(stem, {"title": stem, "language": "", "note": ""})
    raw = _pdftotext(pdf)
    for pattern, replacement in _PRE_CLEAN.get(stem, []):
        raw = re.sub(pattern, replacement, raw)
    lines = _drop_noise(raw.splitlines(), _NOISE_PATTERNS.get(stem, []))
    body = _reflow(_merge_lone_markers(lines), stem)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()

    front_matter = (
        "---\n"
        f"title: {meta['title']}\n"
        f"source_pdf: {pdf.name}\n"
        f"language: {meta['language']}\n"
        f"note: {meta['note']}\n"
        "---\n\n"
    )
    OUTPUT_DIR.mkdir(exist_ok=True)
    out = OUTPUT_DIR / f"{OUTPUT_NAMES.get(stem, stem)}.md"
    out.write_text(front_matter + body + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    for pdf_path in sorted(NORMATIVAS_DIR.glob("*.pdf")):
        written = clean_pdf(pdf_path)
        print(f"{pdf_path.name} -> {written.relative_to(NORMATIVAS_DIR)} ({written.stat().st_size // 1024} KB)")
