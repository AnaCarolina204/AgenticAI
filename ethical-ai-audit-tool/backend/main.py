"""API FastAPI que expone el mismo motor determinista de auditoría ética
(`dashboard/audit_runner.py`, `ethical_audit/quality/data_cleaning_advisor.py`,
`ethical_audit/llm/chat.py`) por HTTP, para un frontend React independiente.

Diseño SIN ESTADO en el servidor salvo por un dict en memoria que mapea
`dataset_id -> ruta de archivo temporal` (`backend/datasets.py`) -- el
frontend conserva `final_report`, los reportes de calidad y el historial de
chat en su propio estado (como hacía `st.session_state` en la app de
Streamlit) y los reenvía en cada llamada que los necesite.

Ejecutar con:
    uvicorn backend.main:app --reload --port 8000
desde la raíz del repo.
"""
from __future__ import annotations

import logging
import sys
import tempfile
import time
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from config.audit_config import DEFAULT_CONFIG  # noqa: E402
from dashboard.audit_runner import default_dataset_path, default_metadata, run_audit  # noqa: E402
from dashboard.quality_score import compute_quality_score  # noqa: E402
from ethical_audit.llm.chat import (  # noqa: E402
    answer_general_question,
    ask_about_report,
    generate_report_summary,
)
from ethical_audit.quality.data_cleaning_advisor import DataCleaningAdvisor  # noqa: E402

from . import datasets  # noqa: E402
from .schemas import (  # noqa: E402
    AuditRequest,
    ChatGeneralRequest,
    ChatReportRequest,
    ChatSummaryRequest,
)

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Ethical AI Audit Tool API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_PREVIEW_ROWS = 20
MAX_UNIQUE_VALUES_FOR_DROPDOWN = 20


# --- Helpers -----------------------------------------------------------


def _load_dataframe(path: str) -> pd.DataFrame:
    return pd.read_csv(path)


def _dataset_summary_payload(df: pd.DataFrame, filename: str, is_demo: bool, dataset_id: str) -> dict:
    preview_df = df.head(MAX_PREVIEW_ROWS)
    # NaN -> None para que sea JSON válido (null), en vez de NaN literal.
    preview = preview_df.where(pd.notnull(preview_df), None).to_dict(orient="records")

    column_unique_values: dict[str, list] = {}
    for column in df.columns:
        try:
            uniques = df[column].dropna().unique().tolist()
        except TypeError:
            continue
        if 0 < len(uniques) <= MAX_UNIQUE_VALUES_FOR_DROPDOWN:
            column_unique_values[column] = [
                v.item() if hasattr(v, "item") else v for v in uniques
            ]

    return {
        "dataset_id": dataset_id,
        "filename": filename,
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": list(df.columns),
        "preview": preview,
        "column_unique_values": column_unique_values,
        "is_demo": is_demo,
    }


def _get_dataset_path_or_404(dataset_id: str) -> str:
    path = datasets.get_dataset_path(dataset_id)
    if path is None:
        raise HTTPException(status_code=404, detail=f"dataset_id desconocido: {dataset_id!r}")
    return path


# --- Endpoints -----------------------------------------------------------


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/config/defaults")
def config_defaults() -> dict:
    config = DEFAULT_CONFIG
    thresholds = {
        "eeoc_four_fifths_lower_bound": config.eeoc_four_fifths_lower_bound,
        "eeoc_four_fifths_upper_bound": config.eeoc_four_fifths_upper_bound,
        "fairness_vif_threshold": config.fairness_vif_threshold,
        "equalized_odds_threshold": config.equalized_odds_threshold,
        "pii_exposure_threshold": config.pii_exposure_threshold,
        "k_anonymity_threshold": config.k_anonymity_threshold,
        "completeness_threshold": config.completeness_threshold,
        "integrity_threshold": config.integrity_threshold,
        "ge_success_rate_threshold": config.ge_success_rate_threshold,
        "ge_column_not_null_mostly": config.ge_column_not_null_mostly,
        "transparency_metadata_completeness_threshold": config.transparency_metadata_completeness_threshold,
        "transparency_vif_threshold": config.transparency_vif_threshold,
        "shap_concentration_threshold": config.shap_concentration_threshold,
    }
    return {
        "dataset_metadata": default_metadata(),
        "thresholds": thresholds,
    }


@app.post("/api/datasets/upload")
async def upload_dataset(file: UploadFile = File(...)) -> dict:
    suffix = Path(file.filename or "upload.csv").suffix or ".csv"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        df = _load_dataframe(tmp_path)
    except Exception as exc:  # noqa: BLE001 - convertir cualquier error de parseo en 400 legible
        raise HTTPException(status_code=400, detail=f"No se pudo leer el CSV: {exc}") from exc

    dataset_id = datasets.register_dataset(tmp_path, copy=True)
    return _dataset_summary_payload(df, file.filename or "upload.csv", is_demo=False, dataset_id=dataset_id)


@app.post("/api/datasets/demo")
def load_demo_dataset() -> dict:
    path = default_dataset_path()
    try:
        df = _load_dataframe(path)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"No se pudo leer el dataset de demo: {exc}") from exc

    dataset_id = datasets.register_dataset(path, copy=False)
    return _dataset_summary_payload(df, Path(path).name, is_demo=True, dataset_id=dataset_id)


@app.post("/api/quality/{dataset_id}")
def run_quality(dataset_id: str) -> dict:
    path = _get_dataset_path_or_404(dataset_id)
    try:
        df = _load_dataframe(path)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"No se pudo leer el dataset: {exc}") from exc

    reports = DataCleaningAdvisor().analyze(df)
    score = compute_quality_score(reports)

    n_rows = len(df)
    completeness_global = (
        1.0 - (sum(r.nulls_pct for r in reports) / len(reports)) if reports else 1.0
    )
    duplicate_rows = int(df.duplicated().sum())
    duplicate_rate = (duplicate_rows / n_rows) if n_rows else 0.0

    columns = [
        {
            "column": r.column,
            "dtype": r.dtype,
            "nulls_pct": r.nulls_pct,
            "skewness": r.skewness,
            "kurtosis": r.kurtosis,
            "cardinality_ratio": r.cardinality_ratio,
            "outliers_iqr_count": r.outliers_iqr_count,
            "outliers_zscore_count": r.outliers_zscore_count,
            "diagnosis": r.diagnosis,
            "imputation_suggestion": r.imputation_suggestion,
            "outlier_suggestion": r.outlier_suggestion,
            "justification": r.justification,
        }
        for r in reports
    ]

    return {
        "quality_score": score,
        "row_count": int(n_rows),
        "column_count": int(len(df.columns)),
        "completeness_global": completeness_global,
        "duplicate_rows": duplicate_rows,
        "duplicate_rate": duplicate_rate,
        "columns": columns,
    }


@app.post("/api/audit/{dataset_id}")
def run_audit_endpoint(dataset_id: str, body: AuditRequest) -> dict:
    path = _get_dataset_path_or_404(dataset_id)

    start = time.perf_counter()
    try:
        final_report = run_audit(path, body.dataset_metadata)
    except Exception as exc:  # noqa: BLE001 - el motor ya aísla errores por agente en final_report["errors"];
        # esto solo cubre un fallo del propio run_audit (ej. grafo no pudo ni arrancar).
        logger.exception("run_audit_endpoint: fallo ejecutando run_audit para dataset_id=%s", dataset_id)
        raise HTTPException(status_code=500, detail=f"Fallo ejecutando la auditoría: {exc}") from exc
    elapsed_seconds = time.perf_counter() - start

    return {"final_report": final_report, "elapsed_seconds": elapsed_seconds}


@app.post("/api/chat/general")
def chat_general(body: ChatGeneralRequest) -> dict:
    try:
        answer = answer_general_question(body.question)
    except Exception:  # noqa: BLE001 - answer_general_question ya no debería lanzar, pero no dejamos que un 500 rompa el chat
        logger.exception("chat_general: fallo inesperado")
        answer = (
            "No pude generar una respuesta en este momento. Intenta de nuevo o "
            "reformula tu pregunta."
        )
    return {"answer": answer}


@app.post("/api/chat/report")
def chat_report(body: ChatReportRequest) -> dict:
    history = [turn.model_dump() for turn in body.history]
    try:
        answer = ask_about_report(body.final_report, body.question, history)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"answer": answer}


@app.post("/api/chat/summary")
def chat_summary(body: ChatSummaryRequest) -> dict:
    try:
        summary = generate_report_summary(body.final_report)
    except Exception:  # noqa: BLE001 - generate_report_summary ya se degrada internamente; esto es solo un cinturón extra
        logger.exception("chat_summary: fallo inesperado")
        summary = "No se pudo generar el resumen ejecutivo en este momento."
    return {"summary": summary}
