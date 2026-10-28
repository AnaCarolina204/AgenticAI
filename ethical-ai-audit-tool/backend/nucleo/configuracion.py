"""Configuración del sistema: el único lugar que lee variables de entorno, y el modelo de lenguaje por defecto.

`.env` se carga aquí al importar (`load_dotenv` es idempotente y no falla si no existe, p. ej. en CI). Las variables se leen en cada llamada,
no al importar, para que una prueba o un script pueda cambiarlas. Para qué sirve cada una está en `VARIABLES_DE_ENTORNO`; una prueba comprueba
que ningún otro módulo del backend lee el entorno por su cuenta.

Un único proveedor (Google Gemini, elegido por tener un nivel gratuito sin tarjeta de crédito): por decisión de diseño no se configura el modelo por entorno.
"""
from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

MODELO_LLM = "gemini-3.6-flash"
TEMPERATURA_POR_DEFECTO = 0.0

# nombre -> (valor por defecto, para qué sirve). Es la documentación viva de la configuración.
VARIABLES_DE_ENTORNO: dict[str, tuple[str, str]] = {
    "GOOGLE_API_KEY": ("", "Clave de Gemini. Sin ella la Capa 1 cae a reglas, el chat no funciona y no hay propuesta de columnas con modelo."),
    "AUDIT_OPTIONAL_MODULES": ("all", "Módulos opcionales conectados: all, none o una lista (explainability, governance, mitigation, qi_sensitivity, l_diversity, anonymization_simulation). Ver nucleo/modulos.py."),
    "AUDIT_LLM_CACHE": ("off", "on guarda y reutiliza en disco las respuestas del modelo (datos/cache_llm/). Ver nucleo/llm/cache.py."),
    "NORMS_RETRIEVER": ("auto", "tfidf fuerza el recuperador local de normas (sin red ni embeddings); auto usa Chroma si se puede."),
}

_ACTIVO = ("on", "1", "true", "si", "sí")


def _env(name: str) -> str:
    return os.environ.get(name, VARIABLES_DE_ENTORNO[name][0])


def llm_disponible() -> bool:
    """Única fuente de verdad sobre si las funciones de LLM pueden invocarse (hay clave)."""
    return bool(_env("GOOGLE_API_KEY").strip())


def modulos_opcionales_entorno() -> str:
    return _env("AUDIT_OPTIONAL_MODULES").strip().lower()


def cache_llm_activa() -> bool:
    return _env("AUDIT_LLM_CACHE").strip().lower() in _ACTIVO


def recuperador_forzado_tfidf() -> bool:
    return _env("NORMS_RETRIEVER").strip().lower() == "tfidf"


def activar_cache_llm() -> None:
    """Enciende la caché de respuestas para este proceso (lo usa `--cache` del arnés de evaluación)."""
    os.environ["AUDIT_LLM_CACHE"] = "on"
