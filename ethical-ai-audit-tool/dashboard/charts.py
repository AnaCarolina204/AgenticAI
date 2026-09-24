"""Gráficas Plotly del dashboard (`app.py`) -- paleta fija, sin lógica de negocio.

Los colores están fijados a los valores validados en la sesión de diseño
(no se reinventan aquí): colores de ESTADO para nivel de riesgo (reservados,
nunca reusados para otra cosa) y colores CATEGÓRICOS fijos para los 4
pilares (orden fijo, nunca reasignados/ciclados). Cada gráfica evita
doble-eje y colores cíclicos, y siempre acompaña el color con una etiqueta
de texto -- nunca color como único portador de significado.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

# --- Colores de ESTADO por nivel de riesgo (reservados) --------------------
RISK_COLORS: dict[str, str] = {
    "LOW": "#0ca30c",
    "MEDIUM": "#fab219",
    "HIGH": "#ec835a",
    "CRITICAL": "#d03b3b",
}

# --- Colores CATEGÓRICOS fijos por pilar (orden fijo) -----------------------
PILLAR_COLORS: dict[str, str] = {
    "FAIRNESS": "#2a78d6",
    "PRIVACY": "#eb6834",
    "ACCOUNTABILITY": "#1baf7a",
    "TRANSPARENCY": "#eda100",
}

PILLAR_ORDER = ["FAIRNESS", "PRIVACY", "ACCOUNTABILITY", "TRANSPARENCY"]

_NEUTRAL_COLOR = "#9aa0a6"  # nivel de riesgo desconocido/no evaluado


def risk_color(risk_level: str | None) -> str:
    """
    Color de estado (hex) para un `risk_level` dado.

    Parámetros:
        risk_level: nivel de riesgo tal como llega del reporte (típicamente
            "LOW"/"MEDIUM"/"HIGH"/"CRITICAL", pero se normaliza con
            `.upper()` por si llega en otro casing). Puede ser `None` o
            cadena vacía si el hallazgo no tiene un riesgo asignado.

    Devuelve: el hex de `RISK_COLORS` correspondiente, o `_NEUTRAL_COLOR`
    (gris) si `risk_level` es falsy o no coincide con ninguna clave
    conocida -- fallback explícito para que un valor inesperado nunca
    rompa el render de un gráfico, solo lo pinte en gris neutro.
    """
    if not risk_level:
        return _NEUTRAL_COLOR
    return RISK_COLORS.get(str(risk_level).upper(), _NEUTRAL_COLOR)


def build_risk_by_dimension_chart(risk_by_dimension: dict[str, str]) -> go.Figure:
    """
    Barra horizontal: una barra por pilar evaluado, coloreada por SU nivel de
    riesgo (color de estado, no el categórico del pilar -- aquí lo que
    importa comunicar es la severidad, no distinguir series). La etiqueta de
    riesgo se anota directamente sobre la barra: el color nunca es el único
    portador de la información.
    """
    # Parámetro `risk_by_dimension`: dict {nombre_de_pilar: nivel_de_riesgo}
    # tal como viene en `final_report["risk_by_dimension"]`. Se recorre en
    # `PILLAR_ORDER` (orden fijo, no el orden de inserción del dict) para que
    # el orden de las barras sea siempre el mismo entre auditorías -- si
    # llegara un pilar desconocido no listado en `PILLAR_ORDER`, el `or`
    # de abajo cae a las claves del dict tal cual, para no perder datos.
    # Devuelve: una `go.Figure` de Plotly lista para `st.plotly_chart`.
    dims = [d for d in PILLAR_ORDER if d in risk_by_dimension] or list(risk_by_dimension.keys())
    levels = [str(risk_by_dimension[d]) for d in dims]
    colors = [risk_color(level) for level in levels]

    fig = go.Figure(
        go.Bar(
            x=[1] * len(dims),
            y=[d.title() for d in dims],
            orientation="h",
            marker_color=colors,
            text=levels,
            textposition="inside",
            insidetextanchor="middle",
            textfont=dict(color="white", size=14),
            hovertemplate="%{y}: %{text}<extra></extra>",
        )
    )
    fig.update_layout(
        title="Riesgo por pilar / dimensión",
        xaxis=dict(visible=False, range=[0, 1]),
        yaxis=dict(title=None, autorange="reversed"),
        showlegend=False,
        height=320,
        margin=dict(l=10, r=10, t=50, b=10),
    )
    return fig


def build_completeness_chart(health_matrix: pd.DataFrame) -> go.Figure:
    """
    Barra horizontal de completitud (%) por columna, una barra por columna de
    `to_health_matrix()`. Reutiliza los mismos colores de ESTADO que el resto
    del dashboard (`RISK_COLORS`) en vez de inventar una paleta nueva: una
    columna con completitud baja se pinta con el mismo rojo que un riesgo
    CRITICAL, alta con el mismo verde que LOW -- consistente con la
    convención "el color siempre es un nivel de severidad, nunca una serie
    categórica arbitraria" del resto de `charts.py`.
    """
    # Parámetro `health_matrix`: DataFrame producido por
    # `DataCleaningAdvisor.to_health_matrix()`, con al menos las columnas
    # "Columna" (nombre) y "Nulos_pct" (porcentaje de nulos, 0-100).
    # Se ordena ascendente por nulos (menor a mayor) para que Plotly, al
    # dibujar barras horizontales de abajo hacia arriba por defecto, muestre
    # primero (abajo) la columna con más nulos/menos completitud -- así el
    # ojo detecta rápido los peores casos. Devuelve: una `go.Figure` de Plotly.
    df = health_matrix.sort_values("Nulos_pct", ascending=True)
    completeness = 100 - df["Nulos_pct"]

    def _status_color(pct_complete: float) -> str:
        if pct_complete >= 95:
            return RISK_COLORS["LOW"]
        if pct_complete >= 80:
            return RISK_COLORS["MEDIUM"]
        if pct_complete >= 50:
            return RISK_COLORS["HIGH"]
        return RISK_COLORS["CRITICAL"]

    colors = [_status_color(v) for v in completeness]

    fig = go.Figure(
        go.Bar(
            x=completeness,
            y=df["Columna"],
            orientation="h",
            marker_color=colors,
            text=[f"{v:.1f}%" for v in completeness],
            textposition="outside",
            hovertemplate="%{y}: %{x:.1f}%% completo<extra></extra>",
        )
    )
    fig.update_layout(
        title="Completitud por columna",
        xaxis=dict(title="% completo", range=[0, 105]),
        yaxis=dict(title=None),
        showlegend=False,
        height=max(240, 32 * len(df)),
        margin=dict(l=10, r=10, t=50, b=10),
    )
    return fig


def findings_to_dataframe(findings: list[dict]) -> pd.DataFrame:
    """Aplana `findings` (lista de `AgentCommunicationMessage` serializados) a una tabla."""
    # Parámetro `findings`: lista de dicts (cada uno la serialización de un
    # `AgentCommunicationMessage`, ver `ethical_audit/agents/common.py`).
    # Se seleccionan solo los campos relevantes para la tabla de la UI
    # (se descartan otros como `reasoning_chain`, mostrado aparte). Devuelve:
    # un `pd.DataFrame` con columnas en español, listo para `st.dataframe`.
    rows = []
    for f in findings:
        rows.append(
            {
                "Dimensión": f.get("ethical_dimension"),
                "Métrica": f.get("metric_name"),
                "Valor": f.get("metric_value"),
                "Umbral de referencia": f.get("reference_threshold"),
                "Riesgo": f.get("risk_level"),
                "Descripción": f.get("description"),
            }
        )
    return pd.DataFrame(rows)


def style_findings_table(df: pd.DataFrame):
    """
    Aplica los colores de estado como fondo de celda de la columna 'Riesgo'.

    Parámetro `df`: el DataFrame devuelto por `findings_to_dataframe`, que
    debe tener una columna 'Riesgo' -- se reutiliza `risk_color` para que la
    tabla use exactamente la misma paleta que los gráficos de barras, en vez
    de que Streamlit elija colores automáticos inconsistentes con el resto
    del dashboard.

    Devuelve: un `pandas.io.formats.style.Styler` (no un DataFrame), que es
    lo que `st.dataframe`/`st.table` esperan para render con estilos CSS
    por celda.
    """

    def _color_cell(value: str) -> str:
        return f"background-color: {risk_color(value)}; color: white; font-weight: 600;"

    return df.style.map(_color_cell, subset=["Riesgo"])
