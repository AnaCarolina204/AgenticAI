"""De «lo que quiero predecir» a «qué columna del dataset lo registra».

Quien llega con un dataset sabe QUÉ quiere predecir (un concepto, Y*), no cuál columna lo representa, y puede que ninguna lo
represente bien. Este paso propone columnas candidatas a Y; la persona decide. Qué está fundamentado y qué no:

  · Hechos de cada columna (tipo, valores posibles, faltantes): calculados por código (perfil, nunca filas individuales).
  · Cada candidata debe citar una frase LITERAL del objetivo de la persona (se verifica) y solo puede nombrar columnas que existen.
  · Las cifras del razonamiento deben salir de los hechos calculados (se verifica); si no, se avisa.
  · Marco normativo: se recuperan pasajes del marco de Hoyos (2025), de la síntesis ISO/IEC 24027 y del Reglamento UE para respaldar
    POR QUÉ importa la brecha entre lo que se quiere predecir y lo que se registra. Las citas se validan contra los pasajes recuperados.
  · Lo que ninguna norma del corpus define es CUÁL columna corresponde a un objetivo: esa correspondencia es una propuesta del modelo
    de lenguaje, verificada contra el objetivo y los datos, que la persona confirma. Sin modelo, solo se listan columnas por su forma.
"""
from __future__ import annotations

import logging
import re
import unicodedata
from typing import Any, Literal, Optional

import pandas as pd
from pydantic import BaseModel, Field

from ...capa1_contexto.fundamentacion import GroundingBundle, excerpt, render_passages
from ...esquemas.contexto import NormCitation
from ...capa1_contexto.conocimiento.recuperador import RetrievedChunk, fallback_retriever, get_retriever
from ...capa2_verificadores.privacidad.reidentificacion.verificador import direct_identifier_columns
from ..perfilado.perfilador import ID_KEYWORDS, MAX_GROUPS, _has, is_id_column

logger = logging.getLogger(__name__)

MAX_CANDIDATES = 3
MAX_VALUES_SHOWN = 6
MAX_COLUMNS_SENT = 80

PROVENANCE = [
    {"element": "Por qué importa la brecha entre lo que se quiere predecir y lo que se registra",
     "source": "Marco de Hoyos (2025), dimensión «Detección y mitigación de sesgos»: criterios «No discriminación» y «Reducción de prejuicios»", "status": "leida"},
    {"element": "Brecha entre el objetivo y su sustituto (sesgo de medición)", "source": "Suresh y Guttag, arXiv:1901.10002, §3.3", "status": "leida"},
    {"element": "Cuál columna corresponde al objetivo", "source": "Ninguna norma del corpus lo define: propuesta del modelo de lenguaje verificada contra el objetivo y los datos", "status": "criterio_autor"},
]

SYSTEM_PROMPT = """Ayudas a una persona que audita un dataset antes de entrenar un modelo. Ella dice qué quiere predecir o decidir (su objetivo) y tú propones qué
columnas del dataset podrían registrarlo (Y). Reglas:
- Propón SOLO columnas que aparecen en <columnas>. Máximo 3. Si ninguna parece registrar el objetivo, pon `none_fits` en verdadero y explica por qué.
- `objective_quote` debe ser una frase LITERAL copiada del objetivo de la persona que justifique la elección. No parafrasees.
- `facts_used` lista hechos de la columna tomados de <columnas> (tipo, valores posibles). No inventes hechos ni cifras.
- `fit`: «directa» si la columna parece registrar el mismo concepto del objetivo; «aproximada» si es un sustituto (p. ej. una decisión pasada en vez del resultado real);
  `gap_note` dice en una frase cómo se diferencia lo registrado de lo que ella quiere predecir. Si esa diferencia depende de algo que NO está en <columnas>
  (cómo se generó la columna, quién la registró), formúlala como posibilidad («puede que…»), nunca como un hecho.
- No elijas columnas que identifican personas ni columnas con un valor único.
- En `citations` cita SOLO ids de <pasajes> que respalden por qué importa esa brecha (no para justificar la elección de la columna). Si no hay, deja la lista vacía.
- No decidas por ella: tus candidatas son propuestas que ella confirma.
- Redacta `reason`, `gap_note` y `none_fits_reason` en español sencillo, como si se lo explicaras a alguien que no sabe estadística ni de datos: frases cortas,
  sin jerga, y di qué significa la diferencia en la práctica (p. ej. «esta columna guarda lo que decidió una persona antes, no lo que realmente pasó»)."""


class TargetCandidate(BaseModel):
    column: str
    fit: Literal["directa", "aproximada"]
    reason: str
    objective_quote: str = Field(description="Frase literal del objetivo de la persona.")
    facts_used: list[str] = Field(default_factory=list)
    gap_note: str = ""


class TargetProposal(BaseModel):
    candidates: list[TargetCandidate] = Field(default_factory=list)
    none_fits: bool = False
    none_fits_reason: str = ""
    citations: list[NormCitation] = Field(default_factory=list)


def _norm(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", str(text)).lower().split())


def _kind(series: pd.Series, name: str, direct: bool) -> str:
    numeric = pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)
    if direct or (_has(name, ID_KEYWORDS) if numeric else is_id_column(series, name)):
        return "identificador"
    if series.nunique(dropna=True) <= 1:
        return "constante"
    if pd.api.types.is_bool_dtype(series) or series.nunique(dropna=True) == 2:
        return "binaria"
    if numeric:
        return "numérica" if series.nunique(dropna=True) > MAX_GROUPS else "categórica"
    return "texto" if series.dropna().astype(str).str.len().mean() > 40 else "categórica"


def column_facts(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Hechos por columna, calculados por código. Los valores solo se listan para columnas que no identifican personas."""
    direct = {d["column"] for d in direct_identifier_columns(df)}
    facts = []
    for name in df.columns[:MAX_COLUMNS_SENT]:
        series = df[name]
        kind = _kind(series, str(name), str(name) in direct)
        item: dict[str, Any] = {
            "name": str(name), "kind": kind, "unique": int(series.nunique(dropna=True)),
            "missing_share": round(float(series.isna().mean()), 4),
        }
        if kind in ("binaria", "categórica"):
            counts = series.dropna().astype(str).str.strip().value_counts()
            item["values"] = [{"value": v, "share": round(int(n) / max(int(counts.sum()), 1), 4)} for v, n in counts.head(MAX_VALUES_SHOWN).items()]
        facts.append(item)
    return facts


def _render_columns(facts: list[dict[str, Any]]) -> str:
    lines = []
    for f in facts:
        extra = ""
        if f.get("values"):
            extra = " | valores: " + ", ".join(f"{v['value']} ({v['share']:.0%})" for v in f["values"])
        lines.append(f"- {f['name']} | tipo: {f['kind']} | {f['unique']} valores distintos | faltantes: {f['missing_share']:.0%}{extra}")
    return "\n".join(lines)


def _retrieve_norms(objective: str, retriever: Any) -> GroundingBundle:
    bundle = GroundingBundle()
    queries = [
        (f"No discriminación características sensibles decisiones criterios legítimos reducción de prejuicios sesgos históricos recopilación de datos {objective}", ["HOYOS_2025"], 3),
        (f"framing bias target variable proxy measurement construct validity {objective} sesgo de encuadre", ["ISO_24027"], 2),
    ]
    for backend in (retriever, fallback_retriever()):
        if backend is None:
            continue
        try:
            bundle.backend = backend.backend
            for query, standards, k in queries:
                for hit in backend.retrieve(query, k=k, standards=standards):
                    bundle.passages.setdefault(hit.chunk.chunk_id, hit)
            return bundle
        except Exception:  # noqa: BLE001 - p. ej. cuota de embeddings: se intenta el respaldo local
            logger.warning("Recuperación con %s falló.", getattr(backend, "backend", "?"), exc_info=True)
            bundle.passages.clear()
    return bundle


def _structural_candidates(facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sin modelo de lenguaje no hay forma de saber qué columna registra el objetivo: solo se listan las columnas por su FORMA."""
    return [
        {"column": f["name"], "fit": None, "reason": "Solo se sabe que tiene dos valores; no se verificó que registre tu objetivo.",
         "objective_quote": None, "facts_used": [f"tipo: {f['kind']}", *[f"valor {v['value']}: {v['share']:.0%}" for v in f.get("values", [])]],
         "gap_note": "", "grounding": "estructura"}
        for f in facts if f["kind"] == "binaria"
    ][: MAX_CANDIDATES * 2]


def _verify(raw: TargetProposal, objective: str, facts: list[dict[str, Any]], bundle: GroundingBundle) -> dict[str, Any]:
    from ..chat.sesion import unverified_numbers  # import tardío: evita ciclo con el chat

    by_name = {f["name"]: f for f in facts}
    declared = _norm(objective)
    evidence = [str(facts)]
    kept, dropped = [], []
    for c in raw.candidates:
        quote = _norm(c.objective_quote.strip(" «»\"'"))
        fact = by_name.get(c.column)
        if fact is None:
            dropped.append({"column": c.column, "why": "la columna no existe en el dataset"})
        elif fact["kind"] in ("identificador", "constante"):
            dropped.append({"column": c.column, "why": f"es una columna {fact['kind']}, no sirve como objetivo"})
        elif len(quote) < 3 or quote not in declared:
            dropped.append({"column": c.column, "why": "la frase citada no aparece literalmente en tu objetivo"})
        else:
            loose = unverified_numbers(" ".join([c.reason, c.gap_note, *c.facts_used]), evidence)
            kept.append({**c.model_dump(), "grounding": "modelo", "unverified_numbers": loose})
        if len(kept) >= MAX_CANDIDATES:
            break
    citable = bundle.passages
    citations, rejected = [], []
    for cite in raw.citations:
        cid = cite.chunk_id.strip().strip("[]`'\" ").strip()
        if cid in citable:
            chunk = citable[cid].chunk
            citations.append({"chunk_id": cid, "standard": chunk.standard, "clause": chunk.clause, "supports": cite.supports,
                              "excerpt": excerpt(chunk.text), "is_norm_text": chunk.kind == "primary"})
        else:
            rejected.append(cid)
    return {"candidates": kept, "dropped": dropped, "citations": citations, "rejected_citations": rejected}


def propose_targets(df: pd.DataFrame, objective: str, llm: Any = None, retriever: Any = "auto") -> dict[str, Any]:
    """`llm`: cliente de chat con `with_structured_output` (None → solo estructura). `retriever="auto"` usa el de la configuración."""
    objective = (objective or "").strip()
    if len(objective) < 6:
        raise ValueError("escribe con tus palabras qué quieres predecir o decidir.")
    facts = column_facts(df)
    base = {"objective": objective, "provenance": PROVENANCE, "columns_considered": len(facts)}

    if llm is None:
        return {**base, "status": "sin_modelo", "none_fits": None, "none_fits_reason": "", "citations": [], "dropped": [], "rejected_citations": [],
                "candidates": _structural_candidates(facts),
                "note": "Sin modelo de lenguaje no se puede relacionar tu objetivo con las columnas. Se listan las columnas con dos valores como posibles resultados; elige tú."}

    bundle = _retrieve_norms(objective, get_retriever() if retriever == "auto" else retriever)
    try:
        raw: TargetProposal = llm.with_structured_output(TargetProposal).invoke([
            ("system", SYSTEM_PROMPT),
            ("human", f"<objetivo>\n{objective}\n</objetivo>\n\n<columnas>\n{_render_columns(facts)}\n</columnas>\n\n<pasajes>\n{render_passages(bundle)}\n</pasajes>"),
        ])
    except Exception as exc:  # noqa: BLE001 - degradar: se listan columnas por su forma y se explica el motivo
        logger.warning("propose_targets: fallo del LLM.", exc_info=True)
        code = getattr(exc, "code", None) or getattr(getattr(exc, "__cause__", None), "code", None)
        quota = "RESOURCE_EXHAUSTED" in str(exc) or "429" in str(exc)
        why = ("se agotó la cuota diaria del modelo" if quota else
               f"el servicio del modelo falló temporalmente (error {code}); reintenta" if isinstance(code, int) and code >= 500 else type(exc).__name__)
        return {**base, "status": "error_modelo", "none_fits": None, "none_fits_reason": "", "citations": [], "dropped": [], "rejected_citations": [],
                "candidates": _structural_candidates(facts), "llm_error": why, "note": f"El modelo no respondió ({why}). Se listan las columnas con dos valores; elige tú."}

    checked = _verify(raw, objective, facts, bundle)
    none_fits = raw.none_fits or not checked["candidates"]
    reason = raw.none_fits_reason or ("" if checked["candidates"] else "ninguna de las columnas propuestas por el modelo superó la verificación (ver descartadas).")
    return {**base, "status": "modelo", "none_fits": none_fits, "none_fits_reason": reason, "note": "", "backend_normas": bundle.backend, **checked}
