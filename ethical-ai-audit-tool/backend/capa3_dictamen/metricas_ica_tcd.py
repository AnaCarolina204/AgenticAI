"""Métricas de la tesis: ICA (Índice de Coincidencia de Auditoría) y TCD (Tasa de Cobertura de Dimensiones).

    ICA  pruebas CONCLUYENTES reprobadas en la Capa 2 que la Capa 1 había previsto / total de reprobadas × 100 (100.0 si no hubo reprobadas).
         Una prueba no concluyente no es una reprobación: la Capa 2 le pone `cumple_criterio=False` por construcción y aquí se excluye a propósito.
         Es un indicador PROVISIONAL: la coincidencia interna entre capas, no el acierto frente a una validación experta.
    TCD  dimensiones realmente evaluadas / 4 × 100.
"""
from __future__ import annotations

from typing import Optional

from ..capa2_verificadores.cuantitativa.evaluador_cuantitativo import ReporteCapa2Cuantitativo, ResultadoMetricaSesgo, clasificar_prueba
from ..esquemas.dictamen import _Plan1

# Convenciones (no las fija la especificación de forma única: están aquí para poder cambiarlas)
IDC_PREVISTO = 50  # un IDC >= 50 (o un riesgo de medición no BAJO) cuenta como «la Capa 1 previó sesgo en la etiqueta»
SUBTIPOS_PREVEN_FALTANTES = ("MEDICION_DIFERENCIAL", "RUI_ETIQUETA")  # RUI_ETIQUETA no existe en la Capa 1 actual; se acepta si llega
DIMENSIONES = ("Equidad", "Transparencia", "Responsabilidad", "Privacidad")
# Alcance declarado del proyecto (marco de Hoyos): se especializa en «Detección y mitigación de sesgos» (Equidad) y «Privacidad diferencial y
# anonimización» (Privacidad). Transparencia (explicabilidad) y Responsabilidad (gobernanza) son trabajo futuro: ningún agente las evalúa con
# datos, así que NO cuentan en el TCD aunque Y*, Y y la clasificación legal estén declarados (eso es contexto, no una evaluación).
DIMENSIONES_EN_ALCANCE = ("Equidad", "Privacidad")
DIMENSIONES_FUERA_DE_ALCANCE = tuple(d for d in DIMENSIONES if d not in DIMENSIONES_EN_ALCANCE)


def _familia(prueba: str) -> Optional[str]:
    """DIR, SPD, PROXY o FALTANTES según el nombre de la prueba de la Capa 2 (None si no se reconoce)."""
    familias = clasificar_prueba(prueba)
    for candidata in ("PROXY", "FALTANTES", "DIR", "SPD"):
        if candidata in familias:
            return candidata
    return None


def _reprobadas(reporte: ReporteCapa2Cuantitativo) -> list[ResultadoMetricaSesgo]:
    """Reprobaciones REALES: pruebas concluyentes que no cumplen. Una no concluyente no es una reprobación."""
    return [r for r in reporte.evaluaciones_sesgo if r.concluyente and not r.cumple_criterio]


def calcular_ica(plan: _Plan1, reporte: ReporteCapa2Cuantitativo) -> tuple[float, list[str]]:
    """(ICA, detalle). Previsión por familia de prueba:

    DIR / SPD    la Capa 1 previó sesgo en la etiqueta: IDC >= 50 o riesgo de medición distinto de BAJO.
    PROXY        la columna evaluada está en `proxies_sospechosas`.
    FALTANTES    se detectó MEDICION_DIFERENCIAL o RUI_ETIQUETA.
    (otras)      no se puede decir que se previeran: cuentan como no previstas.
    """
    sesgo = plan.evaluacion_sesgo_medicion
    proxies = {p.variable for p in plan.atributos_y_proxies_identificados.proxies_sospechosas}
    prevision_etiqueta = sesgo.idc >= IDC_PREVISTO or sesgo.nivel_riesgo.upper() != "BAJO"
    subtipos_faltantes = [s for s in sesgo.subtipos_sesgo_detectados if s in SUBTIPOS_PREVEN_FALTANTES]

    reprobadas = _reprobadas(reporte)
    detalle: list[str] = []
    previstas = 0
    for r in reprobadas:
        familia = _familia(r.prueba)
        if familia in ("DIR", "SPD"):
            prevista = prevision_etiqueta
            motivo = f"IDC {sesgo.idc} y riesgo de medición {sesgo.nivel_riesgo}" + (" (previsto)" if prevista else " (no previsto: IDC < 50 y riesgo BAJO)")
        elif familia == "PROXY":
            prevista = r.variable_evaluada in proxies
            motivo = f"«{r.variable_evaluada}» " + ("estaba en proxies_sospechosas" if prevista else "no estaba en proxies_sospechosas")
        elif familia == "FALTANTES":
            prevista = bool(subtipos_faltantes)
            motivo = ("subtipo detectado: " + ", ".join(subtipos_faltantes)) if prevista else "no se detectó MEDICION_DIFERENCIAL ni RUI_ETIQUETA"
        else:
            prevista, motivo = False, "tipo de prueba sin regla de previsión"
        previstas += prevista
        detalle.append(f"{r.prueba} · {r.variable_evaluada} ~ {r.atributo_sensible}: {'PREVISTA' if prevista else 'NO PREVISTA'} — {motivo}.")

    ica = 100.0 if not reprobadas else round(100.0 * previstas / len(reprobadas), 2)
    if not reprobadas:
        detalle.append("Ninguna prueba concluyente reprobada: el ICA es 100.0 por definición.")
    return ica, detalle


def calcular_tcd(plan: _Plan1, reporte: ReporteCapa2Cuantitativo) -> tuple[float, list[str]]:
    """(TCD, dimensiones cubiertas). Una dimensión cuenta solo si el sistema la EVALUÓ con datos, no si solo estaba prevista ni si solo
    está declarada en el contexto. El denominador sigue siendo 4 (propuesta); el máximo posible es el 50 % del alcance declarado.

    Equidad     al menos una prueba de sesgo CONCLUYENTE en la Capa 2 (una no concluyente no evaluó nada).
    Privacidad  k-anonimato evaluado (riesgo distinto de NO_EVALUABLE).
    Transparencia y Responsabilidad quedan fuera del alcance del proyecto (trabajo futuro) y no suman.
    """
    cubiertas = {
        "Equidad": any(r.concluyente for r in reporte.evaluaciones_sesgo),
        "Privacidad": reporte.evaluacion_privacidad.riesgo_reidentificacion != "NO_EVALUABLE",
    }
    evaluadas = [d for d in DIMENSIONES if cubiertas.get(d, False)]
    return round(100.0 * len(evaluadas) / len(DIMENSIONES), 2), evaluadas
