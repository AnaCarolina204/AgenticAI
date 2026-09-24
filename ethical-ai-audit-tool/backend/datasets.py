"""Bookkeeping de datasets subidos por HTTP: un dict en memoria
`{dataset_id: file_path}` que vive mientras dure el proceso de uvicorn.

Se mantiene deliberadamente simple (sin base de datos ni Redis) porque el
alcance es una tesis y un único proceso local -- ver limitaciones conocidas
en el README/reporte de la tarea: los archivos temporales NO se limpian
automáticamente al cerrar el proceso.
"""
from __future__ import annotations

import tempfile
import uuid
from pathlib import Path

# dataset_id (uuid4 str) -> ruta absoluta al CSV en disco.
_DATASETS: dict[str, str] = {}

_TEMP_DIR = Path(tempfile.gettempdir()) / "ethical_audit_backend_uploads"
_TEMP_DIR.mkdir(parents=True, exist_ok=True)


def register_dataset(source_path: str | Path, *, copy: bool = False) -> str:
    """
    Registra un dataset ya existente en disco bajo un nuevo `dataset_id`.

    Si `copy` es True, copia el archivo a nuestro directorio temporal
    (usado para uploads, cuyo archivo original vive en un tempfile efímero);
    si es False, referencia directamente `source_path` (usado para el
    dataset de demo, que ya vive en el repo y no necesita copiarse).
    """
    dataset_id = str(uuid.uuid4())
    source_path = Path(source_path)

    if copy:
        dest_path = _TEMP_DIR / f"{dataset_id}.csv"
        dest_path.write_bytes(source_path.read_bytes())
        _DATASETS[dataset_id] = str(dest_path)
    else:
        _DATASETS[dataset_id] = str(source_path)

    return dataset_id


def get_dataset_path(dataset_id: str) -> str | None:
    """Devuelve la ruta del dataset registrado, o None si `dataset_id` no existe."""
    return _DATASETS.get(dataset_id)
