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
    """
    Lee un CSV en disco como `pandas.DataFrame`.

    Envoltorio de una sola línea sobre `pd.read_csv`, aislado en su propia
    función para que cada endpoint que lo llama tenga un único punto donde
    capturar excepciones de parseo y traducirlas a un `HTTPException` 400
    con un mensaje legible (ver los `try/except` en `upload_dataset`,
    `load_demo_dataset` y `run_quality`), en vez de dejar escapar una
    traza cruda de pandas al cliente HTTP.
    """
    return pd.read_csv(path)


def _dataset_summary_payload(df: pd.DataFrame, filename: str, is_demo: bool, dataset_id: str) -> dict:
    """
    Construye el payload de respuesta compartido por `upload_dataset` y
    `load_demo_dataset` -- se centraliza aquí para que ambos endpoints
    devuelvan exactamente el mismo shape al frontend, sin duplicar la lógica
    de preview/valores únicos en cada uno.

    Parámetros:
        df: el dataset ya cargado en memoria (`_load_dataframe`).
        filename: nombre original del archivo (el subido por el usuario, o
            el nombre del CSV de demo), solo para mostrarlo en la UI.
        is_demo: True si es el dataset de ejemplo del repo, para que el
            frontend pueda, por ejemplo, mostrar un badge distinto.
        dataset_id: el id ya asignado por `datasets.register_dataset`, que
            el frontend deberá reenviar en las llamadas siguientes
            (`/api/quality/{dataset_id}`, `/api/audit/{dataset_id}`).

    Devuelve: un dict con metadatos livianos del dataset -- deliberadamente
    NO incluye el DataFrame completo (solo `MAX_PREVIEW_ROWS` filas de
    muestra) para no inflar la respuesta HTTP con datasets grandes; el
    resto de las filas nunca se envían al frontend, solo se procesan del
    lado del servidor cuando se piden calidad/auditoría.
    """
    preview_df = df.head(MAX_PREVIEW_ROWS)
    # NaN -> None para que sea JSON válido (null), en vez de NaN literal.
    preview = preview_df.where(pd.notnull(preview_df), None).to_dict(orient="records")

    column_unique_values: dict[str, list] = {}
    for column in df.columns:
        try:
            uniques = df[column].dropna().unique().tolist()
        except TypeError:
            # Columnas con tipos no hasheables/comparables (ej. listas
            # embebidas en una celda) hacen fallar `.unique()`: se omiten en
            # vez de romper todo el endpoint por una sola columna atípica.
            continue
        if 0 < len(uniques) <= MAX_UNIQUE_VALUES_FOR_DROPDOWN:
            # `v.item()` convierte tipos numpy (ej. np.int64) a tipos nativos
            # de Python -- numpy no es serializable a JSON directamente, y
            # FastAPI necesita tipos nativos para producir la respuesta.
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
    """
    Resuelve un `dataset_id` a su ruta en disco, o aborta el request con 404.

    Centraliza esta validación (usada por `run_quality` y
    `run_audit_endpoint`) para que ambos endpoints devuelvan el mismo
    código/mensaje de error ante un `dataset_id` inexistente -- por ejemplo
    porque el frontend nunca lo subió, o porque el proceso de uvicorn se
    reinició y perdió el dict en memoria de `backend/datasets.py` (no hay
    persistencia entre reinicios, por diseño).
    """
    path = datasets.get_dataset_path(dataset_id)
    if path is None:
        raise HTTPException(status_code=404, detail=f"dataset_id desconocido: {dataset_id!r}")
    return path


# --- Endpoints -----------------------------------------------------------


@app.get("/api/health")
def health() -> dict:
    """
    Chequeo de salud trivial para que el frontend (o un script de
    despliegue) confirme que el backend está arriba antes de hacer llamadas
    reales. No toca ningún estado ni dependencia externa.

    Devuelve: `{"status": "ok"}` siempre que el proceso responda; no hay
    otros casos (no depende de GOOGLE_API_KEY, base de datos, etc.).
    """
    return {"status": "ok"}


@app.get("/api/config/defaults")
def config_defaults() -> dict:
    """
    Expone al frontend los valores por defecto de configuración: el mapeo de
    columnas del dataset de demo y todos los umbrales éticos/estadísticos
    del proyecto (`DEFAULT_CONFIG`, en `config/audit_config.py`).

    Existe para que el frontend React no tenga que hardcodear estos umbrales
    (que son la fuente de verdad del pipeline determinista) en su propio
    código -- los muestra como valores de referencia/prellenado en la UI de
    configuración, análogamente a como `dashboard/audit_runner.default_metadata()`
    prellena el formulario en la app Streamlit.

    Devuelve: un dict con `dataset_metadata` (mapeo de columnas de ejemplo) y
    `thresholds` (todos los umbrales relevantes, aplanados a un dict plano de
    nombre -> valor para que sea trivial de consumir desde JS).
    """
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
    """
    Recibe un CSV subido por el usuario (multipart/form-data), lo guarda
    como archivo temporal, lo registra bajo un `dataset_id` nuevo y devuelve
    un resumen ligero para previsualizarlo en el frontend.

    Parámetro `file`: el `UploadFile` de FastAPI con el CSV crudo; se lee
    completo en memoria (`await file.read()`) y se vuelca a un
    `NamedTemporaryFile` con `delete=False` porque el archivo debe
    sobrevivir más allá de este request (se reutiliza en llamadas
    posteriores a `/api/quality/{dataset_id}` y `/api/audit/{dataset_id}`).

    Caso límite: si el CSV no puede parsearse (columnas corruptas,
    encoding inválido, etc.), se traduce la excepción de pandas en un 400
    con el mensaje de error, en vez de un 500 genérico -- es un error del
    dato de entrada, no del servidor.

    Devuelve: el mismo shape que `_dataset_summary_payload` (ver ahí), con
    `is_demo=False` porque es un dataset subido por el usuario, no el de
    ejemplo del repo.
    """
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
    """
    Registra el dataset de ejemplo incluido en el repo (el mismo que usa
    `run_demo_audit`/el botón "usar dataset de ejemplo" de la app Streamlit)
    como un dataset "recién subido", para que el frontend pueda probar el
    flujo completo sin necesitar su propio CSV.

    A diferencia de `upload_dataset`, no copia el archivo (`register_dataset(...,
    copy=False)`): el CSV de demo ya vive de forma permanente en el repo, así
    que referenciarlo directamente es suficiente y evita una copia innecesaria.

    Devuelve: el mismo shape que `_dataset_summary_payload`, con
    `is_demo=True`.
    """
    path = default_dataset_path()
    try:
        df = _load_dataframe(path)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"No se pudo leer el dataset de demo: {exc}") from exc

    dataset_id = datasets.register_dataset(path, copy=False)
    return _dataset_summary_payload(df, Path(path).name, is_demo=True, dataset_id=dataset_id)


@app.post("/api/quality/{dataset_id}")
def run_quality(dataset_id: str) -> dict:
    """
    Corre el diagnóstico de calidad de datos (Nivel 1: nulos, outliers,
    asimetría, duplicados) sobre un dataset ya registrado, y devuelve el
    puntaje agregado (`compute_quality_score`) más el detalle por columna.

    Parámetro `dataset_id`: identificador devuelto por `upload_dataset` o
    `load_demo_dataset`; se resuelve a una ruta de archivo vía
    `_get_dataset_path_or_404` (404 si es desconocido).

    Caso límite: si el archivo referenciado por `dataset_id` ya no puede
    leerse (ej. fue borrado del directorio temporal), se traduce a un 400
    igual que en `upload_dataset`, no un 500 -- se considera un problema del
    dato, no del servidor.

    Devuelve: un dict con `quality_score` (0-100), conteos globales
    (`row_count`, `column_count`, `duplicate_rows`, `duplicate_rate`,
    `completeness_global`) y `columns` (lista con un reporte detallado por
    columna, aplanando cada `ColumnHealthReport` a un dict serializable).
    """
    path = _get_dataset_path_or_404(dataset_id)
    try:
        df = _load_dataframe(path)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"No se pudo leer el dataset: {exc}") from exc

    reports = DataCleaningAdvisor().analyze(df)
    score = compute_quality_score(reports)

    n_rows = len(df)
    # Si no hay columnas (`reports` vacío), se asume completitud perfecta
    # (1.0) en vez de dividir por cero -- caso degenerado, un dataset sin
    # columnas no tiene "huecos" que reportar.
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
    """
    Ejecuta la auditoría ética completa (los 4 pilares, vía
    `dashboard.audit_runner.run_audit`, que a su vez invoca el grafo de
    LangGraph) sobre un dataset ya registrado, con el mapeo de columnas que
    el usuario configuró en el frontend.

    Parámetros:
        dataset_id: id del dataset (path param), resuelto a una ruta de
            archivo o 404 si no existe.
        body: `AuditRequest`, con `dataset_metadata` (el mapeo de columnas).

    Caso límite -- distinción importante entre dos tipos de fallo:
        - Errores POR AGENTE (ej. una métrica de fairness no pudo calcularse
          por datos insuficientes) NO llegan aquí como excepción: el grafo
          los captura internamente y los deja en `final_report["errors"]`,
          así que la respuesta sigue siendo 200 con un reporte parcial.
        - Solo un fallo del propio `run_audit` (ej. el grafo no pudo ni
          arrancar, una excepción no controlada fuera del aislamiento por
          agente) produce el 500 de este `except` -- se loggea con
          `logger.exception` para diagnóstico y se traduce a un mensaje HTTP.

    Devuelve: `{"final_report": ..., "elapsed_seconds": ...}` -- se incluye
    el tiempo de ejecución (medido con `time.perf_counter`, no `time.time`,
    para evitar saltos por ajustes del reloj del sistema) porque el frontend
    lo muestra como referencia de cuánto tardó la auditoría.
    """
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
    """
    Responde una pregunta general sobre la herramienta (sin reporte todavía
    cargado), delegando en `answer_general_question`.

    Caso límite: aunque `answer_general_question` ya está diseñada para
    nunca lanzar (se degrada internamente a una respuesta plantillada si el
    LLM falla), este endpoint agrega un `try/except` adicional como
    cinturón de seguridad -- si de todos modos algo inesperado lanzara
    (ej. un bug futuro), el chat del frontend recibe un 200 con un mensaje
    de error amigable en vez de un 500 que rompería la conversación.

    Devuelve: `{"answer": str}`, siempre no vacío.
    """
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
    """
    Responde una pregunta sobre un `final_report` ya generado, reconstruyendo
    el contexto de la conversación en cada llamada (endpoint sin estado:
    delega en `ask_about_report`, la versión "stateless" de
    `ReportChatAgent.ask`).

    Parámetro `body.history`: lista de `ChatHistoryTurn` que el frontend
    reenvía completa; se convierte a `list[dict]` con `model_dump()` porque
    `ask_about_report` espera dicts planos `{"role": ..., "content": ...}`,
    no instancias de Pydantic.

    Caso límite: a diferencia de `chat_general`/`chat_summary`,
    `ask_about_report` SÍ puede lanzar `RuntimeError` (si no hay
    GOOGLE_API_KEY configurada) -- se traduce explícitamente a un 409
    Conflict (en vez de 500) porque no es un error del servidor ni del
    dato de entrada, sino una precondición de configuración no cumplida
    que el cliente puede eventualmente resolver.

    Devuelve: `{"answer": str}`.
    """
    history = [turn.model_dump() for turn in body.history]
    try:
        answer = ask_about_report(body.final_report, body.question, history)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"answer": answer}


@app.post("/api/chat/summary")
def chat_summary(body: ChatSummaryRequest) -> dict:
    """
    Genera el resumen ejecutivo de un `final_report`, para publicarlo como
    primer mensaje del chat tras correr una auditoría (delega en
    `generate_report_summary`).

    Caso límite: igual que `chat_general`, `generate_report_summary` ya se
    degrada internamente (cae a un resumen plantillado sin LLM si hace
    falta), pero este `try/except` es un cinturón extra ante cualquier fallo
    no anticipado, para que el endpoint jamás devuelva 500 por esta ruta --
    el resumen es la primera impresión del chat tras una auditoría exitosa y
    no debe faltar.

    Devuelve: `{"summary": str}`, siempre no vacío.
    """
    try:
        summary = generate_report_summary(body.final_report)
    except Exception:  # noqa: BLE001 - generate_report_summary ya se degrada internamente; esto es solo un cinturón extra
        logger.exception("chat_summary: fallo inesperado")
        summary = "No se pudo generar el resumen ejecutivo en este momento."
    return {"summary": summary}
