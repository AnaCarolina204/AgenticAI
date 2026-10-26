"""Caché opcional en disco de las respuestas del modelo de lenguaje (apagada por defecto).

Sirve para no gastar cuota de Gemini al repetir una corrida idéntica y para poder reproducir una respuesta exacta.
Se activa con `AUDIT_LLM_CACHE=on` (o `--cache` en el arnés de evaluación); sin esa variable no lee ni escribe nada.

- Solo se guardan respuestas que el modelo devolvió bien: LangChain llama a `update` después de una generación
  exitosa, así que un 429 o un 503 nunca queda guardado.
- La clave es el texto completo del prompt, la configuración del modelo (nombre, temperatura, esquema de salida)
  y un «espacio de nombres». El arnés usa uno por repetición, de modo que repetir una misma entrada
  cuantas veces se pida SIGUE midiendo la variabilidad del modelo y no devuelve cinco copias de una respuesta.
- Cambiar el prompt, el modelo o la temperatura cambia la clave: nunca se sirve una respuesta de otra configuración.
- Los archivos incluyen los prompts, que contienen datos del dataset auditado: `datos/cache_llm/` no se versiona.
"""
from __future__ import annotations

import contextlib
import contextvars
import hashlib
import json
import logging
import os
import warnings
from pathlib import Path
from typing import Iterator, Optional

from langchain_core.caches import RETURN_VAL_TYPE, BaseCache
from langchain_core.load import dumpd, load
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk

from .. import rutas

logger = logging.getLogger(__name__)

# Solo se reconstruyen estas clases al leer del disco: un archivo manipulado no puede instanciar otros objetos.
_ALLOWED = [ChatGeneration, ChatGenerationChunk, AIMessage, AIMessageChunk]
ENV_VAR = "AUDIT_LLM_CACHE"
CACHE_DIR = rutas.DATOS / "cache_llm"
_namespace: contextvars.ContextVar[str] = contextvars.ContextVar("llm_cache_namespace", default="")


def is_enabled() -> bool:
    return os.getenv(ENV_VAR, "off").strip().lower() in ("on", "1", "true", "si", "sí")


@contextlib.contextmanager
def namespace(name: str) -> Iterator[None]:
    """Separa las respuestas guardadas por `name` (p. ej. una repetición): la misma entrada en otro espacio no reutiliza la respuesta."""
    token = _namespace.set(str(name))
    try:
        yield
    finally:
        _namespace.reset(token)


class DiskLLMCache(BaseCache):
    def __init__(self, directory: Optional[Path] = None) -> None:
        self.directory = Path(directory) if directory else CACHE_DIR

    def _path(self, prompt: str, llm_string: str) -> Path:
        digest = hashlib.sha256("\x1f".join((_namespace.get(), llm_string, prompt)).encode("utf-8")).hexdigest()
        return self.directory / digest[:2] / f"{digest}.json"

    def lookup(self, prompt: str, llm_string: str) -> RETURN_VAL_TYPE | None:
        if not is_enabled():
            return None
        path = self._path(prompt, llm_string)
        try:
            with warnings.catch_warnings():  # `load` está en beta en LangChain; el aviso no aporta nada aquí
                warnings.simplefilter("ignore")
                return [load(item, allowed_objects=_ALLOWED) for item in json.loads(path.read_text(encoding="utf-8"))["generations"]]
        except FileNotFoundError:
            return None
        except Exception:  # noqa: BLE001 - un archivo dañado es un fallo de caché, no de la auditoría
            logger.warning("Caché del LLM ilegible (%s); se vuelve a consultar al modelo.", path.name, exc_info=True)
            return None

    def update(self, prompt: str, llm_string: str, return_val: RETURN_VAL_TYPE) -> None:
        if not is_enabled():
            return
        path = self._path(prompt, llm_string)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps({"namespace": _namespace.get(), "generations": [dumpd(g) for g in return_val]}, ensure_ascii=False), encoding="utf-8")
            temporary.replace(path)  # escritura atómica: una interrupción no deja un archivo a medias
        except Exception:  # noqa: BLE001
            logger.warning("No se pudo guardar la respuesta del LLM en la caché.", exc_info=True)

    def clear(self, **kwargs) -> None:
        for path in self.directory.glob("*/*.json"):
            path.unlink(missing_ok=True)
