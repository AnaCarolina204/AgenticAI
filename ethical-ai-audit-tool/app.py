"""Dashboard Streamlit: "Auditor, no Corrector".

Interfaz gráfica encima del mismo motor determinista que ya exponen
`ethical_audit/main.py` (CLI) y `chat_with_report.py` (chat de terminal) --
este archivo NO reimplementa lógica de auditoría, solo orquesta widgets
sobre `dashboard/audit_runner.py`, `dashboard/charts.py` y las clases ya
existentes (`DataCleaningAdvisor`, `ReportChatAgent`). El sistema sigue
diagnosticando y explicando hallazgos, nunca modificando el dataset
auditado ni "corrigiéndolo" automáticamente.

Diseño CHAT-FIRST: el panel principal es una conversación. El CSV se sube
DESDE el chat (adjunto o botón de demo), el LLM (o una plantilla si no hay
`GOOGLE_API_KEY`) publica un resumen ejecutivo apenas hay resultados, y el
detalle completo (gráficas, tabla, razonamiento por hallazgo) vive en
expanders debajo del historial de chat -- nunca detrás de una pestaña
separada que el usuario tenga que descubrir.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from dashboard.audit_runner import default_dataset_path, default_metadata, run_audit  # noqa: E402
from dashboard.charts import (  # noqa: E402
    build_risk_by_dimension_chart,
    findings_to_dataframe,
    risk_color,
    style_findings_table,
)
from ethical_audit.llm.chat import ReportChatAgent, generate_report_summary  # noqa: E402
from ethical_audit.llm.client import is_llm_available  # noqa: E402
from ethical_audit.quality.data_cleaning_advisor import DataCleaningAdvisor  # noqa: E402

st.set_page_config(page_title="Auditoría Ética de IA", page_icon="⚖️", layout="wide")

st.title("⚖️ Herramienta de Auditoría Ética de IA")
st.caption(
    "Auditor, no Corrector: este sistema diagnostica y explica riesgos de fairness, "
    "privacidad, accountability y transparencia -- nunca modifica el dataset ni el modelo."
)

# --- Estado de sesión --------------------------------------------------------
st.session_state.setdefault("dataset_path", None)
st.session_state.setdefault("df", None)
st.session_state.setdefault("quality_reports", None)
st.session_state.setdefault("final_report", None)
st.session_state.setdefault("chat_agent", None)
st.session_state.setdefault("chat_history", [])
st.session_state.setdefault("welcomed", False)


def _safe_default(options: list[str], preferred, fallback_index: int = 0):
    """Devuelve `preferred` si está en `options`, si no un valor por defecto seguro."""
    if preferred in options:
        return preferred
    return options[fallback_index] if options else None


def _post(role: str, content: str) -> None:
    """Agrega un mensaje al historial de chat (no lo renderiza -- eso pasa en el loop principal)."""
    st.session_state["chat_history"].append((role, content))


def _quality_summary_message(df: pd.DataFrame, reports) -> str:
    """
    Resumen corto y plantillado (sin LLM) de calidad de datos, para publicarse
    de inmediato tras cargar un CSV -- el diagnóstico Nivel 1 es determinista
    y rápido, así que este mensaje debe funcionar incluso sin GOOGLE_API_KEY.
    """
    null_cols = [r.column for r in reports if "null" in r.diagnosis.lower() or "nulo" in r.diagnosis.lower()]
    outlier_cols = [r.column for r in reports if "outlier" in r.diagnosis.lower() or "atípic" in r.diagnosis.lower()]
    return (
        f"Cargué tu dataset de **{len(df)} filas** y **{len(df.columns)} columnas**. "
        f"Encontré **{len(null_cols)} columna(s)** con nulos relevantes y "
        f"**{len(outlier_cols)} columna(s)** con posibles outliers -- puedes ver el "
        "detalle completo en el panel '🔍 Ver diagnóstico de calidad completo' abajo.\n\n"
        "Ahora configura el mapeo de columnas para la auditoría ética en el panel "
        "'⚙️ Configurar variables de la auditoría ética' y presiona **Ejecutar auditoría**."
    )


def _load_dataframe(path: str) -> None:
    """Carga un CSV nuevo, corre el diagnóstico Nivel 1 y publica el resumen en el chat."""
    st.session_state["dataset_path"] = path
    df = pd.read_csv(path)
    st.session_state["df"] = df
    st.session_state["final_report"] = None
    st.session_state["chat_agent"] = None

    reports = DataCleaningAdvisor().analyze(df)
    st.session_state["quality_reports"] = reports

    _post("assistant", _quality_summary_message(df, reports))


def _save_uploaded_file(uploaded_file) -> str:
    tmp_dir = Path(tempfile.mkdtemp(prefix="ethical_audit_ui_"))
    tmp_path = tmp_dir / uploaded_file.name
    tmp_path.write_bytes(uploaded_file.getvalue())
    return str(tmp_path)


# --- Mensaje de bienvenida (una sola vez, antes de cualquier dataset) -------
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

# ============================================================================
# Historial de chat
# ============================================================================
for role, content in st.session_state["chat_history"]:
    with st.chat_message(role):
        st.markdown(content)

# ============================================================================
# Botón de dataset de ejemplo (junto al chat, siempre visible)
# ============================================================================
col_demo, col_hint = st.columns([1, 3])
with col_demo:
    if st.button("📎 Usar dataset de ejemplo"):
        _load_dataframe(default_dataset_path())
        st.rerun()
with col_hint:
    st.caption("O adjunta tu propio CSV con el ícono de clip en el chat de abajo.")

# ============================================================================
# Entrada de chat (con adjunto de archivo) -- upload EN el chat
# ============================================================================
chat_value = st.chat_input(
    "Adjunta un CSV o pregunta algo sobre el reporte...",
    accept_file=True,
    file_type=["csv"],
)

if chat_value:
    # `chat_value` puede ser un string plano (versiones viejas / sin adjunto)
    # o un `ChatInputValue` con `.text` y `.files` -- se maneja de forma
    # defensiva porque el shape exacto varía entre versiones de Streamlit.
    text = getattr(chat_value, "text", chat_value) or ""
    files = list(getattr(chat_value, "files", []) or [])

    if files:
        csv_path = _save_uploaded_file(files[0])
        if text.strip():
            _post("user", f"{text}\n\n📎 *(adjunto: {files[0].name})*")
        else:
            _post("user", f"📎 *(adjunto: {files[0].name})*")
        _load_dataframe(csv_path)
        st.rerun()
    elif text.strip():
        _post("user", text)
        final_report = st.session_state["final_report"]
        if final_report is None:
            _post(
                "assistant",
                "Todavía no hay un reporte de auditoría sobre el cual conversar. "
                "Adjunta un CSV (clip del chat) o usa el botón de dataset de ejemplo, "
                "y luego ejecuta la auditoría en el panel de configuración de abajo.",
            )
        elif not is_llm_available():
            _post(
                "assistant",
                "Las preguntas libres sobre el reporte requieren una clave "
                "`GOOGLE_API_KEY` configurada en un archivo `.env` (copia "
                "`.env.example` a `.env` y completa el valor). Mientras tanto, "
                "puedes revisar el resumen y el análisis detallado abajo.",
            )
        else:
            if st.session_state["chat_agent"] is None:
                st.session_state["chat_agent"] = ReportChatAgent(final_report)
            try:
                answer = st.session_state["chat_agent"].ask(text)
            except Exception as exc:  # noqa: BLE001 - la UI debe degradar con un mensaje legible
                answer = f"No se pudo obtener respuesta del LLM: {exc}"
            _post("assistant", answer)
        st.rerun()

if not is_llm_available():
    st.info(
        "ℹ️ El chat funciona en modo determinista: la carga, el diagnóstico de "
        "calidad y la auditoría ética funcionan sin clave. Configura "
        "`GOOGLE_API_KEY` en `.env` para preguntas libres y resúmenes generados "
        "por LLM (si no, se usa un resumen basado en plantilla)."
    )

df = st.session_state["df"]

# ============================================================================
# Panel de configuración + ejecución (debajo del chat)
# ============================================================================
if df is not None:
    with st.expander("⚙️ Configurar variables de la auditoría ética", expanded=True):
        columns = list(df.columns)
        demo_meta = default_metadata()
        is_demo = st.session_state["dataset_path"] == default_dataset_path()
        prefill = demo_meta if is_demo else {}

        with st.form("column_mapping_form"):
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

            submitted = st.form_submit_button("Ejecutar auditoría", type="primary")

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
                    final_report = run_audit(st.session_state["dataset_path"], dataset_metadata)
                st.session_state["final_report"] = final_report
                st.session_state["chat_agent"] = None

                with st.spinner("Generando resumen ejecutivo..."):
                    summary = generate_report_summary(final_report)
                _post("assistant", summary)
                st.rerun()
            except Exception as exc:  # noqa: BLE001 - la UI debe degradar con un mensaje legible
                st.error(f"No se pudo ejecutar la auditoría: {exc}")

    # ------------------------------------------------------------------------
    # Diagnóstico de calidad completo (Nivel 1)
    # ------------------------------------------------------------------------
    quality_reports = st.session_state["quality_reports"]
    if quality_reports is not None:
        with st.expander("🔍 Ver diagnóstico de calidad completo"):
            health_matrix = DataCleaningAdvisor().to_health_matrix(quality_reports)
            st.dataframe(health_matrix, use_container_width=True)

            st.markdown("**Justificación por columna**")
            for r in quality_reports:
                with st.expander(f"{r.column} — {r.diagnosis}"):
                    st.write(r.justification)
                    st.write(f"- Sugerencia de imputación: {r.imputation_suggestion}")
                    st.write(f"- Sugerencia de outliers: {r.outlier_suggestion}")

    # ------------------------------------------------------------------------
    # Análisis detallado de la auditoría ética (Nivel 2)
    # ------------------------------------------------------------------------
    final_report = st.session_state["final_report"]
    if final_report is not None:
        with st.expander("📊 Ver análisis detallado", expanded=True):
            overall = final_report.get("overall_risk_level", "N/A")
            badge_color = risk_color(overall)
            st.markdown(
                f"""
                <div style="background-color:{badge_color}; color:white; padding:0.75rem 1rem;
                            border-radius:0.5rem; font-size:1.1rem; font-weight:600; display:inline-block;">
                    Riesgo global: {overall}
                </div>
                """,
                unsafe_allow_html=True,
            )

            if final_report.get("errors"):
                with st.expander(f"⚠️ {len(final_report['errors'])} error(es) durante la auditoría"):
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
