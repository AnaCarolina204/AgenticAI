"""Dashboard Streamlit: "Auditor, no Corrector".

Interfaz gráfica encima del mismo motor determinista que ya exponen
`ethical_audit/main.py` (CLI) y `chat_with_report.py` (chat de terminal) --
este archivo NO reimplementa lógica de auditoría, solo orquesta widgets
sobre `dashboard/audit_runner.py`, `dashboard/charts.py`,
`dashboard/quality_score.py` y las clases ya existentes
(`DataCleaningAdvisor`, `ReportChatAgent`). El sistema sigue diagnosticando y
explicando hallazgos, nunca modificando el dataset auditado ni
"corrigiéndolo" automáticamente.

Diseño de 3 paneles (inspirado en el mockup "Verdata" provisto para este
rediseño de layout, adaptado a lo que esta herramienta realmente mide):

- Sidebar izquierda: navegación -- nueva auditoría, historial de la sesión,
  fuentes de datos (roadmap, no funcional).
- Panel central: la conversación chat-first (sin cambios de fondo respecto
  a la versión anterior) -- CSV se sube desde el chat, resúmenes se postean
  como mensajes del asistente, preguntas libres via `ReportChatAgent`.
- Panel derecho: "RESULTADO DE AUDITORÍA" -- pestañas con el detalle de
  Nivel 1 (calidad) y Nivel 2 (ética) que antes vivían en expanders debajo
  del chat.
"""
from __future__ import annotations

import sys
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from dashboard.audit_runner import default_dataset_path, default_metadata, run_audit  # noqa: E402
from dashboard.charts import (  # noqa: E402
    build_completeness_chart,
    build_risk_by_dimension_chart,
    findings_to_dataframe,
    risk_color,
    style_findings_table,
)
from dashboard.quality_score import compute_quality_score  # noqa: E402
from ethical_audit.llm.chat import (  # noqa: E402
    ReportChatAgent,
    answer_general_question,
    generate_report_summary,
)
from ethical_audit.llm.client import is_llm_available  # noqa: E402
from ethical_audit.quality.data_cleaning_advisor import DataCleaningAdvisor  # noqa: E402

st.set_page_config(page_title="Auditoría Ética de IA", layout="wide")

# --- CSS "Verdata" ------------------------------------------------------------
# Reestilizado visual sobre los componentes NATIVOS de Streamlit (sin tocar
# lógica): fondo crema, tarjetas blancas con borde sutil, botones/tabs en
# pastilla verde oscuro, chat input tipo pastilla. Se apunta a los
# `data-testid` reales (estables entre versiones) en vez de clases
# `st-emotion-cache-*` (esas cambian con cada build de Streamlit).
# Los colores de riesgo/severidad (`risk_color()` en dashboard/charts.py) NO
# se tocan aquí -- solo se les da forma de pastilla vía `_severity_badge()`.
_VERDATA_CSS = """
<style>
:root {
    --verdata-green: #1E6F4C;
    --verdata-green-dark: #17553A;
    --verdata-cream: #F7F3EA;
    --verdata-cream-sidebar: #EFE9DB;
    --verdata-border: rgba(0,0,0,0.08);
    --verdata-text: #1A1A1A;
}

/* Fondo general: crema en el área principal, tono más tostado en la sidebar */
[data-testid="stAppViewContainer"] { background-color: var(--verdata-cream); }
[data-testid="stMain"] { background-color: var(--verdata-cream); }
[data-testid="stHeader"] { background-color: var(--verdata-cream); }
[data-testid="stSidebar"] { background-color: var(--verdata-cream-sidebar); }
[data-testid="stSidebarContent"] { background-color: var(--verdata-cream-sidebar); }

html, body, [data-testid="stAppViewContainer"] * {
    color: var(--verdata-text);
}

/* --- Botones: pastilla verde sólida, texto blanco ------------------------ */
[data-testid="stBaseButton-secondary"],
[data-testid="stBaseButton-primary"],
[data-testid="stFormSubmitButton"] button,
[data-testid="stDownloadButton"] button,
.stButton > button,
.stFormSubmitButton > button,
.stDownloadButton > button {
    background-color: var(--verdata-green) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 999px !important;
    font-weight: 600 !important;
    padding: 0.5rem 1.25rem !important;
    box-shadow: none !important;
    transition: background-color 0.15s ease-in-out;
}
[data-testid="stBaseButton-secondary"]:hover,
[data-testid="stBaseButton-primary"]:hover,
[data-testid="stFormSubmitButton"] button:hover,
[data-testid="stDownloadButton"] button:hover {
    background-color: var(--verdata-green-dark) !important;
    color: #FFFFFF !important;
}
[data-testid="stBaseButton-secondary"] p,
[data-testid="stBaseButton-primary"] p,
[data-testid="stFormSubmitButton"] p,
[data-testid="stDownloadButton"] p {
    color: #FFFFFF !important;
}
[data-testid="stBaseButton-secondary"]:disabled,
[data-testid="stBaseButton-primary"]:disabled {
    background-color: #9db8ab !important;
    color: #f0f0f0 !important;
    opacity: 1 !important;
}

/* Botón "Nueva auditoría" y demás botones de la sidebar: pastilla full-width */
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
    width: 100%;
    text-align: left;
    justify-content: flex-start;
}

/* --- Mensajes de chat: tarjeta blanca redondeada con borde sutil --------- */
[data-testid="stChatMessage"] {
    background-color: #FFFFFF;
    border: 1px solid var(--verdata-border);
    border-radius: 14px;
    padding: 0.75rem 1rem;
    margin-bottom: 0.5rem;
}
/* Mensaje del usuario: burbuja verde sólida, texto blanco (igual al mockup) */
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    background-color: var(--verdata-green);
    border: none;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) * {
    color: #FFFFFF !important;
}

/* --- Expander (checklist de pasos, config de auditoría): tarjeta blanca -- */
[data-testid="stExpander"] {
    background-color: #FFFFFF;
    border: 1px solid var(--verdata-border) !important;
    border-radius: 14px;
}

/* --- Tabs: activa = pastilla verde sólida, inactiva = texto plano ------- */
[data-testid="stTabs"] [data-baseweb="tab-list"] {
    background-color: transparent;
    gap: 0.5rem;
    border-bottom: none;
}
[data-testid="stTabs"] [data-baseweb="tab"] {
    background-color: transparent;
    border-radius: 999px;
    padding: 0.5rem 1.25rem;
    border: none !important;
}
[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"] {
    background-color: var(--verdata-green);
}
[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"] p {
    color: #FFFFFF !important;
    font-weight: 600;
}
[data-testid="stTabs"] [data-baseweb="tab-highlight"] {
    display: none;
}

/* --- Chat input: barra grande tipo pastilla ------------------------------ */
[data-testid="stChatInput"] {
    background-color: #FFFFFF;
    border: 1px solid var(--verdata-border);
    border-radius: 999px;
    padding: 0.25rem 0.5rem;
}
[data-testid="stChatInputSubmitButton"] {
    background-color: var(--verdata-green) !important;
    border-radius: 999px !important;
}
[data-testid="stChatInputSubmitButton"] svg { fill: #FFFFFF !important; }

/* --- Tarjetas genéricas: métricas (stat tiles) y el panel de resultados -- */
[data-testid="stMetric"] {
    background-color: #FFFFFF;
    border: 1px solid var(--verdata-border);
    border-radius: 14px;
    padding: 0.9rem 1rem;
}
div[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 14px;
}

/* --- Alert / info boxes: tono crema, borde sutil ------------------------- */
[data-testid="stAlertContainer"] {
    background-color: #FFFFFF;
    border: 1px solid var(--verdata-border);
    border-radius: 12px;
}

/* --- Progreso (barra de puntaje de calidad): verde sobre track crema ----- */
[data-testid="stProgress"] > div > div {
    background-color: var(--verdata-green) !important;
}
[data-testid="stProgress"] > div {
    background-color: #E7E0CF !important;
}

/* Pastillas de severidad/riesgo (ver _severity_badge en app.py) */
.verdata-badge {
    display: inline-block;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.8rem;
    font-weight: 600;
    color: #FFFFFF;
}
</style>
"""
st.markdown(_VERDATA_CSS, unsafe_allow_html=True)


def _severity_badge(label: str, color: str) -> str:
    """Pastilla HTML de severidad/riesgo -- forma del mockup, color de RISK_COLORS."""
    return f'<span class="verdata-badge" style="background-color:{color};">{label}</span>'


# --- Estado de sesión --------------------------------------------------------
st.session_state.setdefault("dataset_path", None)
st.session_state.setdefault("df", None)
st.session_state.setdefault("quality_reports", None)
st.session_state.setdefault("final_report", None)
st.session_state.setdefault("chat_agent", None)
st.session_state.setdefault("chat_history", [])
st.session_state.setdefault("welcomed", False)
# Contador que fuerza una `key` NUEVA para el formulario de auditoría después
# de cada ejecución -- sin esto, Streamlit puede "reproducir" el clic de
# `form_submit_button` en un rerun posterior no relacionado (ej. el que
# dispara el chat al responder una pregunta), volviendo a ejecutar la
# auditoría completa sin que el usuario haya vuelto a presionar el botón.
st.session_state.setdefault("audit_form_generation", 0)
# Historial de datasets cargados EN ESTA SESIÓN (sidebar "AUDITORÍAS
# RECIENTES") -- no hay persistencia entre reinicios de la app ni base de
# datos: es una lista en memoria, se pierde al recargar el proceso.
st.session_state.setdefault("session_history", [])
# Snapshot completo (df/final_report/chat_history/...) de cada entrada de
# `session_history`, indexado por su `id`, para poder "volver" a una
# auditoría anterior de la sesión con un clic (ver `_switch_to_session_entry`).
st.session_state.setdefault("session_history_data", {})
# Tiempos reales (perf_counter) del último diagnóstico/auditoría corridos,
# para el checklist de progreso -- nunca se fabrican tiempos por pilar que
# no se midieron de verdad (ver comentario en `_run_ethical_audit`).
st.session_state.setdefault("last_quality_timings", None)
st.session_state.setdefault("last_audit_timing", None)


def _safe_default(options: list[str], preferred, fallback_index: int = 0):
    """Devuelve `preferred` si está en `options`, si no un valor por defecto seguro."""
    if preferred in options:
        return preferred
    return options[fallback_index] if options else None


def _post(role: str, content: str) -> None:
    """Agrega un mensaje al historial de chat (no lo renderiza -- eso pasa en el loop principal)."""
    st.session_state["chat_history"].append((role, content))


def _quality_summary_message(df: pd.DataFrame, reports, elapsed: float) -> str:
    """
    Resumen corto y plantillado (sin LLM) de calidad de datos, para publicarse
    de inmediato tras cargar un CSV -- el diagnóstico Nivel 1 es determinista
    y rápido, así que este mensaje debe funcionar incluso sin GOOGLE_API_KEY.
    Incluye el checklist de progreso con tiempos REALES medidos alrededor de
    las dos fases del motor (`_analyze_column`: profiling y motor de reglas).
    """
    null_cols = [r.column for r in reports if "null" in r.diagnosis.lower() or "nulo" in r.diagnosis.lower()]
    outlier_cols = [r.column for r in reports if "outlier" in r.diagnosis.lower() or "atípic" in r.diagnosis.lower()]
    checklist = (
        f"Diagnóstico completado en {elapsed:.2f} s\n"
        f"- Perfilado estadístico (asimetría, nulos, outliers)\n"
        f"- Motor de reglas de sugerencia\n\n"
    )
    return (
        checklist
        + f"Cargué tu dataset de **{len(df)} filas** y **{len(df.columns)} columnas**. "
        f"Encontré **{len(null_cols)} columna(s)** con nulos relevantes y "
        f"**{len(outlier_cols)} columna(s)** con posibles outliers -- puedes ver el "
        "detalle completo en el panel derecho, pestaña **Columnas**.\n\n"
        "Ahora configura el mapeo de columnas para la auditoría ética en el panel "
        "'Configurar variables de la auditoría ética' y presiona **Ejecutar auditoría**."
    )


def _reset_session_for_new_audit() -> None:
    """Handler de '+ Nueva auditoría': limpia el estado para empezar de cero con otro archivo."""
    st.session_state["dataset_path"] = None
    st.session_state["df"] = None
    st.session_state["final_report"] = None
    st.session_state["chat_agent"] = None
    st.session_state["chat_history"] = []
    st.session_state["quality_reports"] = None
    st.session_state["welcomed"] = False
    st.session_state["last_quality_timings"] = None
    st.session_state["last_audit_timing"] = None


def _current_session_entry_id() -> str | None:
    """
    Id de la entrada de `session_history` actualmente "activa" (la última
    cargada o restaurada), o `None` si todavía no se cargó ningún dataset en
    esta sesión.

    Se guarda en `st.session_state["_current_session_entry_id"]` (con
    prefijo `_` para señalar que es un detalle interno de bookkeeping, no
    estado de negocio como `final_report`) en vez de recalcularse, porque
    varias funciones (`_sync_current_session_entry`, `_load_dataframe` vía
    `_record_session_history`) necesitan saber a qué entrada del historial
    de la sidebar deben escribirle el snapshot más reciente.
    """
    return st.session_state.get("_current_session_entry_id")


def _record_session_history(name: str) -> None:
    """
    Registra el dataset recién cargado en 'AUDITORÍAS RECIENTES' y guarda un
    snapshot navegable de su estado (se actualiza más adelante conforme
    avanza el diagnóstico/auditoría de esta misma entrada, ver
    `_sync_current_session_entry`).
    """
    entry_id = str(uuid.uuid4())
    st.session_state["_current_session_entry_id"] = entry_id
    st.session_state["session_history"].append(
        {
            "id": entry_id,
            "name": name,
            "loaded_at": datetime.now(),
            "overall_risk": None,
        }
    )


def _sync_current_session_entry() -> None:
    """Actualiza el snapshot (y el riesgo mostrado) de la entrada de historial activa."""
    entry_id = _current_session_entry_id()
    if entry_id is None:
        return
    for entry in st.session_state["session_history"]:
        if entry["id"] == entry_id:
            entry["overall_risk"] = (
                st.session_state["final_report"].get("overall_risk_level")
                if st.session_state["final_report"]
                else None
            )
    st.session_state["session_history_data"][entry_id] = {
        "dataset_path": st.session_state["dataset_path"],
        "df": st.session_state["df"],
        "final_report": st.session_state["final_report"],
        "chat_agent": st.session_state["chat_agent"],
        "chat_history": list(st.session_state["chat_history"]),
        "quality_reports": st.session_state["quality_reports"],
    }


def _switch_to_session_entry(entry_id: str) -> None:
    """Restaura el estado completo guardado para una entrada de 'AUDITORÍAS RECIENTES'."""
    snapshot = st.session_state["session_history_data"].get(entry_id)
    if snapshot is None:
        return
    st.session_state["dataset_path"] = snapshot["dataset_path"]
    st.session_state["df"] = snapshot["df"]
    st.session_state["final_report"] = snapshot["final_report"]
    st.session_state["chat_agent"] = snapshot["chat_agent"]
    st.session_state["chat_history"] = list(snapshot["chat_history"])
    st.session_state["quality_reports"] = snapshot["quality_reports"]
    st.session_state["welcomed"] = True
    st.session_state["_current_session_entry_id"] = entry_id


def _format_loaded_at(dt: datetime) -> str:
    """
    Formatea la fecha/hora de carga de una entrada del historial de sesión
    para la etiqueta del botón en la sidebar.

    Parámetro `dt`: el timestamp `datetime.now()` guardado por
    `_record_session_history` en el momento en que se cargó ese dataset.

    Devuelve: "hoy HH:MM" si `dt` es de hoy (más útil para distinguir cargas
    recientes dentro de la misma sesión de trabajo) o la fecha en formato
    ISO ("YYYY-MM-DD") en cualquier otro caso -- no se muestra la hora para
    fechas pasadas porque no aporta valor y ahorra espacio en el botón.
    """
    today = datetime.now().date()
    if dt.date() == today:
        return f"hoy {dt.strftime('%H:%M')}"
    return dt.strftime("%Y-%m-%d")


def _load_dataframe(path: str) -> None:
    """
    Carga un CSV nuevo, corre el diagnóstico Nivel 1 y publica el resumen en el chat.

    Parámetro `path`: ruta absoluta a un CSV en disco -- puede venir del
    dataset de ejemplo (`default_dataset_path()`) o de un archivo subido por
    el usuario y ya volcado a disco por `_save_uploaded_file`.

    Efectos sobre `st.session_state` (todos deliberados, no incidentales):
    - Resetea `final_report` y `chat_agent` a `None`: un CSV nuevo invalida
      cualquier auditoría ética previa (que era sobre el dataset anterior) y
      cualquier agente de chat ya inicializado con ese reporte viejo.
    - Mide el tiempo real del diagnóstico con `time.perf_counter()` (no se
      inventa un tiempo) para mostrarlo en el checklist de progreso del chat.
    - Registra la entrada en el historial de sesión y publica el resumen
      como primer mensaje del asistente, y sincroniza el snapshot navegable
      de esta entrada para que "AUDITORÍAS RECIENTES" en la sidebar quede
      consistente de inmediato.

    No devuelve nada: todo el resultado se refleja vía `st.session_state` y
    el historial de chat, que el loop principal de renderizado lee después.
    """
    st.session_state["dataset_path"] = path
    df = pd.read_csv(path)
    st.session_state["df"] = df
    st.session_state["final_report"] = None
    st.session_state["chat_agent"] = None

    start = time.perf_counter()
    reports = DataCleaningAdvisor().analyze(df)
    elapsed = time.perf_counter() - start
    st.session_state["quality_reports"] = reports
    st.session_state["last_quality_timings"] = elapsed

    _record_session_history(Path(path).name)
    _post("assistant", _quality_summary_message(df, reports, elapsed))
    _sync_current_session_entry()


def _save_uploaded_file(uploaded_file) -> str:
    """
    Vuelca a disco el archivo adjuntado en el chat (`st.chat_input(...,
    accept_file=True)`), en un directorio temporal nuevo por subida.

    Parámetro `uploaded_file`: objeto tipo `UploadedFile` de Streamlit (trae
    `.name` y `.getvalue()`); se recibe desde `chat_value.files[0]`.

    Se necesita persistirlo en disco (en vez de operar sobre los bytes en
    memoria) porque `run_audit`/`_load_dataframe` y el resto del pipeline
    determinista trabajan con una ruta de archivo (`dataset_reference`), no
    con un buffer -- mismo contrato que espera `pandas.read_csv` y el grafo
    de LangGraph.

    Devuelve: la ruta absoluta (string) al CSV ya guardado, para pasarla a
    `_load_dataframe`.
    """
    tmp_dir = Path(tempfile.mkdtemp(prefix="ethical_audit_ui_"))
    tmp_path = tmp_dir / uploaded_file.name
    tmp_path.write_bytes(uploaded_file.getvalue())
    return str(tmp_path)


# ============================================================================
# Sidebar izquierda: navegación (nueva auditoría, historial, fuentes)
# ============================================================================
with st.sidebar:
    st.markdown("### Auditoría Ética de IA")
    st.caption("Auditor, no Corrector -- diagnostica y explica, nunca modifica.")

    if st.button("Nueva auditoría", use_container_width=True):
        _reset_session_for_new_audit()
        st.rerun()

    st.markdown("---")
    st.markdown("**AUDITORÍAS RECIENTES**")
    history = st.session_state["session_history"]
    if not history:
        st.caption("Ninguna todavía en esta sesión.")
    else:
        # Historial SOLO de esta sesión (en memoria, sin persistencia). Cada
        # botón restaura el snapshot completo guardado por
        # `_sync_current_session_entry` -- no vuelve a leer el CSV del disco.
        for entry in reversed(history):
            risk = entry["overall_risk"] or "sin auditar"
            label = f"{entry['name']}\n{_format_loaded_at(entry['loaded_at'])} · {risk}"
            if st.button(label, key=f"history_{entry['id']}", use_container_width=True):
                _switch_to_session_entry(entry["id"])
                st.rerun()

    st.markdown("---")
    st.markdown("**FUENTES CONECTADAS**")
    with st.expander("Conectores (roadmap)", expanded=False):
        st.caption("Estos conectores no están implementados -- solo se listan como hoja de ruta.")
        st.markdown("- PostgreSQL (próximamente)")
        st.markdown("- Google Sheets (próximamente)")
        st.markdown("- Snowflake (próximamente)")


st.title("Herramienta de Auditoría Ética de IA")
st.caption(
    "Auditor, no Corrector: este sistema diagnostica y explica riesgos de fairness, "
    "privacidad, accountability y transparencia -- nunca modifica el dataset ni el modelo."
)

# ============================================================================
# Layout de 2 columnas a nivel de página: chat (ancho) + panel de resultados
# ============================================================================
col_chat, col_results = st.columns([2, 1])

with col_chat:
    # ---- Sección: mensaje de bienvenida ----
    # Se publica una única vez por sesión (guardia con el flag `welcomed`) y
    # solo si todavía no hay dataset cargado (`df is None`) -- evita que
    # reaparezca en cada `st.rerun()` posterior (Streamlit re-ejecuta todo el
    # script en cada interacción) y evita mostrarla si el usuario ya viene
    # de restaurar una entrada del historial de sesión (`_switch_to_session_entry`
    # ya deja `welcomed=True`).
    if not st.session_state["welcomed"] and st.session_state["df"] is None:
        _post(
            "assistant",
            "¡Hola! Soy el asistente de esta herramienta de auditoría ética de IA.\n\n"
            "**Auditor, no Corrector**: diagnostico y explico riesgos en tus datos y "
            "modelos según 4 pilares -- **fairness, privacidad, accountability y "
            "transparencia** -- pero nunca modifico ni \"corrijo\" nada automáticamente; "
            "las decisiones son siempre humanas.\n\n"
            "Para empezar, adjunta un CSV con el clip de abajo (o usa el botón de "
            "dataset de ejemplo) y te cuento qué encuentro.",
        )
        st.session_state["welcomed"] = True

    # ---- Sección: renderizado del historial de chat ----
    # `chat_history` es una lista de tuplas `(role, content)` (ver `_post`),
    # NO objetos de LangChain -- se guarda así, deliberadamente simple,
    # porque es solo para pintar la UI; el contexto real que se envía al LLM
    # se reconstruye aparte dentro de `ReportChatAgent`. Se re-renderiza
    # completo en cada rerun de Streamlit (no hay renderizado incremental).
    for role, content in st.session_state["chat_history"]:
        with st.chat_message(role):
            st.markdown(content)

    col_demo, col_hint = st.columns([1, 3])
    with col_demo:
        if st.button("Usar dataset de ejemplo"):
            _load_dataframe(default_dataset_path())
            st.rerun()
    with col_hint:
        st.caption("O adjunta tu propio CSV con el ícono de clip en el chat de abajo.")

    # ---- Sección: manejo del input de chat ----
    # Un único `st.chat_input` cumple dos roles (adjuntar CSV o preguntar en
    # lenguaje natural) para que el chat sea el único punto de entrada de la
    # UI ("chat-first"), en vez de tener un uploader separado y una caja de
    # texto separada.
    chat_value = st.chat_input(
        "Adjunta un CSV o pregunta algo sobre el reporte...",
        accept_file=True,
        file_type=["csv"],
    )

    if chat_value:
        # `chat_value` puede ser un string plano (versiones viejas / sin
        # adjunto) o un `ChatInputValue` con `.text` y `.files` -- se maneja
        # de forma defensiva porque el shape exacto varía entre versiones de
        # Streamlit.
        text = getattr(chat_value, "text", chat_value) or ""
        files = list(getattr(chat_value, "files", []) or [])

        if files:
            csv_path = _save_uploaded_file(files[0])
            if text.strip():
                _post("user", f"{text}\n\n*(adjunto: {files[0].name})*")
            else:
                _post("user", f"*(adjunto: {files[0].name})*")
            _load_dataframe(csv_path)
            st.rerun()
        elif text.strip():
            _post("user", text)
            final_report = st.session_state["final_report"]
            # Rama 1: todavía no hay `final_report` -- se trata la pregunta
            # como una consulta GENERAL sobre la herramienta (qué es, cómo
            # funciona), vía `answer_general_question`, que no necesita
            # ningún reporte y ya se degrada internamente sin LLM.
            if final_report is None:
                try:
                    answer = answer_general_question(text)
                except Exception as exc:  # noqa: BLE001 - la UI debe degradar con un mensaje legible
                    answer = f"No se pudo obtener respuesta del LLM: {exc}"
                _post("assistant", answer)
            # Rama 2: ya hay reporte, pero sin GOOGLE_API_KEY no se puede
            # abrir una conversación libre sobre él (a diferencia del resumen
            # ejecutivo, que sí tiene un fallback plantillado) -- se explica
            # esto al usuario en vez de fallar en silencio o lanzar un error.
            elif not is_llm_available():
                _post(
                    "assistant",
                    "Las preguntas libres sobre el reporte requieren una clave "
                    "`GOOGLE_API_KEY` configurada en un archivo `.env` (copia "
                    "`.env.example` a `.env` y completa el valor). Mientras tanto, "
                    "puedes revisar el panel derecho con el detalle completo.",
                )
            # Rama 3: hay reporte y LLM disponible -- conversación libre real
            # vía `ReportChatAgent`, que mantiene su propio historial interno
            # entre preguntas (se crea una única vez por reporte, reusado
            # entre reruns a través de `st.session_state["chat_agent"]`).
            else:
                if st.session_state["chat_agent"] is None:
                    st.session_state["chat_agent"] = ReportChatAgent(final_report)
                try:
                    answer = st.session_state["chat_agent"].ask(text)
                except Exception as exc:  # noqa: BLE001 - la UI debe degradar con un mensaje legible
                    answer = f"No se pudo obtener respuesta del LLM: {exc}"
                _post("assistant", answer)
                _sync_current_session_entry()
            st.rerun()

    if not is_llm_available():
        st.info(
            "El chat funciona en modo determinista: la carga, el diagnóstico de "
            "calidad y la auditoría ética funcionan sin clave. Configura "
            "`GOOGLE_API_KEY` en `.env` para preguntas libres y resúmenes generados "
            "por LLM (si no, se usa un resumen basado en plantilla)."
        )

    df = st.session_state["df"]

    # ------------------------------------------------------------------------
    # Panel de configuración + ejecución (debajo del chat)
    # ------------------------------------------------------------------------
    if df is not None:
        # ---- Sección: panel de configuración + ejecución de la auditoría ----
        # Se muestra expandido por defecto solo mientras no haya
        # `final_report` (una vez ejecutada la auditoría, se colapsa para no
        # tapar los resultados que ahora viven en el panel derecho). El form
        # completo (`st.form`) agrupa todos los `selectbox`/`multiselect` de
        # mapeo de columnas para que el grafo de auditoría no se dispare en
        # cada cambio de widget, solo al presionar "Ejecutar auditoría".
        with st.expander("Configurar variables de la auditoría ética", expanded=st.session_state["final_report"] is None):
            columns = list(df.columns)
            demo_meta = default_metadata()
            is_demo = st.session_state["dataset_path"] == default_dataset_path()
            prefill = demo_meta if is_demo else {}

            with st.form(f"column_mapping_form_{st.session_state['audit_form_generation']}"):
                c1, c2 = st.columns(2)

                with c1:
                    sensitive_attribute = st.selectbox(
                        "Atributo sensible",
                        columns,
                        index=columns.index(_safe_default(columns, prefill.get("sensitive_attribute"))),
                    )
                    outcome_column = st.selectbox(
                        "Columna de resultado (outcome)",
                        columns,
                        index=columns.index(_safe_default(columns, prefill.get("outcome_column"))),
                    )
                    unique_outcomes = sorted(df[outcome_column].dropna().unique().tolist(), key=str)
                    favorable_outcome = st.selectbox(
                        "Valor de resultado favorable",
                        unique_outcomes,
                        index=0,
                    )
                    target_column = st.selectbox(
                        "Columna objetivo (target)",
                        columns,
                        index=columns.index(_safe_default(columns, prefill.get("target_column"))),
                    )
                    true_outcome_column = st.selectbox(
                        "Columna de resultado real (ground truth)",
                        columns,
                        index=columns.index(_safe_default(columns, prefill.get("true_outcome_column"))),
                    )
                    predicted_outcome_column = st.selectbox(
                        "Columna de resultado predicho",
                        columns,
                        index=columns.index(_safe_default(columns, prefill.get("predicted_outcome_column"))),
                    )

                with c2:
                    unique_sensitive = sorted(df[sensitive_attribute].dropna().unique().tolist(), key=str)
                    privileged_group = st.selectbox(
                        "Grupo privilegiado",
                        unique_sensitive,
                        index=0,
                    )
                    unprivileged_group = st.selectbox(
                        "Grupo no privilegiado",
                        unique_sensitive,
                        index=min(1, len(unique_sensitive) - 1),
                    )
                    proxy_default = [c for c in prefill.get("proxy_feature_columns", "").split(",") if c in columns]
                    proxy_feature_columns = st.multiselect(
                        "Columnas proxy del atributo sensible", columns, default=proxy_default
                    )
                    feature_default = [c for c in prefill.get("feature_columns", []) if c in columns]
                    feature_columns = st.multiselect("Columnas de características (features)", columns, default=feature_default)
                    pii_default = [c for c in prefill.get("pii_text_columns", []) if c in columns]
                    pii_text_columns = st.multiselect("Columnas de texto con posible PII", columns, default=pii_default)
                    qi_default = [c for c in prefill.get("quasi_identifiers", []) if c in columns]
                    quasi_identifiers = st.multiselect("Cuasi-identificadores", columns, default=qi_default)

                st.markdown("**Metadatos de linaje (gobierno de datos)**")
                m1, m2, m3, m4 = st.columns(4)
                data_source = m1.text_input(
                    "Fuente de datos", value=prefill.get("data_source", Path(st.session_state["dataset_path"]).name)
                )
                collection_date = m2.text_input("Fecha de recolección", value=prefill.get("collection_date", "2026-01-01"))
                dataset_owner = m3.text_input("Propietario del dataset", value=prefill.get("dataset_owner", "N/A"))
                informed_consent = m4.checkbox("Consentimiento informado", value=prefill.get("informed_consent", True))

                submitted = st.form_submit_button(
                    "Ejecutar auditoría",
                    type="primary",
                    key=f"run_audit_button_{st.session_state['audit_form_generation']}",
                )

            if submitted:
                dataset_metadata = {
                    "data_source": data_source,
                    "collection_date": collection_date,
                    "dataset_owner": dataset_owner,
                    "informed_consent": informed_consent,
                    "sensitive_attribute": sensitive_attribute,
                    "outcome_column": outcome_column,
                    "target_column": target_column,
                    "favorable_outcome": favorable_outcome,
                    "privileged_group": privileged_group,
                    "unprivileged_group": unprivileged_group,
                    "proxy_feature_columns": ",".join(proxy_feature_columns),
                    "feature_columns": feature_columns,
                    "true_outcome_column": true_outcome_column,
                    "predicted_outcome_column": predicted_outcome_column,
                    "pii_text_columns": pii_text_columns,
                    "quasi_identifiers": quasi_identifiers,
                }
                try:
                    with st.spinner("Ejecutando auditoría (Supervisor + 4 agentes especialistas)..."):
                        start = time.perf_counter()
                        final_report = run_audit(st.session_state["dataset_path"], dataset_metadata)
                        elapsed = time.perf_counter() - start
                    st.session_state["final_report"] = final_report
                    st.session_state["chat_agent"] = None
                    st.session_state["last_audit_timing"] = elapsed
                    # Invalida el formulario actual (nueva `key` en el próximo
                    # render) para que su botón de envío no pueda "repetirse" en
                    # un rerun posterior no relacionado -- ver comentario junto a
                    # `audit_form_generation` más arriba.
                    st.session_state["audit_form_generation"] += 1

                    with st.spinner("Generando resumen ejecutivo..."):
                        summary = generate_report_summary(final_report)

                    # Checklist de progreso: `run_audit` ejecuta el grafo
                    # LangGraph completo (Supervisor + 4 agentes) en UNA sola
                    # llamada, así que no hay forma de medir el tiempo de CADA
                    # pilar por separado sin instrumentar el motor -- se
                    # muestra un único paso combinado con el tiempo REAL total
                    # en vez de inventar 4 tiempos que no se midieron.
                    checklist = (
                        f"Auditoría completada en {elapsed:.2f} s\n"
                        f"- Orquestación Supervisor + 4 agentes (fairness, privacidad, "
                        f"accountability, transparencia)\n\n"
                    )
                    _post("assistant", checklist + summary)
                    _sync_current_session_entry()
                    st.rerun()
                except Exception as exc:  # noqa: BLE001 - la UI debe degradar con un mensaje legible
                    st.error(f"No se pudo ejecutar la auditoría: {exc}")

        # ------------------------------------------------------------------
        # Botones de acción tipo mockup (Human-in-the-Loop: NUNCA ejecutan
        # nada automáticamente, solo revelan el texto de sugerencia/reporte
        # ya calculado para que el analista lo copie/use por su cuenta).
        # ------------------------------------------------------------------
        quality_reports = st.session_state["quality_reports"]
        if quality_reports is not None:
            needs_imputation = [r for r in quality_reports if r.imputation_suggestion not in ("N/A",)]
            needs_outlier = [r for r in quality_reports if r.outlier_suggestion not in ("N/A",)]

            st.markdown("**Acciones sugeridas** (solo muestran el texto -- ninguna se ejecuta automáticamente):")
            act1, act2, act3 = st.columns(3)
            with act1:
                show_imputation = st.button(f"Ver sugerencias de imputación ({len(needs_imputation)})", disabled=not needs_imputation)
            with act2:
                show_outliers = st.button(f"Ver sugerencias de outliers ({len(needs_outlier)})", disabled=not needs_outlier)
            with act3:
                final_report_for_export = st.session_state["final_report"]
                if final_report_for_export is not None:
                    import json

                    st.download_button(
                        "Exportar informe (JSON)",
                        data=json.dumps(final_report_for_export, indent=2, ensure_ascii=False, default=str),
                        file_name="informe_auditoria_etica.json",
                        mime="application/json",
                    )
                else:
                    st.button("Exportar informe (JSON)", disabled=True)

            if show_imputation:
                with st.expander("Sugerencias de imputación por columna", expanded=True):
                    for r in needs_imputation:
                        st.markdown(f"**{r.column}** -- {r.imputation_suggestion}")
                        st.caption(r.justification)
            if show_outliers:
                with st.expander("Sugerencias de tratamiento de outliers por columna", expanded=True):
                    for r in needs_outlier:
                        st.markdown(f"**{r.column}** -- {r.outlier_suggestion}")
                        st.caption(r.justification)


# ============================================================================
# Panel derecho: "RESULTADO DE AUDITORÍA" (Nivel 1 + Nivel 2)
# ============================================================================
with col_results:
    df = st.session_state["df"]
    quality_reports = st.session_state["quality_reports"]
    final_report = st.session_state["final_report"]

    st.markdown("### RESULTADO DE AUDITORÍA")
    if st.session_state["dataset_path"] is not None:
        name = Path(st.session_state["dataset_path"]).name
        is_demo = st.session_state["dataset_path"] == default_dataset_path()
        tag = " *Datos de ejemplo*" if is_demo else ""
        st.caption(f"{name}{tag}")
    else:
        st.caption("Ningún dataset cargado todavía.")

    if df is None or quality_reports is None:
        st.info("Carga un CSV desde el chat para ver aquí el resumen, columnas y hallazgos.")
    else:
        tab_resumen, tab_columnas, tab_hallazgos, tab_etica = st.tabs(
            ["Resumen", "Columnas", "Hallazgos", "Auditoría ética"]
        )

        health_matrix = DataCleaningAdvisor().to_health_matrix(quality_reports)

        # ---- Sub-sección: pestaña "Resumen" ----
        # Vista agregada de Nivel 1 (calidad): puntaje único, conteos
        # globales y completitud -- pensada para una lectura de 5 segundos
        # antes de entrar al detalle de las otras pestañas.
        with tab_resumen:
            score = compute_quality_score(quality_reports)
            st.metric("Puntaje de calidad", f"{score:.0f} / 100")
            st.progress(min(1.0, max(0.0, score / 100)))

            n_rows, n_cols = len(df), len(df.columns)
            completeness_global = 1.0 - (sum(r.nulls_pct for r in quality_reports) / len(quality_reports))
            duplicate_rows = int(df.duplicated().sum())
            flagged_cols = sum(
                1
                for r in quality_reports
                if r.imputation_suggestion not in ("N/A",) or r.outlier_suggestion not in ("N/A",)
            )

            t1, t2 = st.columns(2)
            t1.metric("Registros analizados", f"{n_rows:,}")
            t2.metric("Columnas", n_cols)
            t3, t4 = st.columns(2)
            t3.metric("Completitud global", f"{completeness_global:.1%}")
            t4.metric("Duplicados", f"{duplicate_rows} ({duplicate_rows / n_rows:.1%})" if n_rows else "0")
            # Se etiqueta honestamente como "columnas con sugerencias" (no
            # "errores de formato"): este motor detecta nulos/outliers/
            # asimetría, no valida formatos de campo (email, teléfono, etc.)
            # -- esa validación no existe en `DataCleaningAdvisor`.
            st.metric("Columnas con sugerencias de limpieza", flagged_cols)

        # ---- Sub-sección: pestaña "Columnas" ----
        # Detalle crudo por columna (`health_matrix`, de
        # `DataCleaningAdvisor.to_health_matrix`) más su gráfico de
        # completitud -- para quien quiera inspeccionar columna por columna,
        # no solo el agregado de "Resumen".
        with tab_columnas:
            st.dataframe(health_matrix, use_container_width=True)
            st.plotly_chart(build_completeness_chart(health_matrix), use_container_width=True)

        # ---- Sub-sección: pestaña "Hallazgos" (calidad, Nivel 1) ----
        with tab_hallazgos:
            # Top hallazgos de CALIDAD (Nivel 1) -- severidad derivada de la
            # misma lógica que ya usa `DataCleaningAdvisor` (CRÍTICO en
            # `diagnosis` -> Alta; sugerencia de outliers presente -> Media;
            # el resto, Baja), sin inventar una escala nueva.
            rows = []
            for r in quality_reports:
                if r.diagnosis.startswith("CRÍTICO"):
                    severity = "Alta"
                elif r.outlier_suggestion not in ("N/A",) or "REVISAR" in r.diagnosis:
                    severity = "Media"
                elif r.imputation_suggestion not in ("N/A",):
                    severity = "Baja"
                else:
                    continue
                rows.append(
                    {
                        "Columna": r.column,
                        "Problema": r.diagnosis if r.diagnosis != "OK" else r.justification,
                        "Severidad": severity,
                    }
                )
            if rows:
                findings_quality_df = pd.DataFrame(rows).sort_values(
                    "Severidad", key=lambda s: s.map({"Alta": 0, "Media": 1, "Baja": 2})
                )
                _severity_to_risk = {"Alta": "HIGH", "Media": "MEDIUM", "Baja": "LOW"}

                def _color_severity_cell(value: str) -> str:
                    color = risk_color(_severity_to_risk.get(value))
                    return f"background-color: {color}; color: white; font-weight: 600; border-radius: 999px;"

                st.dataframe(
                    findings_quality_df.style.map(_color_severity_cell, subset=["Severidad"]),
                    use_container_width=True,
                )
            else:
                st.info("No se detectaron problemas de calidad relevantes.")

        # ---- Sub-sección: pestaña "Auditoría ética" (Nivel 2) ----
        # Muestra el `final_report` completo: badge de riesgo global,
        # errores por agente (si los hubo), gráfico de riesgo por pilar y el
        # detalle expandible de cada hallazgo (razonamiento + remediación).
        # Se muestra un `st.info` en vez del contenido si todavía no se
        # ejecutó la auditoría ética (`final_report is None`) -- Nivel 1
        # (calidad) puede haberse corrido sin que Nivel 2 (ética) lo haya
        # sido todavía.
        with tab_etica:
            if final_report is None:
                st.info("Aún no se ha ejecutado la auditoría ética (Nivel 2). Configúrala en el panel de chat.")
            else:
                overall = final_report.get("overall_risk_level", "N/A")
                badge_color = risk_color(overall)
                st.markdown(
                    f"""
                    <div style="background-color:{badge_color}; color:white; padding:0.5rem 1.1rem;
                                border-radius:999px; font-size:1.05rem; font-weight:600; display:inline-block;">
                        Riesgo global: {overall}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if final_report.get("errors"):
                    with st.expander(f"{len(final_report['errors'])} error(es) durante la auditoría"):
                        for err in final_report["errors"]:
                            st.write(f"- {err}")

                st.plotly_chart(
                    build_risk_by_dimension_chart(final_report.get("risk_by_dimension", {})),
                    use_container_width=True,
                )

                st.markdown("### Hallazgos")
                findings = final_report.get("findings", [])
                if findings:
                    findings_df = findings_to_dataframe(findings)
                    st.dataframe(style_findings_table(findings_df), use_container_width=True)

                    st.markdown("### Detalle por hallazgo (razonamiento y remediación)")
                    for f in findings:
                        header = f"[{f.get('risk_level')}] {f.get('ethical_dimension')} — {f.get('metric_name')}"
                        with st.expander(header):
                            st.write(f.get("description", ""))
                            if f.get("reasoning_chain"):
                                st.markdown("**Cadena de razonamiento:**")
                                for step in f["reasoning_chain"]:
                                    st.markdown(f"- {step}")
                            if f.get("remediation_recipe"):
                                st.markdown("**Receta de remediación:**")
                                st.code(f["remediation_recipe"])
                else:
                    st.info("No se generaron hallazgos.")
