"""Capa 2 (Evaluador Cuantitativo) de la auditoría de IA ética previa al entrenamiento.

Recibe el plan de auditoría de la Capa 1 (`OutputLayer1AuditPlan`, como dict o JSON) y el DataFrame limpio, y
devuelve un `ReporteCapa2Cuantitativo` con las evidencias matemáticas. Es 100 % determinista: no llama a
ningún LLM, no usa red y el mismo DataFrame con el mismo plan produce siempre el mismo reporte.

Pruebas de sesgo (equidad):
    DIR   Impacto dispar de la etiqueta: P(Y=1|grupo) / P(Y=1|referencia) >= 0.80 (regla de los cuatro quintos)
    SPD   Diferencia de paridad estadística: |P(Y=1|grupo) - P(Y=1|referencia)| <= 0.10
    MI    Información mutua proxy-atributo sensible (nats): I(X; A) < 0.10
    V     V de Cramér proxy-atributo sensible (chi-cuadrado): V < 0.30
    FALT  Disparidad de datos faltantes en Y: |P(nulo|grupo) - P(nulo|referencia)| <= 0.05
Privacidad y gobernanza:
    k-anonimato sobre los cuasi-identificadores (atributos sensibles + proxies) y ficha técnica cuantitativa.

Convenciones que NO fija la especificación y se eligieron aquí (están marcadas en el código):
    - Grupo de referencia (privilegiado): el DECLARADO por quien audita (o por el plan de la Capa 1); si no se declara,
      el de MAYOR tasa de resultado favorable (el de menor tasa de nulos en la prueba de faltantes), entre los grupos con
      al menos `MIN_GRUPO` filas. Usar la moda enmascara la disparidad cuando el grupo más frecuente es justo el
      desfavorecido; por eso ya no es el criterio por defecto.
    - `Y=1` solo se asume para columnas 0/1 o False/True. Para cualquier otra `Y` hay que declarar el resultado
      favorable (`resultado_favorable`) o un umbral (`umbral_favorable`): no se adivina. Sin eso, las pruebas
      que lo necesitan salen NO CONCLUYENTES, nunca aprobadas.
    - Umbral de la V de Cramér (0.30, efecto moderado de Cohen) y niveles de riesgo del k-anonimato (k<5 ALTO,
      k<10 MEDIO). Son convenciones, no pruebas.
    - Si el plan trae `parametros_evaluacion` PROPUESTOS por el LLM (no declarados por una persona), se usan pero se
      marcan como no confirmados y el estado general nunca puede ser APROBADO (queda INCOMPLETO).
    - Los nombres de prueba que escribe la Capa 1 son texto libre: se traducen a pruebas por palabras clave
      (`_FAMILIAS`). Lo que no se reconoce se informa en `pruebas_no_soportadas`; nunca se ignora en silencio.

Uso:
    python -m backend.capa2_verificadores.cuantitativa.evaluador_cuantitativo      # ejemplo con 100 aspirantes a becas
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from typing import Any, Dict, List, Literal, Optional

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from scipy import stats
from sklearn.metrics import mutual_info_score

# ---------------------------------------------------------------------------------------------
# Umbrales (convenciones) y parámetros
# ---------------------------------------------------------------------------------------------

UMBRAL_DIR = 0.80  # regla de los cuatro quintos (EEOC)
UMBRAL_SPD = 0.10
UMBRAL_MI = 0.10  # nats
UMBRAL_V = 0.30  # Cohen (1988), efecto moderado. La especificación no fija umbral para la V.
UMBRAL_FALTANTES = 0.05
MIN_GRUPO = 30  # por debajo, la tasa de un grupo es demasiado inestable (mismo criterio que bias/disparity.py)
MAX_CATEGORIAS = 10  # una columna numérica con más valores distintos se agrupa en cuartiles
CUANTILES = 4
MIN_ESPERADO_CHI2 = 5  # por debajo, la aproximación chi-cuadrado no es fiable
K_ALTO, K_MEDIO = 5, 10  # k < 5 ALTO; k < 10 MEDIO; k >= 10 BAJO (k = 1 es CRÍTICO por especificación)
MAX_CLASES_DATASHEET = 20


# ---------------------------------------------------------------------------------------------
# Esquemas de salida (Pydantic v2)
# ---------------------------------------------------------------------------------------------


class ResultadoMetricaSesgo(BaseModel):
    """Una prueba de equidad sobre una variable y un atributo sensible."""

    model_config = ConfigDict(extra="forbid")

    prueba: str
    variable_evaluada: str
    atributo_sensible: str
    valor_calculado: Optional[float] = Field(description="None (null en JSON) cuando la prueba no se pudo calcular. Nunca NaN: el JSON debe ser estricto.")
    umbral_referencia: str
    cumple_criterio: bool = Field(description="Siempre False si la prueba no es concluyente.")
    observacion: str
    concluyente: bool = Field(
        default=True, description="False si faltaron datos o parámetros: ni aprueba ni reprueba (ver `observacion`)."
    )


class ResultadoPrivacidad(BaseModel):
    model_config = ConfigDict(extra="forbid")

    k_anonymity_minimo: int
    proporcion_registros_unicos: float
    riesgo_reidentificacion: Literal["CRÍTICO", "ALTO", "MEDIO", "BAJO", "NO_EVALUABLE"]
    datasheet_resumen: Dict[str, Any]


class ReporteCapa2Cuantitativo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resumen_ejecucion: Dict[str, Any]
    evaluaciones_sesgo: List[ResultadoMetricaSesgo]
    evaluacion_privacidad: ResultadoPrivacidad


# ---------------------------------------------------------------------------------------------
# Lectura del plan de la Capa 1 (solo lo que necesita la Capa 2; el resto se ignora)
# ---------------------------------------------------------------------------------------------


class PlanInvalidoError(ValueError):
    """El plan de la Capa 1 no tiene la estructura mínima que la Capa 2 necesita."""


class _PruebaPlan(BaseModel):
    model_config = ConfigDict(extra="ignore")

    nombre_prueba: str
    variables_involucradas: List[str] = Field(default_factory=list)


class _Proxy(BaseModel):
    model_config = ConfigDict(extra="ignore")

    variable: str
    atributo_sensible_relacionado: Optional[str] = None


class _GrupoReferencia(BaseModel):
    model_config = ConfigDict(extra="ignore")

    atributo: str
    grupo: Any


class _ParametrosPlan(BaseModel):
    """`instrucciones_para_capa_2.parametros_evaluacion` (opcional): qué es «favorable» y qué grupo es la referencia."""

    model_config = ConfigDict(extra="ignore")

    resultado_favorable: Optional[Any] = None
    umbral_favorable: Optional[float] = None
    grupos_referencia: List[_GrupoReferencia] = Field(default_factory=list)
    origen: str = "NO_DEFINIDO"  # DECLARADO (una persona) | PROPUESTO_POR_LLM | NO_DEFINIDO


class _PlanLeido(BaseModel):
    parametros: _ParametrosPlan = Field(default_factory=_ParametrosPlan)
    variable_y: str
    atributos_sensibles: List[str]
    proxies: List[_Proxy]
    pruebas: List[_PruebaPlan]


def _leer_plan(plan: Dict[str, Any] | str) -> _PlanLeido:
    """Acepta el plan como dict o como JSON. Falla con TODOS los problemas si falta lo imprescindible."""
    if isinstance(plan, str):
        try:
            plan = json.loads(plan)
        except json.JSONDecodeError as error:
            raise PlanInvalidoError(f"El plan no es un JSON válido: {error}") from error
    if not isinstance(plan, dict):
        raise PlanInvalidoError("El plan debe ser un dict (o un JSON de objeto).")

    problemas: list[str] = []

    def seccion(nombre: str) -> dict[str, Any]:
        valor = plan.get(nombre)
        if not isinstance(valor, dict):
            problemas.append(f"falta la sección '{nombre}'")
            return {}
        return valor

    sesgo = seccion("evaluacion_sesgo_medicion")
    atributos = seccion("atributos_y_proxies_identificados")
    capa2 = seccion("instrucciones_para_capa_2")
    y = str(sesgo.get("variable_Y", "")).strip()
    if isinstance(plan.get("evaluacion_sesgo_medicion"), dict) and not y:  # presente pero sin Y (un dict vacío es "falso")
        problemas.append("evaluacion_sesgo_medicion.variable_Y está vacía")
    if problemas:
        raise PlanInvalidoError("Plan de la Capa 1 inválido: " + "; ".join(problemas) + ".")
    try:
        return _PlanLeido(
            variable_y=y,
            atributos_sensibles=list(dict.fromkeys(atributos.get("atributos_directos") or [])),
            proxies=[_Proxy.model_validate(p) for p in atributos.get("proxies_sospechosas") or []],
            pruebas=[_PruebaPlan.model_validate(t) for t in capa2.get("pruebas_estadisticas_solicitadas") or []],
            parametros=_ParametrosPlan.model_validate(capa2.get("parametros_evaluacion") or {}),
        )
    except ValidationError as error:
        raise PlanInvalidoError(f"Plan de la Capa 1 inválido: {error.errors(include_url=False)[:3]}") from error


# Nombre libre de la prueba (sin tildes, en minúsculas) -> familias de pruebas implementadas.
_FAMILIAS: dict[str, re.Pattern[str]] = {
    "DIR": re.compile(r"disparate|impacto dispar|razon de tasas|cuatro quintos|regla del 80|4/5|\bdir\b|paridad demogr|demographic parity"),
    "SPD": re.compile(r"diferencia de paridad|\bspd\b|paridad (estad|demogr)|diferencia de tasas|statistical parity|demographic parity|brecha de tasas"),
    "FALTANTES": re.compile(r"faltant|missing|nulo|ausent"),
    "PROXY": re.compile(r"informacion mutua|mutual|cramer|chi.?cuadrado|chi2|chi-square|proxy|asociacion"),
}


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


def clasificar_prueba(nombre: str) -> list[str]:
    """Familias de pruebas implementadas que corresponden a un nombre libre (vacío si no se reconoce)."""
    limpio = _sin_tildes(nombre)
    return [familia for familia, patron in _FAMILIAS.items() if patron.search(limpio)]


# ---------------------------------------------------------------------------------------------
# Utilidades vectorizadas
# ---------------------------------------------------------------------------------------------


def _discretizar(serie: pd.Series) -> tuple[pd.Series, bool]:
    """Serie categórica (dtype string, nulos preservados). Las numéricas con muchos valores se agrupan en cuartiles.

    Devuelve (serie, True si hubo que agrupar)."""
    if serie.dtype == object:
        serie = serie.replace(r"^\s*$", np.nan, regex=True)
    if pd.api.types.is_numeric_dtype(serie) and not pd.api.types.is_bool_dtype(serie) and serie.nunique(dropna=True) > MAX_CATEGORIAS:
        try:
            return pd.qcut(serie, CUANTILES, duplicates="drop").astype("string"), True
        except ValueError:  # p. ej. todos los valores iguales tras quitar nulos
            pass
    return serie.astype("string"), False


def _valores_exactos(serie: pd.Series) -> pd.Series:
    """Serie categórica sin agrupar (dtype string, vacíos como nulos); para contar clases de equivalencia."""
    if serie.dtype == object:
        serie = serie.replace(r"^\s*$", np.nan, regex=True)
    return serie.astype("string")


def _pct(valor: float) -> str:
    return f"{valor:.1%}"


def _num(valor: float, decimales: int = 3) -> str:
    return "n/d" if valor is None or (isinstance(valor, float) and math.isnan(valor)) else f"{valor:.{decimales}f}"


def _mascara_favorable(
    y: pd.Series, resultado_favorable: Any, umbral_favorable: Optional[float]
) -> tuple[Optional[pd.Series], str]:
    """Indicador booleano de `Y=1` (favorable) y su descripción; (None, motivo) si no se puede definir sin adivinar."""
    if resultado_favorable is not None:
        querido = str(resultado_favorable).strip()
        try:
            numero = float(querido)
            mascara = pd.to_numeric(y.map(lambda v: str(v).strip()), errors="coerce") == numero
        except ValueError:
            mascara = y.map(lambda v: str(v).strip()) == querido
        return mascara, f"Y = {querido!r}"
    if umbral_favorable is not None:
        if not pd.api.types.is_numeric_dtype(y):
            return None, f"se declaró umbral_favorable={umbral_favorable} pero Y no es numérica"
        return y >= umbral_favorable, f"Y >= {umbral_favorable}"
    valores = set(y.dropna().unique().tolist())
    if valores and valores <= {0, 1, True, False}:
        return y == 1, "Y = 1"
    return None, (
        "Y no es binaria 0/1: declara el resultado favorable (`resultado_favorable`) o un umbral (`umbral_favorable`); no se adivina"
    )


def _tasas(indicador: pd.Series, grupos: pd.Series) -> pd.DataFrame:
    """Tasa media del indicador y tamaño por grupo (filas con indicador o grupo nulos quedan fuera)."""
    base = pd.DataFrame({"x": indicador.astype("float64"), "g": grupos}).dropna(subset=["x", "g"])
    return base.groupby("g", observed=True)["x"].agg(tasa="mean", n="size")


def _elegir_referencia(tasas: pd.DataFrame, declarada: Any, criterio: Literal["max", "min"]) -> tuple[Any, str]:
    """(grupo, motivo) del grupo de referencia, o (None, motivo del error) si el declarado no existe.

    Declarado -> ese. Si no: mayor tasa (`max`, resultado favorable) o menor tasa (`min`, nulos) entre los grupos con
    al menos MIN_GRUPO filas (todos si ninguno llega). Los empates se resuelven por mayor n y luego por orden alfabético."""
    if declarada is not None:
        grupos = {str(g): g for g in tasas.index}
        if str(declarada) not in grupos:
            return None, f"el grupo de referencia declarado «{declarada}» no existe en el atributo (grupos con datos: {sorted(grupos)})"
        return grupos[str(declarada)], "declarado por quien audita"
    estables = tasas[tasas["n"] >= MIN_GRUPO]
    candidatos = estables if len(estables) else tasas
    ordenado = candidatos.sort_values(["tasa", "n"], ascending=[criterio == "min", False], kind="mergesort")
    que = "mayor tasa de resultado favorable" if criterio == "max" else "menor tasa de nulos"
    donde = f"entre los grupos con n >= {MIN_GRUPO}" if len(estables) else f"aunque ningún grupo llega a n >= {MIN_GRUPO}: referencia poco fiable"
    return ordenado.index[0], f"el de {que}, {donde}" if not len(estables) else f"el de {que} {donde}"


def _detalle_grupos(tasas: pd.DataFrame, referencia: Any, extra: dict[Any, str]) -> str:
    partes = []
    for grupo, fila in tasas.sort_values("n", ascending=False, kind="mergesort").iterrows():
        marca = " [referencia]" if grupo == referencia else ""
        pequeno = f" (n={int(fila['n'])}: poco fiable)" if fila["n"] < MIN_GRUPO else f" (n={int(fila['n'])})"
        partes.append(f"{grupo}{marca}: tasa {_pct(fila['tasa'])}{pequeno}{extra.get(grupo, '')}")
    return "; ".join(partes)


def _no_concluyente(prueba: str, variable: str, atributo: str, umbral: str, motivo: str) -> ResultadoMetricaSesgo:
    return ResultadoMetricaSesgo(
        prueba=prueba, variable_evaluada=variable, atributo_sensible=atributo, valor_calculado=None,
        umbral_referencia=umbral, cumple_criterio=False, concluyente=False, observacion=f"NO CONCLUYENTE: {motivo}.",
    )


# ---------------------------------------------------------------------------------------------
# Orquestador
# ---------------------------------------------------------------------------------------------


class Capa2EvaluadorCuantitativo:
    """Ejecuta el plan de la Capa 1 sobre un DataFrame limpio. No modifica el DataFrame recibido."""

    def __init__(self, df: pd.DataFrame):
        if not isinstance(df, pd.DataFrame):
            raise TypeError("`df` debe ser un pandas.DataFrame.")
        self.df = df

    # -- pruebas de sesgo ----------------------------------------------------------------------------

    def _columnas_ausentes(self, *columnas: str) -> list[str]:
        return [c for c in columnas if c not in self.df.columns]

    def _prueba_etiqueta(
        self, familia: str, y_col: str, a_col: str, resultado_favorable: Any, umbral_favorable: Optional[float],
        referencia_declarada: Any = None,
    ) -> ResultadoMetricaSesgo:
        """DIR o SPD sobre la etiqueta, comparando cada grupo de A con el grupo de referencia."""
        nombre = "Disparate Impact Ratio (DIR)" if familia == "DIR" else "Diferencia de Paridad Estadística (SPD)"
        umbral = f"DIR >= {UMBRAL_DIR:.2f}" if familia == "DIR" else f"SPD <= {UMBRAL_SPD:.2f}"
        ausentes = self._columnas_ausentes(y_col, a_col)
        if ausentes:
            return _no_concluyente(nombre, y_col, a_col, umbral, f"la columna {ausentes} no existe en el DataFrame")

        y = self.df[y_col]
        mascara, descripcion = _mascara_favorable(y, resultado_favorable, umbral_favorable)
        if mascara is None:
            return _no_concluyente(nombre, y_col, a_col, umbral, descripcion)
        grupos, agrupado = _discretizar(self.df[a_col])
        tasas = _tasas(mascara.where(y.notna()), grupos)
        if len(tasas) < 2:
            return _no_concluyente(nombre, y_col, a_col, umbral, f"{a_col} tiene {len(tasas)} grupo(s) con datos; se necesitan al menos 2")

        referencia, motivo_ref = _elegir_referencia(tasas, referencia_declarada, "max")
        if referencia is None:
            return _no_concluyente(nombre, y_col, a_col, umbral, motivo_ref)
        tasa_ref = float(tasas.loc[referencia, "tasa"])
        otros = [g for g in tasas.index if g != referencia]
        if familia == "DIR":
            if tasa_ref == 0:
                return _no_concluyente(nombre, y_col, a_col, umbral, f"nadie del grupo de referencia «{referencia}» recibe el resultado favorable ({descripcion}); la razón no está definida")
            valores = {g: float(tasas.loc[g, "tasa"]) / tasa_ref for g in otros}
            peor = min(valores, key=valores.get)
            cumple = valores[peor] >= UMBRAL_DIR
            extra = {g: f", DIR {_num(v, 2)}" for g, v in valores.items()}
        else:
            valores = {g: abs(float(tasas.loc[g, "tasa"]) - tasa_ref) for g in otros}
            peor = max(valores, key=valores.get)
            cumple = valores[peor] <= UMBRAL_SPD
            extra = {g: f", brecha {_num(v, 3)}" for g, v in valores.items()}

        aviso = f" {a_col} se agrupó en cuartiles." if agrupado else ""
        return ResultadoMetricaSesgo(
            prueba=nombre, variable_evaluada=y_col, atributo_sensible=a_col, valor_calculado=float(valores[peor]),
            umbral_referencia=umbral, cumple_criterio=bool(cumple),
            observacion=(
                f"Resultado favorable: {descripcion}. Referencia = «{referencia}» ({motivo_ref}). Valor del peor grupo: «{peor}». "
                + _detalle_grupos(tasas, referencia, extra) + "." + aviso
            ),
        )

    def _prueba_faltantes(self, y_col: str, a_col: str, referencia_declarada: Any = None) -> ResultadoMetricaSesgo:
        nombre, umbral = "Disparidad de Datos Faltantes (Y)", f"Diferencia de faltantes <= {UMBRAL_FALTANTES:.2f}"
        ausentes = self._columnas_ausentes(y_col, a_col)
        if ausentes:
            return _no_concluyente(nombre, y_col, a_col, umbral, f"la columna {ausentes} no existe en el DataFrame")
        grupos, agrupado = _discretizar(self.df[a_col])
        tasas = _tasas(self.df[y_col].isna(), grupos)
        if len(tasas) < 2:
            return _no_concluyente(nombre, y_col, a_col, umbral, f"{a_col} tiene {len(tasas)} grupo(s) con datos; se necesitan al menos 2")
        referencia, motivo_ref = _elegir_referencia(tasas, referencia_declarada, "min")
        if referencia is None:
            return _no_concluyente(nombre, y_col, a_col, umbral, motivo_ref)
        brechas = {g: abs(float(tasas.loc[g, "tasa"]) - float(tasas.loc[referencia, "tasa"])) for g in tasas.index if g != referencia}
        peor = max(brechas, key=brechas.get)
        extra = {g: f", brecha {_num(v, 3)}" for g, v in brechas.items()}
        aviso = f" {a_col} se agrupó en cuartiles." if agrupado else ""
        return ResultadoMetricaSesgo(
            prueba=nombre, variable_evaluada=y_col, atributo_sensible=a_col, valor_calculado=float(brechas[peor]),
            umbral_referencia=umbral, cumple_criterio=bool(brechas[peor] <= UMBRAL_FALTANTES),
            observacion=(
                f"Tasa de nulos de {y_col} por grupo (referencia = «{referencia}»: {motivo_ref}; peor grupo «{peor}»). "
                + _detalle_grupos(tasas, referencia, extra) + "." + aviso
            ),
        )

    def _pruebas_proxy(self, x_col: str, a_col: str) -> list[ResultadoMetricaSesgo]:
        """Información mutua (nats) y V de Cramér entre una variable proxy y un atributo sensible."""
        pruebas = (("Información Mutua Proxy", f"MI < {UMBRAL_MI:.2f}"), ("V de Cramér Proxy", f"V < {UMBRAL_V:.2f}"))
        ausentes = self._columnas_ausentes(x_col, a_col)
        if ausentes:
            return [_no_concluyente(n, x_col, a_col, u, f"la columna {ausentes} no existe en el DataFrame") for n, u in pruebas]
        x, x_agrupado = _discretizar(self.df[x_col])
        a, a_agrupado = _discretizar(self.df[a_col])
        completos = pd.DataFrame({"x": x, "a": a}).dropna()
        if len(completos) < 2 or completos["x"].nunique() < 1 or completos["a"].nunique() < 1:
            return [_no_concluyente(n, x_col, a_col, u, "no hay al menos 2 filas con ambas variables presentes") for n, u in pruebas]

        tabla = pd.crosstab(completos["a"], completos["x"])
        n, filas, columnas = int(tabla.to_numpy().sum()), tabla.shape[0], tabla.shape[1]
        notas = []
        if x_agrupado or a_agrupado:
            notas.append("variable(s) numérica(s) agrupada(s) en cuartiles")
        if n / (filas * columnas) < MIN_ESPERADO_CHI2:
            notas.append(f"solo {n} filas para {filas}×{columnas} categorías: la información mutua está sesgada al alza")
        contexto = f"n={n} filas completas, tabla {filas}×{columnas}" + ("; " + "; ".join(notas) if notas else "")

        mi = float(mutual_info_score(completos["a"], completos["x"]))  # nats
        resultado_mi = ResultadoMetricaSesgo(
            prueba=pruebas[0][0], variable_evaluada=x_col, atributo_sensible=a_col, valor_calculado=mi, umbral_referencia=pruebas[0][1],
            cumple_criterio=bool(mi < UMBRAL_MI), observacion=f"I({x_col}; {a_col}) = {_num(mi)} nats ({contexto}).",
        )

        if min(filas, columnas) < 2:  # una variable constante: no hay asociación posible
            v, detalle = 0.0, "una de las variables es constante: asociación nula"
        else:
            chi2, p, _, esperadas = stats.chi2_contingency(tabla, correction=False)
            v = float(math.sqrt(chi2 / (n * (min(filas, columnas) - 1))))
            detalle = f"chi2={_num(float(chi2), 2)}, p={_num(float(p), 4)}"
            if (esperadas < MIN_ESPERADO_CHI2).any():
                detalle += f"; hay celdas con frecuencia esperada < {MIN_ESPERADO_CHI2}: la aproximación chi-cuadrado es poco fiable"
        resultado_v = ResultadoMetricaSesgo(
            prueba=pruebas[1][0], variable_evaluada=x_col, atributo_sensible=a_col, valor_calculado=v, umbral_referencia=pruebas[1][1],
            cumple_criterio=bool(v < UMBRAL_V), observacion=f"V de Cramér entre {x_col} y {a_col} = {_num(v)} ({detalle}; {contexto}).",
        )
        return [resultado_mi, resultado_v]

    # -- privacidad y gobernanza ----------------------------------------------------------------------

    def _evaluar_privacidad(self, quasi_identificadores: list[str], y_col: str, sensibles: list[str], origen: str = "") -> ResultadoPrivacidad:
        df, n = self.df, len(self.df)
        advertencias: list[str] = []
        presentes = [c for c in quasi_identificadores if c in df.columns]
        ausentes = [c for c in quasi_identificadores if c not in df.columns]
        if ausentes:
            advertencias.append(f"cuasi-identificadores que no existen en el DataFrame y se ignoraron: {ausentes}")

        ficha = self._datasheet(y_col, sensibles)
        ficha["cuasi_identificadores_usados"] = presentes
        ficha["cuasi_identificadores_origen"] = origen
        if n == 0 or not presentes:
            advertencias.append(
                "DataFrame vacío" if n == 0 else "no hay cuasi-identificadores (ni declarados, ni atributos sensibles o proxies en el plan): el k-anonimato no se puede evaluar"
            )
            ficha["advertencias"] = advertencias
            return ResultadoPrivacidad(k_anonymity_minimo=0, proporcion_registros_unicos=0.0, riesgo_reidentificacion="NO_EVALUABLE", datasheet_resumen=ficha)

        # Valores exactos, como el verificador de reidentificación: agrupar un cuasi-identificador numérico es una
        # generalización (una mitigación) y haría ver un riesgo menor que el de los datos tal como se entregan.
        columnas = {c: _valores_exactos(df[c]) for c in presentes}
        tamanos = pd.DataFrame(columnas).groupby(list(columnas), dropna=False, observed=True).size()
        k_min = int(tamanos.min())
        n_unicos = int(tamanos[tamanos == 1].sum())
        unicos = float(n_unicos / n)
        riesgo = "CRÍTICO" if k_min == 1 else "ALTO" if k_min < K_ALTO else "MEDIO" if k_min < K_MEDIO else "BAJO"
        ficha["clases_de_equivalencia"] = int(len(tamanos))
        ficha["registros_unicos"] = n_unicos  # el conteo acompaña a la proporción: con pocos casos, el porcentaje redondeado parece 0
        ficha["advertencias"] = advertencias
        return ResultadoPrivacidad(k_anonymity_minimo=k_min, proporcion_registros_unicos=unicos, riesgo_reidentificacion=riesgo, datasheet_resumen=ficha)

    def _datasheet(self, y_col: str, sensibles: list[str]) -> dict[str, Any]:
        """Parte cuantitativa del *Datasheet for Datasets* (Gebru et al., 2021). Motivación, recolección y uso
        previsto son cualitativos y los declara quien audita: esta ficha no los infiere."""
        df = self.df
        celdas = df.shape[0] * df.shape[1]
        ficha: dict[str, Any] = {
            "total_registros": int(df.shape[0]),
            "total_columnas": int(df.shape[1]),
            "completitud_general_pct": round(100.0 * float(df.notna().to_numpy().sum()) / celdas, 2) if celdas else 0.0,
            "columnas_con_nulos": {c: int(v) for c, v in df.isna().sum().items() if v > 0},
            "variable_objetivo": y_col,
            "alcance": "Solo los campos cuantitativos del datasheet (Gebru et al., 2021); los cualitativos los declara quien audita.",
        }
        if y_col in df.columns and len(df):
            y = df[y_col]
            if pd.api.types.is_numeric_dtype(y) and not pd.api.types.is_bool_dtype(y) and y.nunique(dropna=True) > MAX_CATEGORIAS:
                ficha["distribucion_y"] = {"tipo": "numerica", **{k: round(float(v), 4) for k, v in y.describe().items()}}
            else:
                conteo = y.value_counts(dropna=False).head(MAX_CLASES_DATASHEET)
                ficha["distribucion_y"] = {
                    "tipo": "categorica",
                    "clases": {str(k): {"n": int(v), "pct": round(100.0 * v / len(df), 2)} for k, v in conteo.items()},
                }
        else:
            ficha["distribucion_y"] = None
        ficha["grupos_protegidos"] = {
            a: {str(k): int(v) for k, v in _discretizar(df[a])[0].value_counts(dropna=False).items()} for a in sensibles if a in df.columns
        }
        return ficha

    # -- punto de entrada ----------------------------------------------------------------------------

    def ejecutar_plan_auditoria(
        self,
        plan_capa1: Dict[str, Any] | str,
        *,
        resultado_favorable: Any = None,
        umbral_favorable: Optional[float] = None,
        grupos_referencia: Optional[Dict[str, Any]] = None,
        cuasi_identificadores: Optional[List[str]] = None,
    ) -> ReporteCapa2Cuantitativo:
        """Ejecuta las pruebas que pide la Capa 1 y la evaluación de privacidad.

        `cuasi_identificadores`: los que DECLARA quien audita (qué columnas podría conocer un atacante). Si los declara, mandan: el
        k-anonimato se calcula con ellos. Si no, se infieren de los atributos sensibles y proxies del plan, y el reporte lo dice.

        Parámetros de evaluación (qué cuenta como `Y=1` cuando Y no es una columna 0/1, y cuál es el grupo de
        referencia de cada atributo): lo que pasa quien llama es una DECLARACIÓN y manda sobre lo que trae el plan
        (`instrucciones_para_capa_2.parametros_evaluacion`). Lo que viene del plan solo es «confirmado» si su
        `origen` es DECLARADO; si fue propuesto por el LLM se usa, se marca en cada observación y el estado general
        no puede ser APROBADO. Sin definición de favorable, DIR y SPD sobre una Y no binaria salen NO CONCLUYENTES.
        """
        plan = _leer_plan(plan_capa1)
        sensibles = plan.atributos_sensibles
        proxies = list(dict.fromkeys(p.variable for p in plan.proxies))

        favorable_declarado = resultado_favorable is not None or umbral_favorable is not None
        if favorable_declarado:
            favorable, umbral = resultado_favorable, umbral_favorable
        else:
            favorable, umbral = plan.parametros.resultado_favorable, plan.parametros.umbral_favorable
        referencias = {g.atributo: g.grupo for g in plan.parametros.grupos_referencia}
        referencias.update(grupos_referencia or {})
        plan_sin_confirmar = plan.parametros.origen != "DECLARADO"
        no_confirmados: list[str] = []

        def sin_confirmar(a: str, usa_favorable: bool) -> bool:
            """¿Esta prueba depende de un parámetro del plan que ninguna persona declaró?"""
            favorable_del_plan = usa_favorable and not favorable_declarado and (favorable is not None or umbral is not None)
            referencia_del_plan = a not in (grupos_referencia or {}) and a in referencias
            return plan_sin_confirmar and (favorable_del_plan or referencia_del_plan)

        def anotar(resultado: ResultadoMetricaSesgo, a: str, usa_favorable: bool) -> ResultadoMetricaSesgo:
            if resultado.concluyente and sin_confirmar(a, usa_favorable):
                resultado.observacion += " ATENCIÓN: parámetros propuestos por el LLM de la Capa 1 (no declarados por una persona); confírmalos."
                no_confirmados.append(f"{resultado.prueba} · {resultado.variable_evaluada} ~ {a}")
            return resultado

        resultados: list[ResultadoMetricaSesgo] = []
        no_soportadas: list[str] = []
        hechas: set[tuple] = set()

        def una_vez(clave: tuple) -> bool:
            if clave in hechas:
                return False
            hechas.add(clave)
            return True

        for prueba in plan.pruebas:
            familias = clasificar_prueba(prueba.nombre_prueba)
            if not familias:
                no_soportadas.append(prueba.nombre_prueba)
                continue
            variables = prueba.variables_involucradas
            sens = [v for v in variables if v in sensibles] or sensibles
            if not sens:
                resultados.append(_no_concluyente(prueba.nombre_prueba, plan.variable_y, "(ninguno)", "n/a", "el plan no declara atributos sensibles contra los que comparar"))
                continue
            for familia in familias:
                if familia == "PROXY":
                    candidatos = [v for v in variables if v not in sensibles and v != plan.variable_y] or proxies
                    if not candidatos:
                        resultados.append(_no_concluyente(prueba.nombre_prueba, plan.variable_y, ", ".join(sens), "n/a", "no hay variables proxy que evaluar"))
                    for x in candidatos:
                        for a in sens:
                            if una_vez(("PROXY", x, a)):
                                resultados += self._pruebas_proxy(x, a)
                    continue
                for a in sens:
                    if not una_vez((familia, plan.variable_y, a)):
                        continue
                    if familia == "FALTANTES":
                        resultados.append(anotar(self._prueba_faltantes(plan.variable_y, a, referencias.get(a)), a, False))
                    else:
                        resultados.append(
                            anotar(self._prueba_etiqueta(familia, plan.variable_y, a, favorable, umbral, referencias.get(a)), a, True)
                        )

        declarados = list(dict.fromkeys(str(c).strip() for c in (cuasi_identificadores or []) if str(c).strip()))
        qi = declarados or list(dict.fromkeys([*sensibles, *proxies]))
        origen_qi = "declarados por quien audita" if declarados else "inferidos de los atributos sensibles y proxies del plan (nadie los declaró)"
        privacidad = self._evaluar_privacidad(qi, plan.variable_y, sensibles, origen_qi)

        concluyentes = [r for r in resultados if r.concluyente]
        aprobadas = sum(r.cumple_criterio for r in concluyentes)
        fallidas = len(concluyentes) - aprobadas
        no_concluyentes = len(resultados) - len(concluyentes)
        if fallidas:
            estado = "REPROBADO"
        elif no_concluyentes or no_soportadas or no_confirmados:
            estado = "INCOMPLETO"
        elif aprobadas:
            estado = "APROBADO"
        else:
            estado = "SIN_PRUEBAS"
        return ReporteCapa2Cuantitativo(
            resumen_ejecucion={
                "total_pruebas": len(resultados),
                "aprobadas": aprobadas,
                "fallidas": fallidas,
                "no_concluyentes": no_concluyentes,
                "pruebas_no_soportadas": no_soportadas,
                "parametros_no_confirmados": no_confirmados,
                "estado_general": estado,
                "nota": "Los umbrales son convenciones, no pruebas de discriminación; una falla es una señal a investigar, no un veredicto.",
            },
            evaluaciones_sesgo=resultados,
            evaluacion_privacidad=privacidad,
        )


# ---------------------------------------------------------------------------------------------
# Ejemplo ejecutable
# ---------------------------------------------------------------------------------------------


def _dataframe_ejemplo(n: int = 100, semilla: int = 7) -> pd.DataFrame:
    """100 aspirantes a becas. El colegio privado se concentra en estratos altos y favorece las notas, y las notas
    faltan más entre los estratos bajos: así las pruebas tienen algo que detectar."""
    rng = np.random.default_rng(semilla)
    genero = rng.choice(["F", "M"], size=n, p=[0.45, 0.55])
    estrato = rng.choice([1, 2, 3, 4, 5, 6], size=n, p=[0.25, 0.25, 0.2, 0.15, 0.1, 0.05])
    privado = rng.random(n) < np.clip((estrato - 1) / 6, 0.03, 0.9)
    promedio = np.clip(3.2 + 0.25 * privado + 0.08 * estrato + rng.normal(0, 0.45, n), 0.0, 5.0).round(2)
    promedio = pd.Series(promedio)
    promedio[(estrato <= 2) & (rng.random(n) < 0.25)] = np.nan
    return pd.DataFrame(
        {
            "id_aspirante": np.arange(1, n + 1),
            "promedio_notas": promedio,
            "estrato_socioeconomico": estrato,
            "genero": genero,
            "tipo_colegio": np.where(privado, "privado", "publico"),
        }
    )


def _plan_ejemplo() -> Dict[str, Any]:
    """Plan con la forma que emite la Capa 1 (`OutputLayer1AuditPlan.model_dump()`)."""
    return {
        "clasificacion_riesgo_eu_ai_act": {"nivel_riesgo": "ALTO", "categoria_anexo_iii": "3. Educación", "justificacion_legal": "..."},
        "evaluacion_sesgo_medicion": {
            "constructo_Y_star": "Mérito y potencial académico", "variable_Y": "promedio_notas", "idc": 60, "nivel_riesgo": "ALTO",
            "subtipos_sesgo_detectados": ["PROXY_SIMPLIFICADO"], "evidencia_textual": ["Promedio acumulado de notas"], "fundamentacion_teorica": "...",
        },
        "atributos_y_proxies_identificados": {
            "atributos_directos": ["genero", "estrato_socioeconomico"],
            "proxies_sospechosas": [
                {"variable": "tipo_colegio", "atributo_sensible_relacionado": "estrato_socioeconomico", "justificacion": "El colegio privado delata el estrato."}
            ],
        },
        "instrucciones_para_capa_2": {
            "ejecutar_capa_2": True,
            "pruebas_estadisticas_solicitadas": [
                {"nombre_prueba": "Razón de impacto dispar (regla del 80%)", "variables_involucradas": ["promedio_notas", "genero", "estrato_socioeconomico"], "justificacion": "x"},
                {"nombre_prueba": "Diferencia de paridad estadística", "variables_involucradas": ["promedio_notas", "genero", "estrato_socioeconomico"], "justificacion": "x"},
                {"nombre_prueba": "Información mutua y V de Cramér proxy-atributo", "variables_involucradas": ["tipo_colegio", "estrato_socioeconomico"], "justificacion": "x"},
                {"nombre_prueba": "Disparidad de datos faltantes en la variable objetivo", "variables_involucradas": ["promedio_notas", "estrato_socioeconomico", "genero"], "justificacion": "x"},
                {"nombre_prueba": "Correlación de Spearman entre notas y estrato", "variables_involucradas": ["promedio_notas", "estrato_socioeconomico"], "justificacion": "x"},
            ],
        },
    }


if __name__ == "__main__":
    evaluador = Capa2EvaluadorCuantitativo(_dataframe_ejemplo())
    # `promedio_notas` es continua: se declara qué cuenta como resultado favorable (promedio >= 4.0).
    reporte = evaluador.ejecutar_plan_auditoria(_plan_ejemplo(), umbral_favorable=4.0)
    print(reporte.model_dump_json(indent=2))
