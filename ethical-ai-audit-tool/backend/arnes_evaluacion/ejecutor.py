"""Ejecuta el agente de contexto sobre los casos, en varias configuraciones, y agrega los resultados."""
from __future__ import annotations

import subprocess
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from ..capa1_contexto.analizador import analyze_problem_context
from ..capa1_contexto.conocimiento.cobertura import coverage_snapshot
from ..nucleo.llm import cache as llm_cache
from ..nucleo.llm.cache import namespace as llm_cache_namespace
from ..nucleo.llm.cliente import _DEFAULT_MODEL, is_llm_available
from .casos import BIAS_TYPES, EvalCase
from .metricas import binary_report, cohen_kappa, majority

# Qué componente interviene en cada configuración (ablación). La 1ª fila es la base de comparación.
CONFIGS: dict[str, dict[str, Any]] = {
    "reglas": {"use_llm": False, "use_norms": True, "require_citations": True, "llm": False},
    "llm_sin_normas": {"use_llm": True, "use_norms": False, "require_citations": False, "llm": True},
    "llm_con_normas": {"use_llm": True, "use_norms": True, "require_citations": True, "llm": True},
}
# (configuración, fuente de la predicción): `final` = resultado del producto; `llm` = lo que dijo el LLM antes de fusionar con las reglas.
PREDICTORS = [
    ("reglas", "final"),
    ("llm_sin_normas", "final"), ("llm_sin_normas", "llm"),
    ("llm_con_normas", "final"), ("llm_con_normas", "llm"),
]


def _summarize_run(analysis: dict[str, Any], source: str) -> dict[str, Any]:
    trace = analysis["decision_trace"]
    grounding = analysis["grounding"]
    return {
        "scope": analysis["scope_status"],
        "source": source,
        "biases_final": trace["final"]["suspected_biases"],  # lista de tipos, o None si no se evaluó
        "risk_final": trace["final"]["normative_risk_category"],
        "biases_llm": (trace["llm"] or {}).get("suspected_biases"),  # juicio del LLM antes de fusionar con las reglas
        "risk_llm": (trace["llm"] or {}).get("normative_risk_category"),
        "llm_status": grounding["llm_status"],
        # Solo las citas que aporta el LLM: el piso de reglas (Anexo III exacto) siempre se cita y no debe inflar la cuenta.
        "valid_citations": sum(1 for c in grounding["citations"] if c["chunk_id"] not in set(grounding["risk_floor_evidence"])),
        "cited_standards": sorted({c["standard"] for c in grounding["citations"]}),
        "headline": analysis["plain_language"]["headline"],
        "error": None,
        "llm_error": grounding.get("llm_error_detail") or grounding.get("llm_error"),  # motivo cuando llm_status == "error" (cuota, tiempo de espera, formato…)
    }


def run_once(case: EvalCase, overrides: Optional[dict[str, Any]], config: dict[str, Any]) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        analysis, source = analyze_problem_context(
            case.inputs(overrides),
            use_llm=config["use_llm"], use_norms=config["use_norms"], require_citations=config["require_citations"],
        )
        run = _summarize_run(analysis, source)
    except Exception as exc:  # noqa: BLE001 - un fallo no debe abortar la evaluación completa
        run = {"scope": None, "source": "error", "error": f"{type(exc).__name__}: {exc}", "llm_status": "error",
               "biases_final": None, "risk_final": None, "biases_llm": None, "risk_llm": None, "valid_citations": 0,
               "cited_standards": [], "headline": "", "llm_error": None}
    run["latency_s"] = round(time.perf_counter() - started, 3)
    return run


def _aggregate(runs: list[dict[str, Any]]) -> dict[str, Any]:
    scope, _ = majority([r["scope"] for r in runs])
    out: dict[str, Any] = {"scope": scope}
    for key in ("risk_final", "risk_llm"):
        values = [r[key] for r in runs if r[key] is not None]
        value, agreement = majority(values) if values else (None, 0.0)
        out[key] = value
        out[f"{key}_agreement"] = round(agreement, 3) if values else None
    # Por tipo de sesgo: mayoría de las repeticiones que respondieron, y qué tanto coinciden entre sí.
    for key, source in (("bias_final", "biases_final"), ("bias_llm", "biases_llm")):
        out[key], out[f"{key}_agreement"], out[f"{key}_responses"] = {}, {}, 0
        responded = [r[source] for r in runs if r[source] is not None]
        out[f"{key}_responses"] = len(responded)
        for bias in BIAS_TYPES:
            value, agreement = majority([bias in types for types in responded]) if responded else (None, 0.0)
            out[key][bias] = value
            out[f"{key}_agreement"][bias] = round(agreement, 3) if responded else None
    out["llm_status"] = dict(Counter(r["llm_status"] for r in runs))
    accepted = [r for r in runs if r["llm_status"] == "accepted"]
    out["mean_valid_citations"] = round(sum(r["valid_citations"] for r in accepted) / len(accepted), 2) if accepted else None
    out["mean_latency_s"] = round(sum(r["latency_s"] for r in runs) / len(runs), 3)
    return out


def evaluate_case(case: EvalCase, configs: list[str], repetitions: int) -> dict[str, Any]:
    items = [("base", None)] + [(f"variante_{i}", v) for i, v in enumerate(case.variants, start=1)]
    result: dict[str, Any] = {"id": case.case_id, "origen": case.origin, "etiqueta": vars(case.label), "items": {}}
    for item_name, overrides in items:
        per_config = {}
        for name in configs:
            cfg = CONFIGS[name]
            reps = repetitions if cfg["llm"] else 1
            runs = []
            for rep in range(reps):
                with llm_cache_namespace(f"{case.case_id}/{item_name}/{name}/rep{rep}"):  # una repetición nunca reutiliza la respuesta de otra
                    runs.append(run_once(case, overrides, cfg))
            per_config[name] = {"runs": runs, "agregado": _aggregate(runs)}
        result["items"][item_name] = per_config
    return result


def _predicted_bias(item: dict[str, Any], config: str, source: str, bias: str) -> Optional[bool]:
    """Predicción (mayoría de repeticiones) para un tipo de sesgo; None = sin respuesta (fuera de cobertura o LLM sin respuesta)."""
    agg = item[config]["agregado"]
    if agg["scope"] != "IN_SCOPE":
        return None
    return agg["bias_final" if source == "final" else "bias_llm"][bias]


def compute_metrics(results: list[dict[str, Any]], cases: list[EvalCase], configs: list[str]) -> dict[str, Any]:
    by_id = {c.case_id: c for c in cases}
    metrics: dict[str, Any] = {}

    # Alcance (lo decide la regla de cobertura; no depende del LLM): se mide con la primera configuración.
    first = configs[0]
    scope_pairs = [(r["etiqueta"]["scope"], r["items"]["base"][first]["agregado"]["scope"]) for r in results]
    metrics["alcance"] = {"n": len(scope_pairs), "accuracy": round(sum(a == b for a, b in scope_pairs) / len(scope_pairs), 3) if scope_pairs else None,
                          "errores": [r["id"] for r in results if r["etiqueta"]["scope"] != r["items"]["base"][first]["agregado"]["scope"]]}

    # Sesgos: matriz de confusión y métricas por tipo (y globales, con todos los pares tipo×caso juntos), solo sobre
    # casos en cobertura con etiqueta definida (true/false) para ese tipo.
    biases: dict[str, Any] = {}
    f1_summary: dict[str, Any] = {}
    for config, source in PREDICTORS:
        if config not in configs:
            continue
        per_type, pooled = {}, []
        for bias in BIAS_TYPES:
            pairs = [(r["etiqueta"]["biases"][bias], _predicted_bias(r["items"]["base"], config, source, bias))
                     for r in results if r["etiqueta"]["scope"] == "IN_SCOPE" and r["etiqueta"]["biases"][bias] is not None]
            per_type[bias] = binary_report(pairs)
            pooled += pairs
        key = f"{config}/{source}"
        biases[key] = {"por_tipo": per_type, "global": binary_report(pooled)}
        f1_summary[key] = {**{f"F1_{b.lower()}": per_type[b]["f1"] for b in BIAS_TYPES}, "F1_global": biases[key]["global"]["f1"]}
    metrics["sesgos"] = biases
    metrics["resumen_f1"] = f1_summary

    risk = {}
    for config in configs:
        pairs = [(r["etiqueta"]["risk"], r["items"]["base"][config]["agregado"]["risk_final"]) for r in results
                 if r["etiqueta"]["scope"] == "IN_SCOPE" and r["etiqueta"]["risk"]]
        risk[config] = {"n": len(pairs), "accuracy": round(sum(a == b for a, b in pairs) / len(pairs), 3) if pairs else None}
    metrics["riesgo"] = risk

    # Consistencia entre repeticiones y salud del LLM.
    llm_health = {}
    for config in configs:
        if not CONFIGS[config]["llm"]:
            continue
        aggs = [r["items"]["base"][config]["agregado"] for r in results if r["items"]["base"][config]["agregado"]["scope"] == "IN_SCOPE"]
        agree = [v for a in aggs for v in a["bias_llm_agreement"].values() if v is not None]
        status = Counter()
        for r in results:
            for run in r["items"]["base"][config]["runs"]:
                status[run["llm_status"]] += 1
        reasons = Counter(  # incluye las variantes de redacción: también consumen cuota y también fallan
            run["llm_error"] for r in results for item in r["items"].values() for run in item[config]["runs"] if run.get("llm_error")
        )
        cites = [a["mean_valid_citations"] for a in aggs if a["mean_valid_citations"] is not None]
        latencies = [r["items"]["base"][config]["agregado"]["mean_latency_s"] for r in results]
        llm_health[config] = {
            "latencia_media_s": round(sum(latencies) / len(latencies), 2) if latencies else None,
            "consistencia_media_del_llm": round(sum(agree) / len(agree), 3) if agree else None,
            "estados_del_llm": dict(status),
            "motivos_de_error": dict(reasons),
            "citas_validas_por_respuesta": round(sum(cites) / len(cites), 2) if cites else None,
        }
    metrics["llm"] = llm_health

    # Sensibilidad a la redacción: ¿cambia el resultado al describir lo mismo con otras palabras?
    wording = {}
    for config in configs:
        with_variants = [r for r in results if len(r["items"]) > 1]
        changed = 0
        for r in with_variants:
            seen = {
                (tuple(_predicted_bias(item, config, "final", b) for b in BIAS_TYPES), item[config]["agregado"]["scope"])
                for item in r["items"].values()
            }
            changed += len(seen) > 1
        wording[config] = {"casos_con_variantes": len(with_variants), "casos_donde_cambia_el_resultado": changed}
    metrics["sensibilidad_a_la_redaccion"] = wording

    # Acuerdo entre personas (si hay dos etiquetadores): alcance y cada tipo de sesgo.
    two = [c for c in cases if len(c.raters) >= 2]
    if two:
        pairs = [(c.raters[k1], c.raters[k2]) for c in two for k1, k2 in [tuple(sorted(c.raters)[:2])]]
        agreement: dict[str, Any] = {"casos": len(two)}
        a_s, b_s = [a.scope for a, _ in pairs], [b.scope for _, b in pairs]
        agreement["alcance"] = {"acuerdo": round(sum(x == y for x, y in zip(a_s, b_s)) / len(a_s), 3), "kappa": cohen_kappa(a_s, b_s)}
        for bias in BIAS_TYPES:
            both = [(a.biases[bias], b.biases[bias]) for a, b in pairs if a.biases[bias] is not None and b.biases[bias] is not None]
            xs, ys = [x for x, _ in both], [y for _, y in both]
            agreement[bias] = {"n": len(both), "acuerdo": round(sum(x == y for x, y in both) / len(both), 3) if both else None,
                               "kappa": cohen_kappa(xs, ys)}
        metrics["acuerdo_entre_personas"] = agreement
    return metrics


def run_metadata(repetitions: int, configs: list[str], n_cases: int) -> dict[str, Any]:
    def git(*args: str) -> str:
        try:
            return subprocess.run(["git", *args], capture_output=True, text=True, cwd=Path(__file__).parent, timeout=10).stdout.strip()
        except Exception:  # noqa: BLE001
            return ""

    return {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "git_commit": git("rev-parse", "--short", "HEAD") or "desconocido",
        "git_cambios_sin_commitear": bool(git("status", "--porcelain")),
        "llm_disponible": is_llm_available(),
        "modelo_llm": _DEFAULT_MODEL, "temperatura_llm": 0.0,
        "recuperador": "layer1-chroma (gemini-embedding-001)",
        "cache_llm": llm_cache.is_enabled(),  # si es True, parte de las respuestas pueden ser reutilizadas de una corrida anterior
        "repeticiones_llm": repetitions, "configuraciones": configs, "casos": n_cases,
        "corpus": [
            {"norma": a["standard"], "pasajes": a["primary_passages"] + a["synthesis_passages"], "nota": a["note"][:120]}
            for a in coverage_snapshot()["available"]
        ],
    }
