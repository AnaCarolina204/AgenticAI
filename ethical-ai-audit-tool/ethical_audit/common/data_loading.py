"""Carga de datasets reales (pandas) para las herramientas deterministas."""
from __future__ import annotations

import pandas as pd


def load_dataset(dataset_reference: str) -> pd.DataFrame:
    """
    Carga el dataset referenciado como DataFrame de pandas.

    Se centraliza aquí -- en vez de que cada tool en tools/ llame a
    pd.read_csv por su cuenta -- porque es el único punto que deberá saber
    resolver, a futuro, otros orígenes (parquet, base de datos, etc.) sin
    tocar cada una de las funciones de tools/ que ya dependen de recibir un
    DataFrame en memoria.
    """
    return pd.read_csv(dataset_reference)
