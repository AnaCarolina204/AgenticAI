"""Construcción perezosa del cliente Google Gemini, compartido por narrative.py y chat.py.

`load_dotenv()` se llama al importar este módulo (no en cada función) para
que baste con hacer `from backend.nucleo.llm import client` una sola vez y
que `.env` ya esté cargado en `os.environ` para el resto del proceso; es
idempotente y no falla si no existe `.env` (comportamiento por defecto de
python-dotenv), así que no rompe entornos (ej. CI) donde no hay archivo.
"""
from __future__ import annotations

import functools
import os

from dotenv import load_dotenv

load_dotenv()

# Se fija como constante de módulo (no leída de env) porque este proyecto
# soporta un único proveedor (Google Gemini, elegido por tener un nivel
# gratuito sin tarjeta de crédito) por decisión explícita de diseño -- si a
# futuro se necesita configurar el modelo, basta con envolver esto en
# `AuditConfig` sin cambiar la forma de `get_llm()`.
_DEFAULT_MODEL = "gemini-3.6-flash"


def is_llm_available() -> bool:
    """
    Única fuente de verdad sobre si las funciones de LLM pueden invocarse.

    Se centraliza aquí (en vez de que cada caller haga `os.getenv(...)`
    directamente) para que narrative.py y chat.py degraden exactamente
    bajo el mismo criterio.
    """
    return bool(os.getenv("GOOGLE_API_KEY", "").strip())


@functools.lru_cache(maxsize=None)
def get_llm(*, temperature: float = 0.0):
    """
    Construye (y cachea por valor de `temperature`) un `ChatGoogleGenerativeAI`.

    Se cachea con `lru_cache` en vez de crear una instancia nueva en cada
    llamada porque instanciar el cliente HTTP de Gemini en cada invocación
    de `generate_llm_narrative`/`ReportChatAgent.ask` sería costoso sin
    ningún beneficio -- la configuración (modelo, temperatura) es estática
    durante la vida del proceso.

    No comprueba `is_llm_available()` internamente: es responsabilidad del
    caller verificarlo antes (así esta función puede fallar rápido y con un
    mensaje accionable si se invoca por error sin la clave configurada, en
    vez de devolver `None` silenciosamente y desplazar el problema).
    """
    if not is_llm_available():
        raise RuntimeError(
            "Configura GOOGLE_API_KEY en tu archivo .env para usar las "
            "funciones opcionales de LLM (copia .env.example a .env, "
            "genera una clave gratuita en https://aistudio.google.com/apikey "
            "y completa el valor)."
        )

    from langchain_google_genai import ChatGoogleGenerativeAI

    from .cache import DiskLLMCache  # caché de respuestas: no hace nada salvo que AUDIT_LLM_CACHE=on

    return ChatGoogleGenerativeAI(model=_DEFAULT_MODEL, temperature=temperature, cache=DiskLLMCache())
