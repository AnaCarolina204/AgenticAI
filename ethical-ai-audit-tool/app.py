"""Dashboard Streamlit: "Auditor, no Corrector".

Interfaz gráfica encima del mismo motor determinista que ya exponen
`ethical_audit/main.py` (CLI) y `chat_with_report.py` (chat de terminal) --
este archivo NO reimplementa lógica de auditoría, solo orquesta widgets
sobre `dashboard/audit_runner.py`, `dashboard/charts.py` y las clases ya
existentes (`DataCleaningAdvisor`, `ReportChatAgent`). El sistema sigue
diagnosticando y explicando hallazgos, nunca modificando el dataset
auditado ni "corrigiéndolo" automáticamente.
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
from ethical_audit.llm.chat import ReportChatAgent  # noqa: E402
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
st.session_state.setdefault("column_defaults", {})
st.session_state.setdefault("final_report", None)
st.session_state.setdefault("chat_agent", None)
st.session_state.setdefault("chat_history", [])


def _safe_default(options: list[str], preferred, fallback_index: int = 0):
    """Devuelve `preferred` si está en `options`, si no un valor por defecto seguro."""
    if preferred in options:
        return preferred
    return options[fallback_index] if options else None


def _load_dataframe(path: str) -> None:
    st.session_state["dataset_path"] = path
    st.session_state["df"] = pd.read_csv(path)
    st.session_state["final_report"] = None
    st.session_state["chat_agent"] = None
    st.session_state["chat_history"] = []


tab_config, tab_quality, tab_ethics, tab_chat = st.tabs(
    [
        "📁 Cargar y Configurar",
        "🔍 Diagnóstico de Calidad (Nivel 1)",
        "⚖️ Auditoría Ética (Nivel 2)",
        "💬 Chat sobre el Reporte",
    ]
)

# ============================================================================
# TAB 1: Carga + configuración + ejecución
# ============================================================================
with tab_config:
    st.subheader("1. Cargar dataset")
    col_upload, col_demo = st.columns([2, 1])

    with col_upload:
        uploaded = st.file_uploader("Sube un CSV", type=["csv"])
        if uploaded is not None:
            tmp_dir = Path(tempfile.mkdtemp(prefix="ethical_audit_ui_"))
            tmp_path = tmp_dir / uploaded.name
            tmp_path.write_bytes(uploaded.getvalue())
            if st.session_state["dataset_path"] != str(tmp_path):
                _load_dataframe(str(tmp_path))

    with col_demo:
        st.write("")
        st.write("")
        if st.button("Cargar dataset de ejemplo"):
            _load_dataframe(default_dataset_path())

    df = st.session_state["df"]

    if df is None:
        st.info("Sube un CSV o carga el dataset de ejemplo para continuar.")
    else:
        st.success(f"Dataset cargado: {len(df)} filas, {len(df.columns)} columnas.")
        st.dataframe(df.head(20), use_container_width=True)

        st.subheader("2. Mapeo de columnas")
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
            data_source = m1.text_input("Fuente de datos", value=prefill.get("data_source", uploaded.name if uploaded else "dataset.csv"))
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
                st.session_state["chat_history"] = []
                st.success("Auditoría completada. Revisa la pestaña 'Auditoría Ética (Nivel 2)'.")
            except Exception as exc:  # noqa: BLE001 - la UI debe degradar con un mensaje legible
                st.error(f"No se pudo ejecutar la auditoría: {exc}")

# ============================================================================
# TAB 2: Diagnóstico de calidad (Nivel 1) -- independiente del grafo ético
# ============================================================================
with tab_quality:
    st.subheader("Diagnóstico de Calidad de Datos (Nivel 1)")
    st.caption(
        "Motor de reglas deterministas que diagnostica y SUGIERE tratamientos de "
        "limpieza -- no los ejecuta (Human-in-the-Loop). Disponible en cuanto se "
        "carga un CSV, sin necesidad de correr la auditoría ética."
    )
    df = st.session_state["df"]
    if df is None:
        st.info("Sube un CSV en la pestaña 'Cargar y Configurar' para ver este diagnóstico.")
    else:
        reports = DataCleaningAdvisor().analyze(df)
        health_matrix = DataCleaningAdvisor().to_health_matrix(reports)
        st.dataframe(health_matrix, use_container_width=True)

        st.markdown("**Justificación por columna**")
        for r in reports:
            with st.expander(f"{r.column} — {r.diagnosis}"):
                st.write(r.justification)
                st.write(f"- Sugerencia de imputación: {r.imputation_suggestion}")
                st.write(f"- Sugerencia de outliers: {r.outlier_suggestion}")

# ============================================================================
# TAB 3: Auditoría ética (Nivel 2) -- gráficas + tabla + expandibles
# ============================================================================
with tab_ethics:
    st.subheader("Auditoría Ética (Nivel 2)")
    final_report = st.session_state["final_report"]
    if final_report is None:
        st.info("Ejecuta la auditoría desde la pestaña 'Cargar y Configurar' para ver resultados.")
    else:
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

# ============================================================================
# TAB 4: Chat sobre el reporte
# ============================================================================
with tab_chat:
    st.subheader("Chat sobre el Reporte")
    final_report = st.session_state["final_report"]

    if final_report is None:
        st.info("Ejecuta una auditoría primero para poder conversar sobre su reporte.")
    elif not is_llm_available():
        st.warning(
            "El chat requiere una clave `ANTHROPIC_API_KEY` configurada en un archivo "
            "`.env` (copia `.env.example` a `.env` y completa el valor) para habilitarse."
        )
    else:
        if st.session_state["chat_agent"] is None:
            st.session_state["chat_agent"] = ReportChatAgent(final_report)
            st.session_state["chat_history"] = []

        for role, content in st.session_state["chat_history"]:
            with st.chat_message(role):
                st.write(content)

        question = st.chat_input("Pregunta algo sobre este reporte de auditoría...")
        if question:
            st.session_state["chat_history"].append(("user", question))
            with st.chat_message("user"):
                st.write(question)
            try:
                answer = st.session_state["chat_agent"].ask(question)
            except Exception as exc:  # noqa: BLE001
                answer = f"No se pudo obtener respuesta del LLM: {exc}"
            st.session_state["chat_history"].append(("assistant", answer))
            with st.chat_message("assistant"):
                st.write(answer)
