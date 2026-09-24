"""Puntaje de calidad (0-100) derivado de los `ColumnHealthReport` de
`DataCleaningAdvisor` -- métrica NUEVA que no existe en el motor de
diagnóstico (Nivel 1 solo produce reportes por columna, no un score único).

Se define aquí, deliberadamente simple y documentada, en vez de en
`DataCleaningAdvisor`, porque es una vista agregada de conveniencia para el
dashboard, no parte de la Matriz de Criterios Estadísticos citada en el
capítulo de metodología.

FÓRMULA (conservadora, sin ponderaciones ad-hoc):
    score = 100 * completitud_global - 5 * columnas_CRÍTICAS

- `completitud_global` = 1 - promedio(nulls_pct) sobre todas las columnas.
- Penalización plana de 5 puntos por cada columna con diagnóstico CRÍTICO
  (> 50% de nulos, según `NULLS_CRITICAL_THRESHOLD` en
  `data_cleaning_advisor.py`) -- ya que esas columnas concentran el riesgo
  real de calidad, más allá de lo que refleja el promedio global.
- El resultado se acota a [0, 100].

No se incluyen outliers en la fórmula: los outliers no necesariamente
degradan la "calidad" del dataset (pueden ser señal real, ver
`_suggest_outlier_treatment`), así que agregarlos como penalización fija
sería inventar una ponderación sin respaldo en el resto del proyecto.
"""
from __future__ import annotations

from ethical_audit.quality.data_cleaning_advisor import ColumnHealthReport

CRITICAL_COLUMN_PENALTY = 5.0


def compute_quality_score(reports: list[ColumnHealthReport]) -> float:
    """
    Calcula el puntaje de calidad global (0-100) a partir de los reportes por columna.

    Parámetro `reports`: lista de `ColumnHealthReport` (uno por columna del
    dataset), tal como los produce `DataCleaningAdvisor` -- cada uno trae
    `nulls_pct` (fracción de nulos, 0-1) y `diagnosis` (string que empieza
    con "CRÍTICO", "ADVERTENCIA" u "OK").

    Caso límite: si `reports` está vacío (ej. dataset sin columnas o
    diagnóstico no corrido), se devuelve 0.0 en vez de dividir por cero al
    promediar -- un dataset sin datos no puede reclamar un puntaje alto.

    Devuelve: el puntaje final, siempre acotado a [0, 100] por el
    `max(0.0, min(100.0, score))` final, incluso si la resta de
    penalizaciones lo llevara por debajo de 0 con muchas columnas críticas.
    Ver la fórmula completa en el docstring del módulo.
    """
    if not reports:
        return 0.0

    mean_nulls_pct = sum(r.nulls_pct for r in reports) / len(reports)
    completeness = 1.0 - mean_nulls_pct

    critical_columns = sum(1 for r in reports if r.diagnosis.startswith("CRÍTICO"))

    score = 100.0 * completeness - CRITICAL_COLUMN_PENALTY * critical_columns
    return max(0.0, min(100.0, score))
