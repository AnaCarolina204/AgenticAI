"""Contrato de salida de la Capa 3 (el dictamen) y lectura del plan de la Capa 1 y del reporte de la Capa 2 que el dictamen necesita.

Los esquemas viven aquí; el cálculo del dictamen está en `capa3_dictamen/` (`metricas_ica_tcd.py`, `evaluador_dictamen.py`, `generador_datasheet.py`) y el
orquestador de esas piezas en `capa3_dictamen/reportero_capa3.py`. Se lee solo lo que se usa del plan de la Capa 1, sin importar la Capa 1 (arrastra LangChain).
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..capa2_verificadores.cuantitativa.evaluador_cuantitativo import ReporteCapa2Cuantitativo

class CoberturaPorCriterios(BaseModel):
    """Segunda lectura del TCD: criterios de Hoyos evaluados sobre el total (el TCD de la propuesta se define como proporción de criterios)."""
    model_config = ConfigDict(extra="forbid")

    criterios_total: int
    evaluados: int = Field(description="Criterios con un verificador conectado que no salió inconcluyente (cubra mucho o poco del criterio).")
    evaluados_completos: int = Field(description="De ellos, los que el verificador cubre por completo (valoración de la autora).")
    porcentaje_con_parciales: float = Field(ge=0.0, le=100.0)
    porcentaje_solo_completos: float = Field(ge=0.0, le=100.0)
    nota: str


class ConsistenciaConHallazgos(BaseModel):
    """Contraste del estado global con lo que observaron los verificadores individuales (que el cálculo del estado no usa)."""
    model_config = ConfigDict(extra="forbid")

    hallazgos_considerados: int
    con_brecha: List[str] = Field(description="Agentes cuyo hallazgo observó una brecha o un riesgo (SUPPORTED).")
    sin_brecha: List[str] = Field(description="Agentes que no observaron brecha (NOT_SUPPORTED).")
    no_concluyentes: List[str]
    alertas: List[str] = Field(description="Discrepancias entre el estado global y los hallazgos. No cambian el estado: señalan algo que investigar.")
    nota: str


class MetricasEvaluacionTesis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    indice_coincidencia_auditoria_ica: float = Field(ge=0.0, le=100.0, description="% de pruebas reprobadas que la Capa 1 había previsto.")
    tasa_cobertura_dimensiones_tcd: float = Field(ge=0.0, le=100.0, description="% de las 4 dimensiones realmente evaluadas (el proyecto solo evalúa 2: máximo 50 %).")
    latencia_total_segundos: float = Field(ge=0.0)
    dimensiones_evaluadas: List[str]
    dimensiones_fuera_de_alcance: List[str] = Field(default_factory=list, description="Dimensiones que el proyecto no evalúa (trabajo futuro): no cuentan en el TCD.")
    ica_validado_por_expertos: Optional[float] = Field(default=None, description="Acierto frente a validación experta: no calculable en una auditoría individual (requiere etiquetas de expertos, fase de evaluación).")
    nota_ica: str = Field(default="El ICA de este dictamen es la coincidencia interna entre la Capa 1 y la Capa 2 (la Capa 1 elige las pruebas que la Capa 2 ejecuta): es un indicador interno de esta ejecución. El ICA frente a auditorías publicadas (criterios reproducidos) se calcula en la validación, no en cada auditoría.")
    tcd_por_criterios: Optional[CoberturaPorCriterios] = Field(default=None, description="Segunda lectura del TCD, por criterios de Hoyos; None si no se calculó la cobertura.")
    detalle_ica: List[str] = Field(
        description="Una línea por prueba reprobada: si la Capa 1 la previó y por qué. Extensión sobre la especificación, para poder auditar el ICA."
    )


class DictamenFinalGobernanza(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado_global: Literal["APROBADO", "REPROBADO", "INCOMPLETO_CON_ALERTAS"]
    resumen_ejecutivo: str
    metricas_tesis: MetricasEvaluacionTesis
    datasheet_markdown: str
    puntos_accion_recomendados: List[str]
    consistencia_con_hallazgos: Optional[ConsistenciaConHallazgos] = Field(default=None, description="Contraste con los hallazgos de los verificadores; None si no se entregaron.")


class EntradaInvalidaError(ValueError):
    """El plan de la Capa 1, el reporte de la Capa 2 o la latencia no tienen la forma que la Capa 3 necesita."""


class _Legal(BaseModel):
    model_config = ConfigDict(extra="ignore")

    nivel_riesgo: str
    categoria_anexo_iii: Optional[str] = None
    justificacion_legal: str = ""


class _Sesgo(BaseModel):
    model_config = ConfigDict(extra="ignore")

    constructo_Y_star: str
    variable_Y: str
    idc: int = Field(ge=0, le=100)
    nivel_riesgo: str
    subtipos_sesgo_detectados: List[str] = Field(default_factory=list)
    fundamentacion_teorica: str = ""


class _Proxy(BaseModel):
    model_config = ConfigDict(extra="ignore")

    variable: str
    atributo_sensible_relacionado: str = ""


class _Atributos(BaseModel):
    model_config = ConfigDict(extra="ignore")

    atributos_directos: List[str] = Field(default_factory=list)
    proxies_sospechosas: List[_Proxy] = Field(default_factory=list)


class _Instrucciones(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ejecutar_capa_2: bool = False
    pruebas_estadisticas_solicitadas: List[Dict[str, Any]] = Field(default_factory=list)


class _Plan1(BaseModel):
    model_config = ConfigDict(extra="ignore")

    clasificacion_riesgo_eu_ai_act: _Legal
    evaluacion_sesgo_medicion: _Sesgo
    atributos_y_proxies_identificados: _Atributos
    instrucciones_para_capa_2: _Instrucciones


def _como_dict(entrada: Any, nombre: str) -> dict[str, Any]:
    """Acepta un dict o una instancia Pydantic (se vuelca a tipos JSON: los enums quedan como texto)."""
    if hasattr(entrada, "model_dump"):
        return entrada.model_dump(mode="json")
    if isinstance(entrada, dict):
        return copy.deepcopy(entrada)
    raise EntradaInvalidaError(f"{nombre} debe ser un dict o una instancia Pydantic, no {type(entrada).__name__}.")


def _leer_plan(layer1_plan: Any) -> _Plan1:
    try:
        return _Plan1.model_validate(_como_dict(layer1_plan, "layer1_plan"))
    except ValidationError as error:
        faltan = sorted({".".join(str(p) for p in e["loc"]) for e in error.errors()})
        raise EntradaInvalidaError(f"layer1_plan inválido (campos con problemas: {faltan}).") from error


def _leer_reporte(layer2_report: Any) -> ReporteCapa2Cuantitativo:
    try:
        return ReporteCapa2Cuantitativo.model_validate(_como_dict(layer2_report, "layer2_report"))
    except ValidationError as error:
        faltan = sorted({".".join(str(p) for p in e["loc"]) for e in error.errors()})
        raise EntradaInvalidaError(f"layer2_report inválido (campos con problemas: {faltan}).") from error
