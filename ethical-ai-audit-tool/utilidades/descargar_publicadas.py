"""Descarga los datos públicos de las dos auditorías publicadas usadas en la validación (no se versionan: licencias sin verificar).

  · COMPAS (ProPublica):  https://github.com/propublica/compas-analysis  (compas-scores-two-years.csv, 7 214 filas)
  · UCBAdmissions (R):    https://vincentarelbundock.github.io/Rdatasets/  (24 celdas; 4 526 solicitantes)

Después ejecuta `python backend/utilidades/preparar_publicadas.py`. Adult sale de `pruebas/datos_de_prueba/adult.zip` con `python backend/utilidades/preparar_adult.py`.
Uso:  python backend/utilidades/descargar_publicadas.py
"""
from __future__ import annotations

import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FUENTES = {
    ROOT / "evaluacion/fuentes/compas/compas-scores-two-years.csv": "https://raw.githubusercontent.com/propublica/compas-analysis/master/compas-scores-two-years.csv",
    ROOT / "evaluacion/fuentes/berkeley/UCBAdmissions.csv": "https://vincentarelbundock.github.io/Rdatasets/csv/datasets/UCBAdmissions.csv",
}

if __name__ == "__main__":
    for destino, url in FUENTES.items():
        destino.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, destino)
        print(f"{destino.relative_to(ROOT)}: {destino.stat().st_size:,} bytes")
