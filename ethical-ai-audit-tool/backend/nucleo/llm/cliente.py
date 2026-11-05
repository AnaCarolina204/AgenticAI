"""Construcción perezosa del cliente Google Gemini, compartido por narrative.py y chat.py.

La clave, el modelo y la lectura del entorno están en `nucleo/configuracion.py` (que también carga `.env`); aquí solo se construye el cliente.
"""
from __future__ import annotations

import functools

from ..configuracion import MODELO_LLM, llm_disponible

# El modelo y la lectura del entorno están en `nucleo/configuracion.py`; los nombres de siempre se conservan aquí para quien ya los importa.
_DEFAULT_MODEL = MODELO_LLM


def is_llm_available() -> bool:
    """
    Única fuente de verdad sobre si las funciones de LLM pueden invocarse.

    Se centraliza aquí (en vez de que cada caller haga `os.getenv(...)`
    directamente) para que narrative.py y chat.py degraden exactamente
    bajo el mismo criterio.
    """
    return llm_disponible()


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
