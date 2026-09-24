"""Motor de Diagnóstico y Recomendación Estadística de Limpieza de Datos.

Implementa la Capa Base / Nivel 1 descrita en el capítulo de metodología del
trabajo de grado: un motor de reglas deterministas que INSPECCIONA un
DataFrame y SUGIERE tratamientos de limpieza (imputación, tratamiento de
outliers), sin ejecutarlos ni modificar el dataset -- principio
Human-in-the-Loop. La ejecución del tratamiento es siempre una decisión y
acción del analista de dominio, no de este módulo.

Este motor es deliberadamente un conjunto de reglas sobre umbrales
documentados (no un modelo estadístico ni un LLM), por la misma razón que
rige `classify_risk_level` en el resto del sistema: una recomendación de
limpieza debe ser reproducible y auditable sin reentrenar ni invocar un
servicio externo.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
from scipy import stats

# --- Umbrales de la Matriz de Criterios Estadísticos (ver capítulo de
# metodología, Sección 1.2) -- se declaran como constantes de módulo, no
# "mágicas" dentro de las funciones, para que sean citables y auditables
# directamente desde el documento de tesis.

# 1.2.1 Imputación numérica: frontera entre "aproximadamente simétrico"
# (Media) y "asimétrico" (Mediana). Bulmer (1979): |sesgo| < 0.5 se
# considera aproximadamente simétrico.
SKEWNESS_SYMMETRIC_THRESHOLD = 0.5

# 1.2.2 Criticidad de nulos.
NULLS_CRITICAL_THRESHOLD = 0.50  # > 50% -> sugerir evaluar eliminación de columna
NULLS_LOW_IMPACT_THRESHOLD = 0.05  # < 5% -> imputación simple segura

# 1.2.3 Outliers.
IQR_MULTIPLIER = 1.5
ZSCORE_THRESHOLD = 3.0
# Proporción de outliers por debajo de la cual se sugiere Winsorización
# (acotamiento) en vez de marcar la columna para revisión manual de dominio.
OUTLIER_WINSORIZE_MAX_RATIO = 0.05

# Cardinalidad relativa (nunique / n_filas) por encima de la cual una
# columna se trata como cuasi-identificador/ID (ninguna imputación tiene
# sentido semántico) en vez de como categórica de baja cardinalidad (Moda).
HIGH_CARDINALITY_RATIO_THRESHOLD = 0.95


@dataclass(frozen=True)
class ColumnHealthReport:
    """
    Diagnóstico estructurado de UNA columna -- unidad atómica del Reporte de
    Salud del Dataset (Fase 3). Es inmutable porque representa una medición
    ya tomada, igual que `AgentCommunicationMessage` en la ontología de
    auditoría ética del resto del proyecto.
    """

    column: str
    dtype: str
    nulls_pct: float
    skewness: Optional[float]
    kurtosis: Optional[float]
    cardinality_ratio: float
    outliers_iqr_count: int
    outliers_zscore_count: int
    diagnosis: str
    imputation_suggestion: str
    outlier_suggestion: str
    justification: str


class DataCleaningAdvisor:
    """
    Motor de diagnóstico y recomendación estadística de limpieza (Nivel 1).

    `.analyze(df)` es el único método público: recibe un DataFrame, lo
    inspecciona columna por columna SIN modificarlo (no hay ningún método
    que mute `df` en esta clase -- por diseño, un `DataCleaningAdvisor` no
    puede limpiar datos, solo diagnosticarlos), y devuelve una lista de
    reportes estructurados más un DataFrame de resumen listo para adjuntar
    como evidencia de auditoría.
    """

    def analyze(self, df: pd.DataFrame) -> list[ColumnHealthReport]:
        """
        Diagnostica cada columna de `df` y devuelve un reporte por columna.

        No se recibe ni se produce ninguna copia mutada de `df`: esta
        función es de solo lectura sobre el DataFrame de entrada, reflejando
        el principio Human-in-the-Loop -- el software diagnostica, el
        analista decide y ejecuta.
        """
        return [self._analyze_column(df, column) for column in df.columns]

    def to_health_matrix(self, reports: list[ColumnHealthReport]) -> pd.DataFrame:
        """
        Convierte los reportes de `.analyze()` en la Matriz/Reporte de Salud
        del Dataset (Fase 3): una fila por columna, lista para inspección
        humana o para anexarse como evidencia en el documento de auditoría.
        """
        return pd.DataFrame(
            [
                {
                    "Columna": r.column,
                    "Tipo_Dato": r.dtype,
                    "Nulos_pct": round(r.nulls_pct * 100, 2),
                    "Asimetria": r.skewness,
                    "Outliers_count": r.outliers_iqr_count,
                    "Diagnostico": r.diagnosis,
                    "Sugerencia_Imputacion": r.imputation_suggestion,
                    "Sugerencia_Outliers": r.outlier_suggestion,
                }
                for r in reports
            ]
        )

    # ------------------------------------------------------------------ #
    # Fase 1: Profiling y Evaluación Estadística
    # ------------------------------------------------------------------ #

    def _analyze_column(self, df: pd.DataFrame, column: str) -> ColumnHealthReport:
        """
        Ejecuta el pipeline de diagnóstico completo (Fase 1: profiling
        estadístico -> Fase 2: motor de reglas de sugerencia) para UNA sola
        columna y ensambla el `ColumnHealthReport` final.

        Las estadísticas de forma (asimetría/curtosis) y los conteos de
        outliers solo se calculan si la columna es numérica Y tiene al menos
        3 valores no nulos con desviación estándar > 0 -- `stats.skew`/
        `stats.zscore` no están bien definidos (o son triviales/indefinidos)
        con menos datos o varianza nula, así que se dejan como `None`/0 en
        vez de forzar un cálculo sin sentido estadístico.

        El campo `diagnosis` del reporte solo refleja el caso de nulos
        críticos (columna candidata a eliminación); en cualquier otro caso
        se reporta "OK" porque el diagnóstico detallado (qué imputar, qué
        hacer con outliers) ya vive en `imputation_suggestion`/
        `outlier_suggestion`/`justification` -- no tendría sentido
        duplicarlo en un único campo de texto libre.
        """
        series = df[column]
        nulls_pct = float(series.isna().mean())
        cardinality_ratio = float(series.nunique(dropna=True) / len(series)) if len(series) else 0.0
        is_numeric = pd.api.types.is_numeric_dtype(series)

        skewness: Optional[float] = None
        kurtosis: Optional[float] = None
        outliers_iqr_count = 0
        outliers_zscore_count = 0

        if is_numeric:
            non_null = series.dropna()
            if len(non_null) >= 3 and non_null.std(ddof=0) > 0:
                skewness = float(stats.skew(non_null))
                kurtosis = float(stats.kurtosis(non_null))
                outliers_iqr_count = self._count_outliers_iqr(non_null)
                outliers_zscore_count = self._count_outliers_zscore(non_null)

        # ------------------------------------------------------------ #
        # Fase 2: Motor de Reglas de Sugerencia
        # ------------------------------------------------------------ #
        null_diagnosis, null_action = self._diagnose_nulls(nulls_pct)
        imputation_suggestion, imputation_reason = self._suggest_imputation(
            is_numeric=is_numeric,
            nulls_pct=nulls_pct,
            skewness=skewness,
            cardinality_ratio=cardinality_ratio,
        )
        outlier_suggestion, outlier_reason = self._suggest_outlier_treatment(
            is_numeric=is_numeric,
            skewness=skewness,
            outliers_iqr_count=outliers_iqr_count,
            outliers_zscore_count=outliers_zscore_count,
            n_rows=len(series),
        )

        diagnosis = null_diagnosis if null_action == "eliminar_columna" else "OK"
        justification = self._build_justification(
            column=column,
            nulls_pct=nulls_pct,
            skewness=skewness,
            outliers_iqr_count=outliers_iqr_count,
            n_rows=len(series),
            imputation_suggestion=imputation_suggestion,
            outlier_suggestion=outlier_suggestion,
        )

        return ColumnHealthReport(
            column=column,
            dtype=str(series.dtype),
            nulls_pct=nulls_pct,
            skewness=skewness,
            kurtosis=kurtosis,
            cardinality_ratio=cardinality_ratio,
            outliers_iqr_count=outliers_iqr_count,
            outliers_zscore_count=outliers_zscore_count,
            diagnosis=diagnosis,
            imputation_suggestion=imputation_suggestion,
            outlier_suggestion=outlier_suggestion,
            justification=justification,
        )

    @staticmethod
    def _count_outliers_iqr(non_null: pd.Series) -> int:
        """
        Regla 1.2.3: outlier si el valor cae fuera de
        [Q1 - 1.5*IQR, Q3 + 1.5*IQR]. Robusto porque los cuartiles no se
        distorsionan por los propios outliers (a diferencia de media/desvío).
        """
        q1, q3 = non_null.quantile(0.25), non_null.quantile(0.75)
        iqr = q3 - q1
        lower_bound = q1 - IQR_MULTIPLIER * iqr
        upper_bound = q3 + IQR_MULTIPLIER * iqr
        return int(((non_null < lower_bound) | (non_null > upper_bound)).sum())

    @staticmethod
    def _count_outliers_zscore(non_null: pd.Series) -> int:
        """
        Regla 1.2.3: outlier si |z| > 3. Se reporta siempre (junto al conteo
        IQR) para trazabilidad, aunque el criterio RECOMENDADO por columna
        (ver `_suggest_outlier_treatment`) dependa de su asimetría.
        """
        z_scores = np.abs(stats.zscore(non_null, ddof=0))
        return int((z_scores > ZSCORE_THRESHOLD).sum())

    @staticmethod
    def _diagnose_nulls(nulls_pct: float) -> tuple[str, str]:
        """Matriz de criticidad de nulos (Sección 1.2.2)."""
        if nulls_pct > NULLS_CRITICAL_THRESHOLD:
            return (
                f"CRÍTICO: {nulls_pct:.1%} de nulos (> 50%) -- evaluar eliminación de la columna.",
                "eliminar_columna",
            )
        if nulls_pct >= NULLS_LOW_IMPACT_THRESHOLD:
            return (
                f"REVISAR: {nulls_pct:.1%} de nulos (5%-50%) -- investigar patrón de ausencia "
                "(MCAR/MAR/MNAR) antes de imputar.",
                "investigar_patron",
            )
        return f"Nulos bajo control ({nulls_pct:.1%}, < 5%).", "imputacion_simple"

    def _suggest_imputation(
        self,
        *,
        is_numeric: bool,
        nulls_pct: float,
        skewness: Optional[float],
        cardinality_ratio: float,
    ) -> tuple[str, str]:
        """Matriz de criterios de imputación (Sección 1.2.1)."""
        if nulls_pct == 0:
            return "N/A", "Sin valores nulos."

        if nulls_pct > NULLS_CRITICAL_THRESHOLD:
            return (
                "EVALUAR ELIMINACIÓN DE COLUMNA",
                f"{nulls_pct:.1%} de nulos supera el umbral crítico ({NULLS_CRITICAL_THRESHOLD:.0%}): "
                "cualquier imputación introduciría más ruido sintético que señal real.",
            )

        if not is_numeric:
            # La cardinalidad casi-única solo es indicio de "identificador" en
            # columnas NO numéricas (ID, email, etc.): una variable numérica
            # CONTINUA (ej. estatura, ingreso) tiene naturalmente ~100% de
            # valores distintos sin ser un identificador -- por eso este
            # chequeo nunca se aplica cuando `is_numeric` es True.
            if cardinality_ratio >= HIGH_CARDINALITY_RATIO_THRESHOLD:
                return (
                    "NO IMPUTAR (posible identificador único)",
                    f"Cardinalidad relativa de {cardinality_ratio:.1%} sugiere un identificador "
                    "(ID, email, etc.): ninguna imputación estadística tiene sentido semántico aquí.",
                )
            return (
                "MODA",
                "Variable categórica: la media/mediana no tienen interpretación válida sobre "
                "variables nominales/ordinales.",
            )

        if skewness is None:
            return (
                "MEDIANA (conservador)",
                "No fue posible estimar la asimetría (varianza nula o muestra insuficiente); "
                "se recomienda el estimador más robusto por defecto.",
            )

        if abs(skewness) < SKEWNESS_SYMMETRIC_THRESHOLD:
            return (
                "MEDIA",
                f"Distribución aproximadamente simétrica (asimetría={skewness:.2f}, "
                f"|asimetría| < {SKEWNESS_SYMMETRIC_THRESHOLD}): la media es un estimador "
                "insesgado y eficiente de la tendencia central.",
            )
        return (
            "MEDIANA",
            f"Distribución asimétrica (asimetría={skewness:.2f}, "
            f"|asimetría| >= {SKEWNESS_SYMMETRIC_THRESHOLD}): la media se distorsiona por la "
            "cola larga; la mediana es robusta (punto de ruptura del 50%).",
        )

    def _suggest_outlier_treatment(
        self,
        *,
        is_numeric: bool,
        skewness: Optional[float],
        outliers_iqr_count: int,
        outliers_zscore_count: int,
        n_rows: int,
    ) -> tuple[str, str]:
        """Matriz de criterios de outliers (Sección 1.2.3)."""
        if not is_numeric or n_rows == 0:
            return "N/A", "No aplica a variables no numéricas."

        recommended_criterion = "Z-Score" if (skewness is not None and abs(skewness) < SKEWNESS_SYMMETRIC_THRESHOLD) else "IQR"
        outliers_count = outliers_zscore_count if recommended_criterion == "Z-Score" else outliers_iqr_count

        if outliers_count == 0:
            return "N/A", f"No se detectaron outliers por criterio {recommended_criterion}."

        outlier_ratio = outliers_count / n_rows
        if outlier_ratio < OUTLIER_WINSORIZE_MAX_RATIO:
            return (
                "WINSORIZACIÓN (acotamiento IQR)",
                f"Se detectaron {outliers_count} outliers ({outlier_ratio:.1%} de las filas) por "
                f"criterio {recommended_criterion}: proporción baja y dispersa -- se sugiere acotar "
                "a los límites de tolerancia en vez de eliminar filas, preservando el tamaño muestral.",
            )
        return (
            "RETENER Y MARCAR (investigar contexto de dominio)",
            f"Se detectaron {outliers_count} outliers ({outlier_ratio:.1%} de las filas) por "
            f"criterio {recommended_criterion}: proporción alta/concentrada -- puede reflejar un "
            "subgrupo real (no ruido); se sugiere revisión del analista antes de cualquier tratamiento.",
        )

    @staticmethod
    def _build_justification(
        *,
        column: str,
        nulls_pct: float,
        skewness: Optional[float],
        outliers_iqr_count: int,
        n_rows: int,
        imputation_suggestion: str,
        outlier_suggestion: str,
    ) -> str:
        """
        Ensambla la oración de justificación en lenguaje natural (ver
        ejemplo de la propuesta: "Columna 'Salario': Asimetría alta...").

        Se construye por plantilla (no por LLM) para que la trazabilidad de
        la recomendación sea 100% reproducible a partir de las métricas
        calculadas en Fase 1 -- consistente con el resto del sistema, donde
        el nivel de riesgo/diagnóstico nunca depende de un LLM.
        """
        parts = [f"Columna '{column}':"]

        if skewness is not None:
            magnitude = "alta" if abs(skewness) >= SKEWNESS_SYMMETRIC_THRESHOLD else "baja"
            parts.append(f"Asimetría {magnitude} ({skewness:.2f})")

        if nulls_pct > 0:
            parts.append(f"y {nulls_pct:.1%} de nulos.")
        else:
            parts.append("sin nulos.")

        if imputation_suggestion not in ("N/A",):
            parts.append(f"Se RECOMIENDA tratar los nulos con {imputation_suggestion}.")

        if outliers_iqr_count > 0 and outlier_suggestion != "N/A":
            outlier_ratio = outliers_iqr_count / n_rows if n_rows else 0.0
            parts.append(
                f"Se detectaron {outliers_iqr_count} outliers ({outlier_ratio:.1%}); "
                f"se SUGIERE {outlier_suggestion}."
            )

        return " ".join(parts)
