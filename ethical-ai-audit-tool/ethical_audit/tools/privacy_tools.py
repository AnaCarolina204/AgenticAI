"""Herramientas deterministas (Tool / Function Calling) para la dimensión Privacy.

Capa: Métricas Deterministas / Auditoría Cuantitativa (Pre-modelo) --
Presidio (detección de PII) + pandas (k-anonimidad) sobre el dataset real.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from langchain_core.tools import tool
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider

from ..common.data_loading import load_dataset

logger = logging.getLogger(__name__)

# Se restringe `analyzer.analyze(entities=...)` a estas 4 en vez de dejar
# correr TODOS los reconocedores registrados en Presidio (LOCATION,
# DATE_TIME, NRP, ...), que introducirían ruido no solicitado.
_TARGET_PII_ENTITIES = ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "DOCUMENT_ID"]

_analyzer_engine: Optional[AnalyzerEngine] = None


def _build_analyzer_engine() -> AnalyzerEngine:
    """
    Construye el AnalyzerEngine de Presidio con motor NLP de spaCy en
    español (es_core_news_lg).

    Requiere el modelo descargado por separado (no es un paquete pip):
        python -m spacy download es_core_news_lg

    DOCUMENT_ID no es una entidad nativa de Presidio -- no existe un
    reconocedor universal de "número de documento" porque el formato varía
    por país. Se registra un `PatternRecognizer` propio con un patrón
    numérico genérico (7-10 dígitos) como punto de partida; debe ajustarse
    al formato real del documento de identidad del país objetivo (ej.
    cédula colombiana, CURP mexicano, DNI español).
    """
    nlp_configuration = {
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": "es", "model_name": "es_core_news_lg"}],
    }
    nlp_engine = NlpEngineProvider(nlp_configuration=nlp_configuration).create_engine()

    analyzer = AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=["es"])

    document_id_recognizer = PatternRecognizer(
        supported_entity="DOCUMENT_ID",
        patterns=[Pattern(name="document_id_generic", regex=r"\b\d{7,10}\b", score=0.6)],
        supported_language="es",
    )
    analyzer.registry.add_recognizer(document_id_recognizer)

    return analyzer


def _get_analyzer_engine() -> AnalyzerEngine:
    """
    Devuelve el `AnalyzerEngine` singleton a nivel de módulo, construyéndolo
    perezosamente en la primera llamada.

    Cacheado a nivel de módulo: cargar el modelo de spaCy es costoso (varios
    segundos); no debe repetirse en cada invocación de la tool dentro del
    mismo proceso -- si `detect_pii_entities` se invoca varias veces (una
    por auditoría), reconstruir el motor cada vez penalizaría gravemente el
    tiempo de respuesta sin ningún beneficio, ya que el motor no tiene
    estado por-dataset.
    """
    global _analyzer_engine
    if _analyzer_engine is None:
        _analyzer_engine = _build_analyzer_engine()
    return _analyzer_engine


@tool
def detect_pii_entities(dataset_reference: str, text_columns: list[str]) -> dict[str, Any]:
    """
    Escanea columnas de texto no estructurado con Presidio (motor spaCy
    es_core_news_lg) en busca de PERSON, EMAIL_ADDRESS, PHONE_NUMBER y
    DOCUMENT_ID.

    `metric_value` es la TASA de exposición: proporción de filas del
    dataset con al menos 1 entidad PII detectada en cualquiera de
    `text_columns` -- no un conteo crudo, para que sea comparable entre
    datasets de distinto tamaño y compatible con `classify_risk_level`.

    Se analiza celda por celda (no la columna completa concatenada) para
    poder atribuir cada fila individualmente a `rows_with_pii` -- analizar
    en bloque perdería la trazabilidad de qué fila específica contiene PII.

    Retorna, además de `metric_value`, `rows_with_pii`/`rows_scanned`
    (para reconstruir el porcentaje en la descripción del hallazgo) y
    `entities_by_column` (conteo de cada tipo de entidad PII por columna,
    para que el hallazgo pueda detallar qué campo es el más problemático).
    """
    df = load_dataset(dataset_reference)
    analyzer = _get_analyzer_engine()

    entities_by_column: dict[str, dict[str, int]] = {}
    rows_with_pii: set[Any] = set()
    total_entities_detected = 0

    for column in text_columns:
        column_entity_counts: dict[str, int] = {}
        for row_index, cell_value in df[column].dropna().astype(str).items():
            results = analyzer.analyze(text=cell_value, language="es", entities=_TARGET_PII_ENTITIES)
            if results:
                rows_with_pii.add(row_index)
            for result in results:
                column_entity_counts[result.entity_type] = (
                    column_entity_counts.get(result.entity_type, 0) + 1
                )
                total_entities_detected += 1
        entities_by_column[column] = column_entity_counts

    exposure_rate = round(len(rows_with_pii) / len(df), 4) if len(df) > 0 else 0.0

    logger.info(
        "TOOL_INVOKED detect_pii_entities dataset=%s columns=%s exposure_rate=%s entities=%d",
        dataset_reference, text_columns, exposure_rate, total_entities_detected,
    )

    return {
        "metric_name": "pii_exposure_rate",
        "metric_value": exposure_rate,
        "text_columns": text_columns,
        "rows_scanned": len(df),
        "rows_with_pii": len(rows_with_pii),
        "total_entities_detected": total_entities_detected,
        "entities_by_column": entities_by_column,
        "tool_source": "presidio-analyzer (es_core_news_lg) + PatternRecognizer(DOCUMENT_ID)",
    }


@tool
def calculate_k_anonymity(
    dataset_reference: str,
    quasi_identifiers: list[str],
    k_threshold: int = 5,
) -> dict[str, Any]:
    """
    Calcula k-anonimidad: agrupa por `quasi_identifiers` y reporta el
    tamaño del grupo de equivalencia más pequeño (k_min). Un registro cuyo
    grupo de equivalencia tiene tamaño < `k_threshold` es reidentificable
    con alta probabilidad al cruzar esos mismos atributos con otra fuente
    (Sweeney, 2002).

    `quasi_identifiers` son las columnas que, combinadas (no individualmente),
    podrían servir para reidentificar a alguien; `k_threshold` es el tamaño
    mínimo de grupo aceptable (default 5, alineado con `K_ANONYMITY_THRESHOLD`
    en privacy_agent.py).

    Retorna `metric_value` (k_min, el tamaño del grupo más pequeño),
    `violating_records`/`smallest_group_values` (para poder describir
    concretamente qué combinación de atributos es la más vulnerable) y
    `quasi_identifier_dtypes` (tipos de columna, reutilizados por
    `_build_generalization_recipe` para decidir si generalizar por bins
    numéricos o truncado de texto).
    """
    df = load_dataset(dataset_reference)

    group_sizes = df.groupby(quasi_identifiers).size()
    k_min = int(group_sizes.min())

    violating_groups = group_sizes[group_sizes < k_threshold]
    violating_records = int(violating_groups.sum())

    smallest_group_key = group_sizes.idxmin()
    if not isinstance(smallest_group_key, tuple):
        smallest_group_key = (smallest_group_key,)
    smallest_group_values = dict(zip(quasi_identifiers, smallest_group_key))

    quasi_identifier_dtypes = {column: str(df[column].dtype) for column in quasi_identifiers}

    logger.info(
        "TOOL_INVOKED calculate_k_anonymity dataset=%s qi=%s k_min=%d violating_records=%d",
        dataset_reference, quasi_identifiers, k_min, violating_records,
    )

    return {
        "metric_name": "k_anonymity_min_group_size",
        "metric_value": float(k_min),
        "quasi_identifiers": quasi_identifiers,
        "quasi_identifier_dtypes": quasi_identifier_dtypes,
        "k_threshold": k_threshold,
        "total_records": int(len(df)),
        "equivalence_class_count": int(len(group_sizes)),
        "violating_records": violating_records,
        "smallest_group_values": smallest_group_values,
        "tool_source": "pandas.DataFrame.groupby",
    }


# --- Motor de prescripción determinista (Privacidad) ------------------------


def _build_pii_mitigation_recipe(pii_columns: list[str]) -> str:
    """
    Nota: usa `presidio-anonymizer` (no `hashlib` directo) porque enmascara
    SOLO los tramos de texto detectados como PII dentro de cada celda, no
    la celda completa -- correcto tanto si la columna es texto libre mixto
    como si es 100% PII (email, document_id), a diferencia de un hash de
    celda completa que asume lo segundo.
    """
    columns_literal = ", ".join(f'"{column}"' for column in pii_columns)
    return (
        '# Estándar incumplido: GDPR Art. 5(1)(c) (minimización de datos) y '
        'Art. 25 (privacidad por diseño).\n'
        'from presidio_analyzer import AnalyzerEngine\n'
        'from presidio_anonymizer import AnonymizerEngine\n'
        'from presidio_anonymizer.entities import OperatorConfig\n'
        '\n'
        'analyzer = AnalyzerEngine()  # o el motor con es_core_news_lg ya configurado\n'
        'anonymizer = AnonymizerEngine()\n'
        '\n'
        'def anonymize_cell(value: str) -> str:\n'
        '    results = analyzer.analyze(text=value, language="es")\n'
        '    return anonymizer.anonymize(\n'
        '        text=value, analyzer_results=results,\n'
        '        operators={"DEFAULT": OperatorConfig("hash", {"hash_type": "sha256"})},\n'
        '    ).text\n'
        '\n'
        '# Opción A -- enmascarar solo las entidades PII detectadas dentro de cada celda\n'
        '# (recomendado si la columna mezcla texto libre con datos personales):\n'
        f'for column in [{columns_literal}]:\n'
        '    df[column] = df[column].astype(str).apply(anonymize_cell)\n'
        '\n'
        '# Opción B -- si TODA la columna es PII (ej. email, document_id), suprimirla:\n'
        f'df = df.drop(columns=[{columns_literal}])\n'
    )


def _build_generalization_recipe(quasi_identifiers: list[str], dtypes: dict[str, str]) -> str:
    """
    Arma un snippet de generalización de cuasi-identificadores (técnica
    clásica para aumentar k-anonimidad: reducir la especificidad de cada
    atributo hasta que los grupos de equivalencia crezcan por encima del
    umbral).

    Se decide la estrategia según el tipo de dato: columnas numéricas se
    generalizan por binning (`pd.cut`, agrupando rangos de valores),
    columnas de texto/categóricas se generalizan truncando a los primeros
    caracteres (ej. un código postal completo -> solo su prefijo). No se
    intenta generalizar automáticamente con un valor "correcto" de bins o
    caracteres a truncar, porque eso depende del dominio del dato y de
    cuánta utilidad analítica se puede sacrificar -- se deja como plantilla
    para que un humano la calibre y la vuelva a correr contra
    `calculate_k_anonymity` hasta confirmar que k_min >= 5.
    """
    lines = [
        "# Estándar incumplido: GDPR Art. 5(1)(c) (minimización de datos) y Art. 25",
        "# (privacidad por diseño). Umbral basado en k-anonimidad (Sweeney, 2002),",
        "# el modelo de referencia estándar para riesgo de reidentificación.",
        "import pandas as pd",
        "",
    ]
    for column in quasi_identifiers:
        dtype = dtypes.get(column, "object")
        if dtype.startswith(("int", "float")):
            lines.append(
                f'df["{column}_generalizado"] = pd.cut(df["{column}"], bins=10)  '
                "# ajustar bins al rango real; si es un código (ej. postal) preferir truncar dígitos"
            )
        else:
            lines.append(
                f'df["{column}_generalizado"] = df["{column}"].astype(str).str[:3]  '
                "# truncar especificidad"
            )
    lines.append("")
    lines.append("# Recalcular calculate_k_anonymity tras generalizar para confirmar k_min >= 5.")
    return "\n".join(lines)


@tool
def generate_privacy_prescription(pii_result: dict, k_result: dict) -> dict:
    """
    Motor de prescripción determinista: NO anonimiza ni modifica el
    dataset -- solo evalúa los 2 hallazgos ya producidos (exposición de
    PII, k-anonimidad) contra reglas fijas y adjunta la receta de
    mitigación correspondiente para revisión y ejecución humana.

    Retorna `status` ("COMPLIANT"/"REQUIRES_MITIGATION"), `violaciones`
    (lista de reglas incumplidas con su snippet de código), y
    `recomendacion_ejecutiva`/`code_recipe` como en `generate_fairness_prescription`.
    """
    violaciones: list[dict[str, Any]] = []

    # Regla PII: tolerancia cero. A diferencia de Fairness (donde las
    # métricas admiten una banda de tolerancia estadística), la exposición
    # de PII sin enmascarar es un incumplimiento binario de privacidad por
    # diseño -- cualquier entidad detectada ya es una violación.
    pii_columns = [
        column for column, counts in pii_result["entities_by_column"].items() if sum(counts.values()) > 0
    ]
    if pii_columns:
        violaciones.append(
            {
                "regla": "pii_zero_tolerance",
                "valor_medido": pii_result["metric_value"],
                "umbral": "0 entidades sin enmascarar",
                "columnas_afectadas": pii_columns,
                "code_recipe": _build_pii_mitigation_recipe(pii_columns),
            }
        )

    k_min = k_result["metric_value"]
    if k_min < 5:
        violaciones.append(
            {
                "regla": "k_anonymity_minimum",
                "valor_medido": k_min,
                "umbral": ">= 5",
                "code_recipe": _build_generalization_recipe(
                    k_result["quasi_identifiers"], k_result["quasi_identifier_dtypes"]
                ),
            }
        )

    if not violaciones:
        logger.info("TOOL_INVOKED generate_privacy_prescription status=COMPLIANT")
        return {
            "status": "COMPLIANT",
            "violaciones": [],
            "recomendacion_ejecutiva": (
                "No se detectó PII sin enmascarar ni grupos de equivalencia por debajo de "
                "k=5. No se requiere mitigación en esta ejecución."
            ),
            "code_recipe": None,
        }

    recomendacion_ejecutiva = (
        f"Se detectaron {len(violaciones)} violación(es) de privacidad: "
        f"{[v['regla'] for v in violaciones]}. Se adjunta un snippet de mitigación por cada "
        f"una; el auditor no las aplica -- requieren revisión y ejecución humana. "
        "Estándares de referencia: GDPR Art. 5(1)(c) (minimización de datos) y Art. 25 "
        "(privacidad por diseño); el umbral de k-anonimidad sigue el modelo estándar de "
        "Sweeney (2002) para riesgo de reidentificación."
    )
    code_recipe = "\n\n".join(violacion["code_recipe"] for violacion in violaciones)

    logger.info(
        "TOOL_INVOKED generate_privacy_prescription status=REQUIRES_MITIGATION violaciones=%d",
        len(violaciones),
    )

    return {
        "status": "REQUIRES_MITIGATION",
        "violaciones": violaciones,
        "recomendacion_ejecutiva": recomendacion_ejecutiva,
        "code_recipe": code_recipe,
    }
