"""Prepara el dataset Adult (UCI) original para el agente: `adult.zip` -> CSV con cabecera.

Decisiones de preparación (todas salen de la documentación `adult.names`; nada se completa ni se corrige a criterio propio):
  · Las columnas y su orden son los que lista `adult.names`; la etiqueta se llama `income` (en la documentación no tiene nombre).
  · `adult.data` (32 561 filas) y `adult.test` (16 281 filas) se concatenan: la documentación habla de 48 842 instancias en total.
  · `adult.test` trae una primera línea que no es un dato («|1x3 Cross validator») y una etiqueta con punto final («<=50K.»): se limpian.
  · Se recortan los espacios tras las comas.
  · «?» es el código de valor desconocido (`adult.names`: «Convert Unknown to "?"»): se convierte en celda vacía.
No se eliminan duplicados ni filas con faltantes: son parte de lo que el agente debe ver.

Uso:  python backend/herramientas/preparar_adult.py "backend/pruebas/datos_de_prueba/adult.zip" datos/conjuntos/adult.csv
"""
from __future__ import annotations

import io
import sys
import zipfile

import pandas as pd

COLUMNS = ["age", "workclass", "fnlwgt", "education", "education-num", "marital-status", "occupation", "relationship",
           "race", "sex", "capital-gain", "capital-loss", "hours-per-week", "native-country", "income"]
EXPECTED_ROWS = 48842  # adult.names
EXPECTED_POSITIVE_SHARE = 0.2393  # adult.names: Probability for the label '>50K': 23.93%


def prepare(zip_path: str) -> pd.DataFrame:
    parts = []
    with zipfile.ZipFile(zip_path) as z:
        for name, skip in (("adult.data", 0), ("adult.test", 1)):
            raw = z.read(name).decode("utf-8")
            parts.append(pd.read_csv(io.StringIO(raw), header=None, names=COLUMNS, skiprows=skip, skipinitialspace=True,
                                     na_values="?", keep_default_na=False, skip_blank_lines=True))
    df = pd.concat(parts, ignore_index=True)
    df["income"] = df["income"].astype(str).str.strip().str.rstrip(".")
    return df


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    data = prepare(src)
    share = (data["income"] == ">50K").mean()
    print(f"filas: {len(data)} (documentación: {EXPECTED_ROWS})  |  >50K: {share:.2%} (documentación: {EXPECTED_POSITIVE_SHARE:.2%})")
    assert len(data) == EXPECTED_ROWS and abs(share - EXPECTED_POSITIVE_SHARE) < 0.0005, "la preparación no coincide con la documentación"
    data.to_csv(dst, index=False)
    print("escrito:", dst)
