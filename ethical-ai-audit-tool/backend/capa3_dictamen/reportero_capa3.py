"""Capa 3 (Visualización, Reportes y Métricas) de la auditoría de IA ética previa al entrenamiento.

Consolida el plan cualitativo de la Capa 1 y el reporte cuantitativo de la Capa 2 en un dictamen de gobernanza:
estado global, resumen ejecutivo, dos métricas de la tesis (ICA y TCD), el *Datasheet for Datasets* en Markdown y las
acciones recomendadas. Es 100 % determinista: sin LLM, sin red y sin fecha ni reloj dentro del documento, de modo que
las mismas entradas producen siempre el mismo dictamen (la latencia la mide quien orquesta el pipeline y entra como dato).

Métricas:
    ICA  Índice de Coincidencia de Auditoría = pruebas CONCLUYENTES reprobadas en la Capa 2 que la Capa 1 había
         previsto / total de reprobadas × 100 (100.0 si no hubo reprobadas). Una prueba no concluyente no es una
         reprobación: la Capa 2 le pone `cumple_criterio=False` por construcción y aquí se excluye a propósito.
    TCD  Tasa de Cobertura de Dimensiones = dimensiones realmente evaluadas / 4 × 100.

Estado global (se queda con el más grave de los componentes):
    REPROBADO              la Capa 2 reprobó, o el riesgo de reidentificación es CRÍTICO
    INCOMPLETO_CON_ALERTAS la Capa 2 quedó incompleta o sin pruebas, la privacidad es ALTO o no evaluable, o la
                           clasificación legal de la Capa 1 es NO_DETERMINABLE
    APROBADO               ninguno de los anteriores
La especificación solo pide heredar el estado de la Capa 2; las otras tres reglas evitan emitir «APROBADO» con un riesgo
de privacidad crítico o con partes del análisis sin evaluar.

Uso:
    python -m backend.capa3_dictamen.reportero_capa3      # ejemplo sintético
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, Optional

# Las piezas viven en su propio módulo; se reexportan aquí con los mismos nombres de siempre para no romper a quien ya importaba de este archivo.
from ..esquemas.dictamen import (  # noqa: F401
    DictamenFinalGobernanza, EntradaInvalidaError, MetricasEvaluacionTesis, _Plan1, _como_dict, _leer_plan, _leer_reporte,
)
from .evaluador_dictamen import K_RECOMENDADO, calcular_estado, cobertura_por_criterios, evaluar_consistencia, _acciones, _resumen_ejecutivo  # noqa: F401
from .formato import _celda, _num, _recortar  # noqa: F401
from .generador_datasheet import renderizar_datasheet, _tabla_pruebas  # noqa: F401
from .metricas_ica_tcd import (  # noqa: F401
    DIMENSIONES, DIMENSIONES_EN_ALCANCE, DIMENSIONES_FUERA_DE_ALCANCE, IDC_PREVISTO, SUBTIPOS_PREVEN_FALTANTES, _familia, _reprobadas, calcular_ica, calcular_tcd,
)

# ---------------------------------------------------------------------------------------------
# Clase principal
# ---------------------------------------------------------------------------------------------

class Capa3ReporteroGobernanza:
    """Consolida las Capas 1 y 2 en un `DictamenFinalGobernanza`. Sin estado: se puede reutilizar."""

    def __init__(self) -> None:
        pass

    def generar_dictamen(
        self, layer1_plan: Dict[str, Any], layer2_report: Dict[str, Any], latencia_segundos: float,
        hallazgos: Optional[list] = None, cobertura: Optional[Dict[str, Any]] = None, declaraciones: Optional[Dict[str, Any]] = None,
    ) -> DictamenFinalGobernanza:
        """`layer1_plan` y `layer2_report` pueden ser dicts (p. ej. `context_analysis['layer1_plan']` y
        `layer2_report` del estado del grafo) o las instancias Pydantic. `latencia_segundos` es el tiempo total
        del pipeline, medido por quien lo orquesta. `hallazgos` (los de los verificadores) y `cobertura` (por criterios, del orquestador raíz) son
        opcionales: si se entregan, el dictamen los contrasta con su estado y añade la segunda lectura del TCD; si no, es idéntico al de siempre."""
        if isinstance(latencia_segundos, bool) or not isinstance(latencia_segundos, (int, float)) or not math.isfinite(latencia_segundos) or latencia_segundos < 0:
            raise EntradaInvalidaError(f"latencia_segundos debe ser un número finito >= 0, no {latencia_segundos!r}.")
        plan, reporte = _leer_plan(layer1_plan), _leer_reporte(layer2_report)

        ica, detalle = calcular_ica(plan, reporte)
        tcd, dimensiones = calcular_tcd(plan, reporte)
        estado = calcular_estado(plan, reporte)
        return DictamenFinalGobernanza(
            estado_global=estado,
            resumen_ejecutivo=_resumen_ejecutivo(plan, reporte, estado, ica, tcd),
            metricas_tesis=MetricasEvaluacionTesis(
                indice_coincidencia_auditoria_ica=ica, tasa_cobertura_dimensiones_tcd=tcd,
                latencia_total_segundos=float(latencia_segundos), dimensiones_evaluadas=dimensiones, dimensiones_fuera_de_alcance=list(DIMENSIONES_FUERA_DE_ALCANCE), detalle_ica=detalle,
                tcd_por_criterios=cobertura_por_criterios(cobertura),
            ),
            datasheet_markdown=renderizar_datasheet(plan, reporte, declaraciones),
            puntos_accion_recomendados=_acciones(plan, reporte, estado),
            consistencia_con_hallazgos=evaluar_consistencia(estado, hallazgos) if hallazgos is not None else None,
        )

    def exportar_json(self, dictamen: DictamenFinalGobernanza, filepath: Path) -> Path:
        """Escribe el dictamen completo como JSON (UTF-8, sin NaN). Crea las carpetas que falten. Devuelve la ruta."""
        ruta = Path(filepath)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(dictamen.model_dump_json(indent=2), encoding="utf-8")
        return ruta

    def exportar_datasheet_markdown(self, dictamen: DictamenFinalGobernanza, filepath: Path) -> Path:
        """Escribe solo el `datasheet_markdown` en un archivo `.md` (UTF-8). Crea las carpetas que falten. Devuelve la ruta."""
        ruta = Path(filepath)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(dictamen.datasheet_markdown, encoding="utf-8")
        return ruta

# ---------------------------------------------------------------------------------------------
# Ejemplo ejecutable
# ---------------------------------------------------------------------------------------------

def _ejemplo() -> tuple[Dict[str, Any], Dict[str, Any]]:
    """Plan de la Capa 1 y reporte de la Capa 2 sintéticos y válidos: la Capa 2 se ejecuta de verdad sobre 100 aspirantes
    sintéticos, así que el reporte trae hallazgos de sesgo y k-anonimato crítico."""
    from ..capa2_verificadores.cuantitativa.evaluador_cuantitativo import Capa2EvaluadorCuantitativo, _dataframe_ejemplo, _plan_ejemplo

    plan = _plan_ejemplo()
    plan["clasificacion_riesgo_eu_ai_act"]["justificacion_legal"] = (
        "Sistemas de IA para determinar el acceso a la educación o evaluar a personas [ReglamentoIAUE.md · ANEXO III]."
    )
    plan["evaluacion_sesgo_medicion"].update(
        constructo_Y_star="Mérito y potencial académico del aspirante",
        fundamentacion_teorica="El promedio de notas simplifica el mérito y arrastra desigualdades de acceso [ISO_24027_Sintesis.md · 3.1].",
    )
    plan["instrucciones_para_capa_2"]["parametros_evaluacion"] = {
        "origen": "DECLARADO", "resultado_favorable": None, "umbral_favorable": 4.0, "grupos_referencia": [], "justificacion": "Declarado por quien audita.",
    }
    reporte = Capa2EvaluadorCuantitativo(_dataframe_ejemplo()).ejecutar_plan_auditoria(plan).model_dump(mode="json")
    return plan, reporte


if __name__ == "__main__":
    plan_ejemplo, reporte_ejemplo = _ejemplo()
    dictamen_ejemplo = Capa3ReporteroGobernanza().generar_dictamen(plan_ejemplo, reporte_ejemplo, latencia_segundos=12.4)
    print("=== DICTAMEN (JSON) ===")
    print(dictamen_ejemplo.model_dump_json(indent=2))
    print("\n=== DATASHEET (Markdown) ===")
    print(dictamen_ejemplo.datasheet_markdown)
