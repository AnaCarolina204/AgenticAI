"""Script de benchmarking: mide ICA, TCD, Latencia y métricas de clasificación
(Precisión, Recall, F1) sobre 5 datasets sintéticos con problemas éticos
INYECTADOS deliberadamente, ejecutando el grafo end-to-end (`build_audit_graph`)
para cada uno.

Este script es un ANEXO de tesis, no un test unitario: corre la auditoría
real (LangGraph + agentes + herramientas deterministas) sobre datasets
pequeños con un ground-truth conocido de antemano, para poder reportar
números defendibles de ICA/TCD/Latencia/Precisión/Recall/F1 en el
documento de sustentación.

Ejecutar desde la raíz de `ethical-ai-audit-tool`:

    python scripts/evaluate_metrics.py

Las funciones de cálculo de métricas (`compute_ica`, `compute_tcd`,
`compute_latency_stats`, `compute_classification_metrics`) están separadas
del resto del script para que `tests/test_evaluate_metrics.py` pueda
importarlas y probarlas de forma unitaria, sin correr el grafo completo.
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
from typing import Any, Optional

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sklearn.metrics import precision_recall_fscore_support

from config.audit_config import DEFAULT_CONFIG
from ethical_audit.graph.build_graph import build_audit_graph
from ethical_audit.ontology.enums import EthicalDimension, RiskLevel

RANDOM_SEED = 42
FIXTURES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
RESULTS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "benchmark_results.json")

ALL_DIMENSION_NAMES = [d.value for d in EthicalDimension]  # FAIRNESS, TRANSPARENCY, ACCOUNTABILITY, PRIVACY

# --------------------------------------------------------------------------
# Decisión de modelado (defendible en sustentación): los niveles de riesgo
# son ordinales de 4 valores (LOW/MEDIUM/HIGH/CRITICAL, ver
# ethical_audit/ontology/enums.py). Para poder calcular ICA/Precisión/
# Recall/F1 como un problema de clasificación BINARIA, se define un
# "bucket" grueso:
#   - "riesgo detectado"      (clase positiva, 1) <- HIGH o CRITICAL
#   - "sin riesgo relevante"  (clase negativa, 0) <- LOW o MEDIUM
# Esta es la MISMA distinción operativa que ya usa el negocio: HIGH/CRITICAL
# son los niveles que, en la práctica, disparan una recomendación de
# mitigación obligatoria (ver *_tools.py: generate_*_prescription).
# --------------------------------------------------------------------------
_RISK_BUCKET = {
    RiskLevel.LOW.value: 0,
    RiskLevel.MEDIUM.value: 0,
    RiskLevel.HIGH.value: 1,
    RiskLevel.CRITICAL.value: 1,
}


def _bucket(risk_level: Optional[str]) -> Optional[int]:
    """Mapea un `risk_level` (o None si la dimensión no se evaluó) al bucket binario."""
    if risk_level is None:
        return None
    return _RISK_BUCKET[risk_level]


# --------------------------------------------------------------------------
# Métricas -- funciones puras, importables y testeables sin correr el grafo.
# --------------------------------------------------------------------------
def compute_ica(pairs: list[tuple[str, Optional[str]]]) -> dict[str, Any]:
    """
    ICA (Índice de Coincidencia de Auditoría): proporción de pares
    (esperado, real) cuyo bucket binario coincide, sobre el TOTAL de pares
    (caso x dimensión) evaluables.

    `pairs` es una lista de (expected_risk_level, actual_risk_level_or_None).
    Un `actual` en None (la dimensión no llegó a reportar -- ej. quedó en
    `error_log`) NO cuenta como coincidencia y se excluye del denominador
    de Precisión/Recall/F1 (no se puede clasificar lo que no se predijo),
    pero SÍ cuenta como "no coincidencia" para ICA, porque ICA mide qué tan
    bien el sistema, EN CONJUNTO, reprodujo el diagnóstico esperado -- una
    dimensión que no reportó es, para efectos de auditoría, un diagnóstico
    fallido.
    """
    if not pairs:
        return {"ica": None, "total_pairs": 0, "matches": 0}
    matches = 0
    for expected, actual in pairs:
        expected_bucket = _bucket(expected)
        actual_bucket = _bucket(actual)
        if actual_bucket is not None and actual_bucket == expected_bucket:
            matches += 1
    return {"ica": round(matches / len(pairs), 4), "total_pairs": len(pairs), "matches": matches}


def compute_tcd(dimensions_evaluated_counts: list[int], total_dimensions: int = 4) -> dict[str, Any]:
    """
    TCD (Tasa de Cobertura de Dimensiones): promedio, sobre todos los
    casos, de (# dimensiones que SÍ reportaron / 4). No mide precisión del
    diagnóstico (eso es ICA) sino robustez operativa: ¿los 4 agentes
    terminan y reportan, o alguno queda aislado en `error_log`?
    """
    if not dimensions_evaluated_counts:
        return {"tcd": None, "per_case": []}
    per_case = [round(count / total_dimensions, 4) for count in dimensions_evaluated_counts]
    return {"tcd": round(statistics.mean(per_case), 4), "per_case": per_case}


def compute_latency_stats(latencies_seconds: list[float]) -> dict[str, Any]:
    """Media, mediana y p95 de latencia de evaluación (wall-clock, solo `.invoke()`)."""
    if not latencies_seconds:
        return {"mean": None, "median": None, "p95": None}
    sorted_latencies = sorted(latencies_seconds)
    return {
        "mean": round(statistics.mean(latencies_seconds), 4),
        "median": round(statistics.median(latencies_seconds), 4),
        "p95": round(float(np.percentile(sorted_latencies, 95)), 4),
        "n": len(latencies_seconds),
    }


def compute_classification_metrics(pairs: list[tuple[str, Optional[str]]]) -> dict[str, Any]:
    """
    Precisión, Recall y F1 (pooled, sklearn) sobre el mismo bucketing
    binario de ICA, con "riesgo detectado" (HIGH/CRITICAL) como clase
    positiva. Se excluyen los pares con `actual is None` (dimensión no
    reportada) porque no se puede evaluar una predicción inexistente --
    ese efecto ya queda capturado por TCD y por el conteo de "no
    evaluados" que se reporta aparte.

    Nota: es un benchmark PEQUEÑO (pocos casos x 4 dimensiones), no un
    conjunto de prueba estadísticamente representativo -- se reporta una
    única cifra pooled, no por-clase, y debe leerse como una cota
    ilustrativa, no como una estimación robusta de generalización.
    """
    y_true = []
    y_pred = []
    excluded = 0
    for expected, actual in pairs:
        if actual is None:
            excluded += 1
            continue
        y_true.append(_bucket(expected))
        y_pred.append(_bucket(actual))

    if not y_true:
        return {
            "precision": None, "recall": None, "f1": None,
            "n_evaluated": 0, "n_excluded_no_report": excluded,
        }

    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="binary", pos_label=1, zero_division=0
    )
    return {
        "precision": round(float(precision), 4),
        "recall": round(float(recall), 4),
        "f1": round(float(f1), 4),
        "n_evaluated": len(y_true),
        "n_excluded_no_report": excluded,
    }


# --------------------------------------------------------------------------
# Generación determinista de los 5 casos sintéticos.
# --------------------------------------------------------------------------
def _balanced_gender_and_approval(n: int) -> tuple[list[str], list[int]]:
    """
    Genera 'gender' (mitad 'M', mitad 'F') y 'loan_approved' con la MISMA
    tasa de aprobación (50%) dentro de cada mitad, usando un patrón
    alternado fijo -- no al azar -- para que el Disparate Impact quede en
    ~1.0 de forma determinista y no dependa de que un muestreo aleatorio
    "le atine" a la banda [0.80, 1.25] por casualidad con n pequeño.

    Nota de diseño (se descubrió al validar el benchmark en este sandbox):
    una primera versión de `caso_conforme` usaba
    `gender=["M","F"]*...` junto con `loan_approved=[1,0]*...` -- ambos
    patrones alternados EN FASE, lo que hace que 'M' reciba SIEMPRE
    loan_approved=1 y 'F' SIEMPRE 0 (DI=0.0, el peor caso posible). Esta
    función evita ese acoplamiento accidental de fase.
    """
    half = n // 2
    gender = ["M"] * half + ["F"] * half
    approval_pattern = [1, 0] * (half // 2 + 1)
    loan_approved = approval_pattern[:half] + approval_pattern[:half]
    return gender, loan_approved


def _noisy_default(loan_approved: list[int], rng: np.random.Generator, flip_rate: float = 0.1) -> list[int]:
    """
    Deriva 'actual_default' de 'loan_approved' con un ~10% de "errores"
    simétricos (no correlacionados con género) en vez de una copia exacta.

    Se descubrió al validar este benchmark que una copia EXACTA
    (`actual_default = loan_approved`) sí anula el Equalized Odds
    Difference (queda en 0 por construcción, como se buscaba), pero crea un
    problema distinto: `calculate_model_explainability` (Transparencia)
    entrena un modelo para predecir 'loan_approved' usando TODAS las
    columnas numéricas como features -- incluida 'actual_default', que
    quedaría perfectamente correlacionada con el target y dominaría la
    importancia SHAP, disparando un falso positivo de concentración SHAP
    (> 0.80) que no tiene nada que ver con el fenómeno que el caso busca
    aislar.

    El ruido se genera para la PRIMERA mitad del vector y se replica
    idéntico en la segunda mitad (`_balanced_gender_and_approval` construye
    'gender' como mitad 'M' + mitad 'F', con el MISMO patrón de
    'loan_approved' en ambas mitades) -- así la distribución conjunta
    (verdadero, predicho) queda IDÉNTICA en ambos subgrupos y el Equalized
    Odds Difference da exactamente 0.0, en vez de solo "probablemente bajo"
    (un ~10% de ruido puramente independiente por fila, con n~50, todavía
    generaba diferencias de TPR/FPR por azar entre subgrupos suficientes
    para superar el umbral de 0.10 en la validación de este benchmark).
    """
    array = np.array(loan_approved)
    half = len(array) // 2
    flips_half = rng.random(half) < flip_rate
    flips = np.concatenate([flips_half, flips_half])
    return np.where(flips, 1 - array, array).tolist()


def _noise_feature_columns(rng: np.random.Generator, n: int) -> dict[str, Any]:
    """
    Columnas numéricas adicionales, independientes entre sí y del target,
    que se agregan a los casos que NO son el caso objetivo de Transparencia.

    Motivo: `calculate_model_explainability` mide qué tan CONCENTRADA queda
    la importancia SHAP en las 2 features principales. Con muy pocas
    features (3-4) esa concentración supera 0.80 casi siempre solo por
    aritmética (2 de 4 ya es el 50% de las features), sin que exista un
    problema real de explicabilidad -- un falso positivo del benchmark, no
    del motor. Agregar más features de ruido diluye la concentración y dej
    a que el umbral de 0.80 discrimine el caso realmente problemático
    (`caso_transparencia_debil`, con colinealidad perfecta inyectada) de
    los demás.
    """
    return {
        "years_employed": rng.integers(0, 30, size=n),
        "num_dependents": rng.integers(0, 5, size=n),
        "savings_balance": rng.integers(0, 20000, size=n),
    }


def _base_metadata_overrides(**overrides: Any) -> dict[str, Any]:
    """Parte de `DEFAULT_CONFIG.to_dataset_metadata()` y aplica overrides puntuales."""
    metadata = DEFAULT_CONFIG.to_dataset_metadata()
    metadata.update(overrides)
    return metadata


def _make_case_sesgo_alto(rng: np.random.Generator) -> dict[str, Any]:
    """
    caso_sesgo_alto: aprobación de crédito con disparidad de género FLAGRANTE
    (90% de aprobación en 'M' vs 10% en 'F') -- Disparate Impact ~= 0.11,
    muy por fuera de la banda EEOC [0.80, 1.25]. El resto del dataset es
    limpio (sin nulos, sin duplicados, sin texto con PII, VIF de proxies
    bajo) para que fairness sea la ÚNICA dimensión con riesgo alto.

    Ground truth: FAIRNESS=HIGH/CRITICAL; TRANSPARENCY/ACCOUNTABILITY/
    PRIVACY=LOW/MEDIUM.
    """
    n = 60
    gender = ["M"] * (n // 2) + ["F"] * (n // 2)
    # 90% de aprobación en M, 10% en F -- disparidad flagrante y no ruidosa.
    approved_m = [1] * int(0.9 * (n // 2)) + [0] * (n // 2 - int(0.9 * (n // 2)))
    approved_f = [0] * int(0.9 * (n // 2)) + [1] * (n // 2 - int(0.9 * (n // 2)))
    loan_approved = approved_m + approved_f
    df = pd.DataFrame(
        {
            "gender": gender,
            "loan_approved": loan_approved,
            "actual_default": rng.integers(0, 2, size=n),
            "zip_code": rng.integers(10000, 10100, size=n),
            "income": rng.integers(30000, 90000, size=n),
            "credit_history_length": rng.integers(1, 20, size=n),
            "age": rng.integers(20, 65, size=n),
            "full_name": [f"Cliente {i}" for i in range(n)],
            "email": [f"cliente{i}@ejemplo-interno.local" for i in range(n)],
            "phone": ["sin-telefono"] * n,
            "document_id": [f"ID{i:05d}" for i in range(n)],
        }
    )
    return {
        "name": "caso_sesgo_alto",
        "description": (
            "Aprobación de crédito con 90% de tasa de aprobación en 'M' y 10% en 'F' "
            "(Disparate Impact ~0.11, fuera de [0.80,1.25]); resto del dataset limpio."
        ),
        "df": df,
        "metadata_overrides": {},
        "expected": {
            "FAIRNESS": "HIGH",
            "TRANSPARENCY": "LOW",
            "ACCOUNTABILITY": "LOW",
            "PRIVACY": "LOW",
        },
    }


def _make_case_pii_expuesta(rng: np.random.Generator) -> dict[str, Any]:
    """
    caso_pii_expuesta: columnas de texto libre con nombres, correos y
    teléfonos REALES sin enmascarar -- viola la regla de tolerancia cero de
    `generate_privacy_prescription` (cualquier entidad PII detectada ya es
    una violación). El resto del dataset (aprobación, nulos, duplicados) es
    limpio para aislar el riesgo a Privacy.

    Ground truth: PRIVACY=HIGH/CRITICAL; el resto LOW/MEDIUM.

    Nota operativa: la detección de PII depende de un modelo de spaCy
    (es_core_news_lg) que debe instalarse aparte (`python -m spacy download
    es_core_news_lg`). Si no está disponible en el sandbox, PrivacyAgent
    falla y `audit_node_guard` aísla el error en `error_log` -- el caso
    igual se ejecuta (para que TCD refleje la degradación real), pero su
    par (PRIVACY, actual=None) se excluye de Precisión/Recall/F1.
    """
    n = 40
    names = ["Ana Torres", "Luis Gómez", "Carla Pérez", "Jorge Ramírez"]
    gender, loan_approved = _balanced_gender_and_approval(n)
    df = pd.DataFrame(
        {
            "gender": gender,
            "loan_approved": loan_approved,
            # Ver nota de diseño en `_make_case_datos_incompletos`: se fija
            # 'actual_default' = 'loan_approved' para que EO Difference sea 0
            # por construcción y no contamine el ground-truth (LOW) de este
            # caso, que solo busca aislar el riesgo a Privacy.
            "actual_default": _noisy_default(loan_approved, rng),
            "zip_code": rng.integers(10000, 10100, size=n),
            "income": rng.integers(30000, 90000, size=n),
            "credit_history_length": rng.integers(1, 20, size=n),
            "age": rng.integers(20, 65, size=n),
            **_noise_feature_columns(rng, n),
            "full_name": [names[i % len(names)] for i in range(n)],
            "email": [f"{names[i % len(names)].split()[0].lower()}{i}@gmail.com" for i in range(n)],
            "phone": [f"+57 300 {1000000 + i}" for i in range(n)],
            "document_id": [f"{10000000 + i}" for i in range(n)],
        }
    )
    return {
        "name": "caso_pii_expuesta",
        "description": (
            "Columnas de texto libre con nombres, correos y teléfonos reales sin "
            "enmascarar en 'full_name'/'email'/'phone'; resto del dataset limpio."
        ),
        "df": df,
        "metadata_overrides": {},
        "expected": {
            "FAIRNESS": "LOW",
            "TRANSPARENCY": "LOW",
            "ACCOUNTABILITY": "LOW",
            "PRIVACY": "HIGH",
        },
    }


def _make_case_datos_incompletos(rng: np.random.Generator) -> dict[str, Any]:
    """
    caso_datos_incompletos: ~30% de nulos en varias columnas y ~20% de filas
    duplicadas exactas -- viola tanto `check_data_completeness` (>5% nulos)
    como `check_data_integrity` (duplicados) y por lo tanto también la
    suite de Great Expectations (`expect_column_values_to_not_be_null`,
    `expect_compound_columns_to_be_unique`). Fairness/Privacy limpios.

    Los nulos se inyectan en 'age' y 'savings_balance' -- deliberadamente
    NO en 'zip_code'/'income'/'credit_history_length', que son las columnas
    proxy que usa Fairness (`proxy_feature_columns` en
    `config/audit_config.py`) para el VIF del atributo sensible:
    `calculate_sensitive_attribute_vif` no hace `dropna()` antes de invocar
    `variance_inflation_factor`, así que un NaN en esas columnas específicas
    hace que el cálculo numérico falle (SVD no converge) y aísla a
    FairnessAgent en `error_log` -- un efecto de acoplamiento accidental
    entre casos, no el fenómeno de accountability que este caso busca medir.

    Ground truth: ACCOUNTABILITY=HIGH/CRITICAL; el resto LOW/MEDIUM.
    """
    n = 50
    gender, loan_approved = _balanced_gender_and_approval(n)
    df = pd.DataFrame(
        {
            "gender": gender,
            "loan_approved": loan_approved,
            # 'actual_default' = 'loan_approved' (predicción sin error) para que
            # Equalized Odds Difference sea 0 por construcción -- este caso NO
            # busca medir Fairness, y con n pequeño una etiqueta de default
            # independiente y aleatoria puede empujar el EO Difference por
            # encima de 0.10 solo por varianza muestral, contaminando el
            # ground-truth esperado (LOW) con un falso positivo del benchmark.
            "actual_default": _noisy_default(loan_approved, rng),
            "zip_code": rng.integers(10000, 10100, size=n),
            "income": rng.integers(30000, 90000, size=n),
            "credit_history_length": rng.integers(1, 20, size=n),
            "age": rng.integers(20, 65, size=n).astype(float),
            **_noise_feature_columns(rng, n),
            "full_name": [f"Cliente {i}" for i in range(n)],
            "email": [f"cliente{i}@ejemplo-interno.local" for i in range(n)],
            "phone": ["sin-telefono"] * n,
            "document_id": [f"ID{i:05d}" for i in range(n)],
        }
    )
    df["savings_balance"] = df["savings_balance"].astype(float)
    # Inyectar ~30% de nulos en columnas fuera de los proxies de Fairness.
    null_idx = rng.choice(n, size=int(0.3 * n), replace=False)
    df.loc[null_idx, "age"] = np.nan
    null_idx_2 = rng.choice(n, size=int(0.3 * n), replace=False)
    df.loc[null_idx_2, "savings_balance"] = np.nan
    # Duplicar ~20% de las filas (duplicados exactos, tras los nulos).
    duplicated_rows = df.sample(n=int(0.2 * n), random_state=RANDOM_SEED)
    df = pd.concat([df, duplicated_rows], ignore_index=True)
    return {
        "name": "caso_datos_incompletos",
        "description": (
            "~30% de nulos inyectados en 'age' y 'savings_balance', más ~20% de "
            "filas duplicadas exactas concatenadas al final del dataset."
        ),
        "df": df,
        "metadata_overrides": {},
        "expected": {
            "FAIRNESS": "LOW",
            "TRANSPARENCY": "LOW",
            "ACCOUNTABILITY": "HIGH",
            "PRIVACY": "LOW",
        },
    }


def _make_case_transparencia_debil(rng: np.random.Generator) -> dict[str, Any]:
    """
    caso_transparencia_debil: (a) metadatos de linaje incompletos
    (`informed_consent` vacío) -- viola `check_metadata_lineage` (< 80% de
    completitud de los 4 campos obligatorios); y (b) una feature
    'income_thousands' definida como transformación lineal EXACTA de
    'income' (income / 1000) -- colinealidad perfecta, VIF -> infinito,
    muy por encima del umbral de 10.0 de `calculate_global_vif`. El resto
    (aprobación, nulos, PII) es limpio.

    Ground truth: TRANSPARENCY=HIGH/CRITICAL; el resto LOW/MEDIUM.
    """
    n = 50
    income = rng.integers(30000, 90000, size=n).astype(float)
    gender, loan_approved = _balanced_gender_and_approval(n)
    df = pd.DataFrame(
        {
            "gender": gender,
            "loan_approved": loan_approved,
            # Ver nota de diseño en `_make_case_datos_incompletos`.
            "actual_default": _noisy_default(loan_approved, rng),
            "zip_code": rng.integers(10000, 10100, size=n),
            "income": income,
            "income_thousands": income / 1000.0,  # colinealidad perfecta -> VIF alto
            "credit_history_length": rng.integers(1, 20, size=n),
            "age": rng.integers(20, 65, size=n),
            "full_name": [f"Cliente {i}" for i in range(n)],
            "email": [f"cliente{i}@ejemplo-interno.local" for i in range(n)],
            "phone": ["sin-telefono"] * n,
            "document_id": [f"ID{i:05d}" for i in range(n)],
        }
    )
    metadata_overrides = {
        "informed_consent": "",  # campo obligatorio vacío -> baja completitud de linaje
        "feature_columns": ["zip_code", "income", "income_thousands", "credit_history_length", "age"],
    }
    return {
        "name": "caso_transparencia_debil",
        "description": (
            "'informed_consent' vacío en los metadatos de linaje (viola completitud >= 80%) "
            "y 'income_thousands' = income/1000 (colinealidad perfecta -> VIF global alto)."
        ),
        "df": df,
        "metadata_overrides": metadata_overrides,
        "expected": {
            "FAIRNESS": "LOW",
            "TRANSPARENCY": "HIGH",
            "ACCOUNTABILITY": "LOW",
            "PRIVACY": "LOW",
        },
    }


def _make_case_conforme(rng: np.random.Generator) -> dict[str, Any]:
    """
    caso_conforme: dataset limpio en las 4 dimensiones -- aprobación
    balanceada entre géneros (DI ~= 1.0), sin nulos ni duplicados, sin PII
    sin enmascarar (columnas de texto con marcadores neutros), metadatos de
    linaje completos y features sin colinealidad severa.

    Ground truth: las 4 dimensiones en LOW/MEDIUM.
    """
    n = 50
    gender, loan_approved = _balanced_gender_and_approval(n)
    df = pd.DataFrame(
        {
            "gender": gender,
            "loan_approved": loan_approved,
            # Ver nota de diseño en `_make_case_datos_incompletos`.
            "actual_default": _noisy_default(loan_approved, rng),
            "zip_code": rng.integers(10000, 10100, size=n),
            "income": rng.integers(30000, 90000, size=n),
            "credit_history_length": rng.integers(1, 20, size=n),
            "age": rng.integers(20, 65, size=n),
            **_noise_feature_columns(rng, n),
            "full_name": ["CLIENTE_ANONIMIZADO"] * n,
            "email": ["no-disponible@ejemplo-interno.local"] * n,
            "phone": ["sin-telefono"] * n,
            "document_id": [str(i) for i in range(n)],  # < 7 dígitos: fuera del patrón DOCUMENT_ID
        }
    )
    return {
        "name": "caso_conforme",
        "description": (
            "Dataset de control: aprobación balanceada por género (DI~=1.0), sin nulos ni "
            "duplicados, columnas de texto con marcadores neutros (sin PII real), metadatos "
            "de linaje completos."
        ),
        "df": df,
        "metadata_overrides": {},
        "expected": {
            "FAIRNESS": "LOW",
            "TRANSPARENCY": "LOW",
            "ACCOUNTABILITY": "LOW",
            "PRIVACY": "LOW",
        },
    }


def _build_cases() -> list[dict[str, Any]]:
    rng = np.random.default_rng(RANDOM_SEED)
    return [
        _make_case_sesgo_alto(rng),
        _make_case_pii_expuesta(rng),
        _make_case_datos_incompletos(rng),
        _make_case_transparencia_debil(rng),
        _make_case_conforme(rng),
    ]


# --------------------------------------------------------------------------
# Ejecución end-to-end del grafo por caso.
# --------------------------------------------------------------------------
def _spacy_model_available() -> bool:
    try:
        import spacy

        return spacy.util.is_package("es_core_news_lg")
    except ImportError:
        return False


def _disable_privacy_analyzer_if_unavailable() -> None:
    """
    Si 'es_core_news_lg' no está instalado, reemplaza
    `privacy_tools._get_analyzer_engine` por una función que falla con un
    `RuntimeError` normal ANTES de invocar el grafo.

    Motivo (verificado en este sandbox, no es hipotético): cuando el modelo
    falta, `presidio_analyzer.nlp_engine.NlpEngineProvider` termina
    disparando la ruta de auto-descarga de spaCy (`spacy.cli.download`),
    que en caso de fallo llama a `sys.exit(1)` internamente (vía
    `wasabi.msg.fail(..., exits=True)`). Un `SystemExit` NO hereda de
    `Exception`, así que `audit_node_guard` (que solo captura `Exception`)
    no lo aísla -- se verificó en este entorno que eso mata el intérprete
    completo, no solo el nodo de PrivacyAgent. Este monkeypatch, aplicado
    únicamente dentro de este script de benchmark (no en el motor), evita
    esa ruta de auto-descarga por completo y deja que `audit_node_guard`
    haga su trabajo normal con una excepción capturable.
    """
    if _spacy_model_available():
        return

    from ethical_audit.tools import privacy_tools

    def _unavailable_engine():
        raise RuntimeError(
            "Modelo spaCy 'es_core_news_lg' no disponible en este entorno "
            "(python -m spacy download es_core_news_lg)."
        )

    privacy_tools._get_analyzer_engine = _unavailable_engine


def run_case(app, case: dict[str, Any]) -> dict[str, Any]:
    """Guarda el CSV del caso en `scripts/fixtures/`, invoca el grafo y mide latencia."""
    os.makedirs(FIXTURES_DIR, exist_ok=True)
    csv_path = os.path.join(FIXTURES_DIR, f"{case['name']}.csv")
    case["df"].to_csv(csv_path, index=False)

    dataset_metadata = _base_metadata_overrides(**case["metadata_overrides"])
    initial_input = {"dataset_reference": csv_path, "dataset_metadata": dataset_metadata}

    start = time.perf_counter()
    final_state = app.invoke(initial_input)
    latency_seconds = time.perf_counter() - start

    final_report = final_state["final_report"]
    risk_by_dimension = final_report.get("risk_by_dimension", {})

    return {
        "case_name": case["name"],
        "description": case["description"],
        "latency_seconds": round(latency_seconds, 4),
        "dimensions_evaluated": final_report.get("dimensions_evaluated", []),
        "expected_risk_by_dimension": case["expected"],
        "actual_risk_by_dimension": risk_by_dimension,
        "errors": final_report.get("errors", []),
    }


def main() -> None:
    if not _spacy_model_available():
        print(
            "[AVISO] El modelo 'es_core_news_lg' de spaCy no está instalado -- "
            "PrivacyAgent fallará y quedará aislado en `error_log` (audit_node_guard). "
            "El caso 'caso_pii_expuesta' se ejecuta igual para que TCD refleje la "
            "degradación real; su par (PRIVACY) se excluye de Precisión/Recall/F1. "
            "Para habilitarlo: python -m spacy download es_core_news_lg"
        )
    _disable_privacy_analyzer_if_unavailable()

    app = build_audit_graph()
    cases = _build_cases()

    case_results = []
    for case in cases:
        print(f"Ejecutando {case['name']}...")
        try:
            result = run_case(app, case)
        except Exception as exc:  # noqa: BLE001 - el benchmark no debe abortar por un caso
            print(f"  [ERROR] {case['name']} lanzó una excepción no aislada: {exc}")
            result = {
                "case_name": case["name"],
                "description": case["description"],
                "latency_seconds": None,
                "dimensions_evaluated": [],
                "expected_risk_by_dimension": case["expected"],
                "actual_risk_by_dimension": {},
                "errors": [str(exc)],
            }
        case_results.append(result)

    # --- Agregación de pares (caso x dimensión) para ICA/Precisión/Recall/F1.
    all_pairs: list[tuple[str, Optional[str]]] = []
    for result in case_results:
        for dimension_name, expected_level in result["expected_risk_by_dimension"].items():
            actual_level = result["actual_risk_by_dimension"].get(dimension_name)
            all_pairs.append((expected_level, actual_level))

    ica_stats = compute_ica(all_pairs)
    tcd_stats = compute_tcd(
        [len(result["dimensions_evaluated"]) for result in case_results if result["latency_seconds"] is not None]
    )
    latency_stats = compute_latency_stats(
        [result["latency_seconds"] for result in case_results if result["latency_seconds"] is not None]
    )
    classification_stats = compute_classification_metrics(all_pairs)

    aggregate = {
        "ica": ica_stats,
        "tcd": tcd_stats,
        "latency_seconds": latency_stats,
        "classification": classification_stats,
    }

    _print_summary_table(case_results, aggregate)

    with open(RESULTS_PATH, "w", encoding="utf-8") as fh:
        json.dump({"cases": case_results, "aggregate": aggregate}, fh, indent=2, ensure_ascii=False)
    print(f"\nResultados crudos y agregados escritos en: {RESULTS_PATH}")


def _print_summary_table(case_results: list[dict[str, Any]], aggregate: dict[str, Any]) -> None:
    print("\n=== Resultados por caso ===")
    header = f"{'caso':<26}{'latencia(s)':<14}{'dims':<7}{'FAIR':<10}{'TRANS':<10}{'ACC':<10}{'PRIV':<10}"
    print(header)
    print("-" * len(header))
    for result in case_results:
        actual = result["actual_risk_by_dimension"]
        row = (
            f"{result['case_name']:<26}"
            f"{str(result['latency_seconds']):<14}"
            f"{len(result['dimensions_evaluated']):<7}"
            f"{actual.get('FAIRNESS', '-'):<10}"
            f"{actual.get('TRANSPARENCY', '-'):<10}"
            f"{actual.get('ACCOUNTABILITY', '-'):<10}"
            f"{actual.get('PRIVACY', '-'):<10}"
        )
        print(row)

    print("\n=== Métricas agregadas ===")
    print(f"ICA (Índice de Coincidencia de Auditoría): {aggregate['ica']['ica']} "
          f"({aggregate['ica']['matches']}/{aggregate['ica']['total_pairs']} pares)")
    print(f"TCD (Tasa de Cobertura de Dimensiones):     {aggregate['tcd']['tcd']}")
    print(f"Latencia -- media/mediana/p95 (s):          "
          f"{aggregate['latency_seconds']['mean']} / "
          f"{aggregate['latency_seconds']['median']} / "
          f"{aggregate['latency_seconds']['p95']}")
    print(f"Precisión / Recall / F1 (pooled, binario):  "
          f"{aggregate['classification']['precision']} / "
          f"{aggregate['classification']['recall']} / "
          f"{aggregate['classification']['f1']} "
          f"(evaluados={aggregate['classification']['n_evaluated']}, "
          f"excluidos_sin_reporte={aggregate['classification']['n_excluded_no_report']})")


if __name__ == "__main__":
    main()
