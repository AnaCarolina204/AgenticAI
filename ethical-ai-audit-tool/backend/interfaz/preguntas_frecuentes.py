"""Preguntas frecuentes sobre cómo funciona el sistema, con respuestas FIJAS escritas por las autoras.

No pasan por el modelo de lenguaje: no gastan cuota, no cambian de una vez a otra y no pueden afirmar algo que el sistema no hace.
Cada respuesta dice dónde está documentado (`donde`); si el sistema cambia, hay que cambiar aquí el texto (una prueba comprueba que
cada entrada tenga fuente y que ninguna cifra de umbral se desvíe del código).
"""
from __future__ import annotations

from typing import Any

from ..capa2_verificadores.privacidad.reidentificacion.verificador import K_THRESHOLD
from ..capa2_verificadores.sesgos.disparidad_tasas.verificador import RATIO_THRESHOLD

FAQ: list[dict[str, Any]] = [
    {
        "id": "que_hace",
        "pregunta": "¿Qué hace este sistema?",
        "respuesta": (
            "Revisa un dataset ANTES de entrenar un modelo y señala indicios de sesgos y de riesgos de privacidad. "
            "Tú declaras el contexto (para qué se usará, qué columna es la decisión, qué atributo es protegido) y el sistema "
            "calcula, con pruebas estadísticas deterministas, si en tus datos se observa una brecha o un riesgo. "
            "Termina con un informe que muestra las cifras, los límites de cada comprobación y qué no se pudo evaluar."
        ),
        "donde": "documentacion/diseno_tecnico.md, sección 1",
    },
    {
        "id": "capas",
        "pregunta": "¿Cómo está organizado?",
        "respuesta": (
            "En tres capas más un orquestador. Capa 1: entiende el contexto del problema, apoyándose en normas y marcos publicados. "
            "Capa 2: verificadores que miden sobre tus datos (sesgos, re-identificación, minimización de datos y, si están conectados, "
            "explicabilidad, gobernanza y mitigación). Orquestador raíz: reúne lo que dicen las dimensiones y señala las tensiones entre ellas. "
            "Capa 3: redacta el dictamen y el informe."
        ),
        "donde": "documentacion/diseno_tecnico.md, secciones 4 y 5; documentacion/diagramas/plano_sistema.pdf",
    },
    {
        "id": "quien_decide",
        "pregunta": "¿Quién decide, la persona o el modelo?",
        "respuesta": (
            "La persona. El asistente conversa y propone, pero cada declaración (la columna de decisión, el atributo protegido, el valor "
            "favorable, los factores legítimos) la confirmas tú, y las de texto libre exigen una frase literal tuya. "
            "Las cifras no las inventa el modelo: salen de los verificadores."
        ),
        "donde": "backend/interfaz/chat/sesion.py (propose, declare_direct); README.md",
    },
    {
        "id": "no_concluyente",
        "pregunta": "¿Qué significa «no concluyente»?",
        "respuesta": (
            "Que faltan datos o declaraciones para decidir, o que la muestra es demasiado pequeña para que la diferencia sea fiable. "
            "No es un «sí» ni un «no»: el informe dice qué haría falta. Del mismo modo, «no se observa» una brecha NO equivale a «no hay»: "
            "solo quiere decir que, con estos datos y estas declaraciones, no se vio."
        ),
        "donde": "documentacion/diseno_tecnico.md, sección 5; informe (límites de cada hallazgo)",
    },
    {
        "id": "umbrales",
        "pregunta": "¿De dónde salen los umbrales?",
        "respuesta": (
            f"Son convenciones, no pruebas legales. La razón de tasas usa {RATIO_THRESHOLD:.1f} (regla de los cuatro quintos de la EEOC, "
            f"una norma de empleo en EE. UU. que aquí se extiende por analogía). La re-identificación usa k = {K_THRESHOLD} por defecto "
            "(El Emam y Dankar, 2008), y quien custodia los datos puede declarar otro k (NIST SP 800-188). "
            "Cada umbral tiene en el informe su procedencia: leída, convención, criterio de la autora o fuente sin leer."
        ),
        "donde": "backend/nucleo/procedencia.py; evaluacion/sensibilidad_umbrales/",
    },
    {
        "id": "limites",
        "pregunta": "¿Qué NO hace el sistema?",
        "respuesta": (
            "No prueba que haya discriminación, solo indicios. No audita el modelo, sino el dataset. No arregla tus datos ni los sesgos que encuentra: como máximo, si el módulo de mitigación está conectado, propone reponderar los registros, sin aplicarlo ni medir su efecto en un modelo. "
            "No verifica privacidad diferencial. No comprueba que lo que declaras sea cierto. Y asume que el dataset ya está limpio."
        ),
        "donde": "documentacion/diseno_tecnico.md, sección 14; evaluacion/informe_evaluacion.md",
    },
    {
        "id": "plan",
        "pregunta": "¿Qué se puede evaluar con lo que declaré?",
        "respuesta": (
            "El panel «Qué se puede evaluar con lo declarado» lo anticipa antes de ejecutar: para cada verificador dice si está listo, limitado o bloqueado y qué declaración falta para desbloquearlo "
            "(por ejemplo, sin factores legítimos no se puede controlar la disparidad, y sin cuasi-identificadores solo se buscan identificadores directos). Es una anticipación, no una promesa: "
            "todos los agentes corren y cada uno explica por qué no puede si no puede, y algunos resultados dependen de los datos."
        ),
        "donde": "backend/orquestador_raiz/planificador.py; documentacion/diseno_tecnico.md, sección 14.8",
    },
    {
        "id": "modulos",
        "pregunta": "¿Qué son los módulos opcionales?",
        "respuesta": (
            "Explicabilidad, gobernanza y mitigación. Se pueden conectar o desconectar sin afectar las comprobaciones de sesgos ni de privacidad. La primera mide qué tan documentado "
            "está el dataset y deja la huella de la auditoría; la segunda comprueba que estén declarados responsables, políticas y condiciones "
            "del art. 10(5) del Reglamento de IA de la UE; la tercera, si hay una brecha, propone reponderar los registros por grupo y resultado antes de entrenar. "
            "Ninguna explica un modelo ni verifica que algo se cumpla: las dos primeras comprueban declaraciones, y la tercera solo propone, no aplica."
        ),
        "donde": "README.md, «Módulos opcionales»; documentacion/diseno_tecnico.md, sección 14.7",
    },
    {
        "id": "validacion",
        "pregunta": "¿Cómo se sabe que funciona bien?",
        "respuesta": (
            "Hay tres tipos de evidencia, con alcances distintos. (1) Pruebas automáticas del código: comprueban que se comporta como está especificado, "
            "no que sus conclusiones sean correctas. (2) Validación del cálculo de disparidad y de la disparidad condicionada contra cifras publicadas: coincide "
            "con lo publicado en COMPAS y Berkeley y en cinco conjuntos descritos por Le Quy et al. (2022), que son descripciones de los datos, no auditorías de una decisión. "
            "(3) Cinco casos con etiquetas tomadas de auditores publicados para evaluar la Capa 1. Todavía NO está validada la Capa 1 con modelo de lenguaje "
            "(la comparación con y sin modelo está pendiente), ni la re-identificación, ni la minimización, ni el dictamen, y los módulos opcionales no tienen validación publicada."
        ),
        "donde": "evaluacion/informe_evaluacion.md; evaluacion/validacion_publicada/informe.md",
    },
    {
        "id": "cache",
        "pregunta": "¿Qué es la caché de respuestas del modelo?",
        "respuesta": (
            "Una opción, apagada por defecto, que guarda en disco las respuestas que Gemini ya dio para no repetir la consulta con la misma entrada "
            "(AUDIT_LLM_CACHE=on). Solo guarda respuestas correctas, y si algo del prompt cambia, vuelve a consultar. Una respuesta guardada es una "
            "reproducción, no una consulta nueva."
        ),
        "donde": "README.md, «Caché de respuestas del modelo»; backend/nucleo/llm/cache.py",
    },
]

BY_ID = {item["id"]: item for item in FAQ}


def answer(topic: str) -> dict[str, Any]:
    """Respuesta fija a una pregunta por su `id`. Si no existe, devuelve los temas disponibles en vez de adivinar."""
    item = BY_ID.get(str(topic).strip().lower())
    if item is None:
        return {"ok": False, "reason": f"no hay una respuesta fija para '{topic}'.", "available": [{"id": i["id"], "pregunta": i["pregunta"]} for i in FAQ]}
    return {"ok": True, **item}
