"""Datos sintéticos con una disparidad PLANTADA de tamaño conocido, para validar a los agentes de la Capa 2.

La verdad se conoce por construcción (no depende de etiquetadores): si se siembra una razón de tasas de 0,5, el agente
debe recuperarla; si se siembra una razón de 1,0, no debe inventar nada (la tasa de falsas alarmas debe ser ≈ alfa).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def disparity_dataset(sizes: dict[str, int], rates: dict[str, float], seed: int = 0) -> pd.DataFrame:
    """Una fila por persona: `grupo` y `resultado` (1 = favorable) con la tasa favorable indicada para cada grupo."""
    rng = np.random.default_rng(seed)
    parts = [
        pd.DataFrame({"grupo": name, "resultado": (rng.random(n) < rates[name]).astype(int)})
        for name, n in sizes.items()
    ]
    df = pd.concat(parts, ignore_index=True).sample(frac=1.0, random_state=seed).reset_index(drop=True)
    df.insert(0, "id_persona", range(len(df)))
    return df


def missingness_dataset(n: int = 3000, kind: str = "mcar", seed: int = 0, rate: float = 0.3) -> pd.DataFrame:
    """Dataset donde a una parte de las filas les falta Y (`resultado`), con un mecanismo de faltantes SEMBRADO:

    - `none`: no falta ninguna.   - `mcar`: faltan al azar con probabilidad `rate`.
    - `group`: faltan más en el grupo B (40 %) que en el A (15 %).   - `mar`: faltan más cuando `x1` es alto.
    - `mnar`: faltan más cuando el PROPIO resultado es favorable (no observable: el agente no puede verlo).
    """
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "id_persona": range(n), "grupo": rng.choice(["A", "B"], n),
        "x1": rng.normal(size=n), "x2": rng.choice(["u", "v", "w"], n), "x3": rng.normal(size=n),
    })
    y = (rng.random(n) < 0.5).astype(float)
    if kind == "none":
        p = np.zeros(n)
    elif kind == "mcar":
        p = np.full(n, rate)
    elif kind == "group":
        p = np.where(df.grupo == "B", 0.40, 0.15)
    elif kind == "mar":
        p = 1 / (1 + np.exp(-(2.0 * df.x1.to_numpy() - 1.0)))
    elif kind == "mnar":
        p = np.where(y == 1, 0.5, 0.1)
    else:
        raise ValueError(f"mecanismo desconocido: {kind}")
    df["resultado"] = np.where(rng.random(n) < p, np.nan, y)
    return df


def conditional_dataset(
    n_per_group: int = 3000, mechanism: str = "mediated", seed: int = 0, group_effect: float = -0.9
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Dos grupos (A = referencia, B) y un factor legítimo `formacion` (+ `horas`, ruido) con la verdad CONOCIDA:

    - `mediated`: B tiene menos `formacion` y el resultado depende SOLO de `formacion`. Hay brecha marginal grande, pero
      ninguna brecha directa: al comparar con el mismo perfil debe desaparecer.
    - `direct`: además B tiene un efecto directo `group_effect` (en log-odds) sobre el resultado: debe persistir.
    - `none`: ni diferencias en `formacion` ni efecto directo.

    Devuelve (datos, verdad) donde la verdad es la razón estandarizada B/A calculada con los coeficientes sembrados.
    """
    rng = np.random.default_rng(seed)
    n = 2 * n_per_group
    group = np.array(["A"] * n_per_group + ["B"] * n_per_group)
    shift = {"mediated": -1.0, "direct": -1.0, "none": 0.0}[mechanism]
    formacion = rng.normal(np.where(group == "B", shift, 0.0), 1.0)
    horas = rng.normal(size=n)
    direct = group_effect if mechanism == "direct" else 0.0
    eta = -0.3 + 1.1 * formacion + 0.2 * horas
    y = (rng.random(n) < 1 / (1 + np.exp(-(eta + direct * (group == "B"))))).astype(int)
    df = pd.DataFrame({"id_persona": range(n), "grupo": group, "formacion": formacion, "horas": horas,
                       "region": rng.choice(["n", "s", "c"], n), "resultado": y}).sample(frac=1.0, random_state=seed).reset_index(drop=True)
    # Verdad: tasa si todos fueran B frente a todos A, con la distribución de factores de la muestra y los coeficientes sembrados.
    base = -0.3 + 1.1 * df.formacion.to_numpy() + 0.2 * df.horas.to_numpy()
    truth = float((1 / (1 + np.exp(-(base + direct)))).mean() / (1 / (1 + np.exp(-base))).mean())
    return df, {"standardized_ratio_B_over_A": truth}


def kanon_dataset(class_sizes: list[int], seed: int = 0) -> pd.DataFrame:
    """Dataset con clases de equivalencia de tamaño CONOCIDO sobre los cuasi-identificadores (`zona`, `franja_edad`, `sexo`):
    la verdad de k, de los registros únicos y del riesgo se calcula a mano a partir de `class_sizes`."""
    rng = np.random.default_rng(seed)
    rows = []
    for i, size in enumerate(class_sizes):
        rows += [{"zona": f"z{i % 7}", "franja_edad": f"e{i // 7}", "sexo": "F" if i % 2 else "M", "diagnostico": rng.choice(["a", "b"])}] * size
    df = pd.DataFrame(rows).sample(frac=1.0, random_state=seed).reset_index(drop=True)
    df.insert(0, "id_fila", range(len(df)))
    return df


def error_dataset(sizes: dict[str, int], tpr: dict[str, float], fpr: dict[str, float], base_rate: float = 0.5, seed: int = 0,
                  hide_truth_when_rejected: float = 0.0) -> pd.DataFrame:
    """Decisión registrada frente a un resultado real, con tasas de error PLANTADAS por grupo.
    `real` = 1 con probabilidad `base_rate` (igual en todos los grupos); `decision` = 1 con probabilidad `tpr[g]` si real=1 y `fpr[g]` si real=0.
    `hide_truth_when_rejected`: fracción de decisiones no favorables cuyo resultado real queda ausente (etiquetas selectivas)."""
    import numpy as np

    rng = np.random.default_rng(seed)
    rows = []
    for group, n in sizes.items():
        real = (rng.random(n) < base_rate).astype(int)
        decision = np.where(real == 1, rng.random(n) < tpr[group], rng.random(n) < fpr[group]).astype(int)
        rows.append(pd.DataFrame({"grupo": group, "decision": decision, "real": real}))
    df = pd.concat(rows, ignore_index=True).sample(frac=1, random_state=seed).reset_index(drop=True)
    if hide_truth_when_rejected:
        hide = (df.decision == 0) & (rng.random(len(df)) < hide_truth_when_rejected)
        df["real"] = df["real"].astype("float").mask(hide)
    return df
