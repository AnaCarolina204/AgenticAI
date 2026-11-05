"""Ficha de auditoría del dataset: lo que se entrega JUNTO al CSV (ya limpio) para que el sistema sepa de dónde vienen los datos antes de auditarlos.

Cuatro bloques: `columnas` (qué significa cada una), `origen` (motivación, recolección y usos, preguntas de *Datasheets for Datasets*, Gebru et al. 2021),
`antecedentes` (hechos documentados de quien creó el dataset, cada uno con su referencia) y `limpieza` (qué se le hizo al dataset antes de entregarlo).
Cada respuesta del origen puede llevar su fuente: lo dice el creador, lo declara quien audita o lo respalda un tercero verificable.

El sistema NO completa ni verifica nada: lo que falta queda «sin declarar» y lo que el creador dice de sí mismo se rotula como autodeclarado.
«No sé» cuenta como respuesta (es honesta y el informe la marca); lo que NO se puede es dejar una pregunta sin contestar: eso es `pendientes`, y sin la ficha
completa no se analiza el contexto. Este módulo no depende del dataset ni del modelo de lenguaje: valida la forma de la ficha contra las columnas del CSV y la traduce a las declaraciones
que ya leen la Capa 1 y el datasheet.
"""
from __future__ import annotations

from typing import Any, Optional

FUENTES = {"creador": "autodeclarado por el creador", "auditor": "declarado por quien audita", "tercero": "tercero verificable"}
NO_SABE = ("no sé", "no se sabe", "no sabe", "desconoc", "n/d", "no encontré", "no encontre")

# Pregunta de la ficha -> (declaración que la recibe, rótulo para la persona)
ORIGEN: dict[str, tuple[str, str]] = {
    "proposito": ("dataset_original_purpose", "para qué se creó"),
    "creador": ("dataset_creator", "quién lo creó"),
    "financiador": ("dataset_funder", "quién lo financió"),
    "fuente_documentacion": ("dataset_source_reference", "dónde está documentado"),
    "como_se_recogio": ("data_origin", "cómo se recogieron los datos"),
    "periodo": ("collection_period", "período de recolección"),
    "consentimiento": ("collection_consent", "consentimiento de las personas"),
    "revision_etica": ("collection_ethics_review", "revisión ética de la recolección"),
    "usos_previos": ("dataset_prior_uses", "usos previos"),
    "usos_no_recomendados": ("dataset_unsuitable_uses", "para qué NO debería usarse"),
    "limitaciones_conocidas": ("known_limitations", "limitaciones conocidas"),
}


class FichaInvalida(ValueError):
    """La ficha no tiene la forma esperada (no es un objeto, un bloque tiene el tipo equivocado)."""


def _vacio(valor: Any) -> bool:
    return valor is None or not str(valor).strip()


def _respuesta(item: Any) -> tuple[str, Optional[str], str]:
    """(valor, clave de fuente o None, referencia) de una respuesta del origen, que puede ser texto o {valor, fuente, referencia}."""
    if isinstance(item, dict):
        return str(item.get("valor") or "").strip(), item.get("fuente"), str(item.get("referencia") or "").strip()
    return ("" if item is None else str(item).strip()), None, ""


def _con_fuente(valor: str, fuente: Optional[str], referencia: str) -> str:
    """El texto que se registra como declaración: lo dicho más su fuente, para que llegue así a la Capa 1 y al datasheet."""
    rotulo = FUENTES.get(str(fuente), FUENTES["auditor"])
    return f"{valor} [fuente: {rotulo}" + (f"; referencia: {referencia}" if referencia else "") + "]"


def _es_no_sabe(valor: str) -> bool:
    return valor.lower().startswith(NO_SABE)


def validar_ficha(ficha: Any, columnas: list[str]) -> dict[str, Any]:
    """Informe de recepción: errores (la ficha no se puede usar), avisos y qué tan completa está. Sin ficha, `presente` es False y todo queda sin declarar."""
    if ficha is None:
        return {"presente": False, "ok": True, "completa": False, "errores": [], "avisos": ["No se entregó la ficha del dataset: columnas, origen, antecedentes y limpieza quedan sin declarar."],
                "completitud": {"columnas": [0, len(columnas)], "origen": [0, len(ORIGEN)], "antecedentes": False, "limpieza": False},
                "sin_declarar": [rotulo for _, rotulo in ORIGEN.values()] + ["antecedentes documentados", "limpieza aplicada"],
                "pendientes": ["entregar la ficha del dataset (columnas, origen, antecedentes y limpieza)"]}
    errores: list[str] = []
    avisos: list[str] = []
    if not isinstance(ficha, dict):
        raise FichaInvalida("la ficha debe ser un objeto JSON con los bloques columnas, origen, antecedentes y limpieza.")

    descritas: set[str] = set()
    cols = ficha.get("columnas") or []
    if not isinstance(cols, list):
        errores.append("«columnas» debe ser una lista de {nombre, descripcion}.")
        cols = []
    vistas: set[str] = set()
    for c in cols:
        nombre = str(c.get("nombre", "")).strip() if isinstance(c, dict) else ""
        if not nombre:
            errores.append("hay una columna sin «nombre» en la ficha.")
        elif nombre in vistas:
            errores.append(f"la columna «{nombre}» aparece dos veces en la ficha.")
        elif nombre not in columnas:
            errores.append(f"la ficha describe «{nombre}», que no existe en el CSV.")
        else:
            vistas.add(nombre)
            if not _vacio(c.get("descripcion")):
                descritas.add(nombre)
    sin_describir = [c for c in columnas if c not in descritas]
    if sin_describir:
        avisos.append(f"{len(sin_describir)} de {len(columnas)} columnas sin descripción en la ficha: {', '.join(sin_describir[:8])}{'…' if len(sin_describir) > 8 else ''}.")

    origen = ficha.get("origen") or {}
    if not isinstance(origen, dict):
        errores.append("«origen» debe ser un objeto con las preguntas del datasheet.")
        origen = {}
    desconocidas = [k for k in origen if k not in ORIGEN]
    if desconocidas:
        errores.append(f"preguntas de origen desconocidas: {', '.join(desconocidas)}. Válidas: {', '.join(ORIGEN)}.")
    respondidas, sin_declarar = 0, []
    pendientes = [f"describir la columna «{c}»" for c in sin_describir]
    for clave, (_, rotulo) in ORIGEN.items():
        valor, fuente, _ref = _respuesta(origen.get(clave))
        if fuente is not None and fuente not in FUENTES:
            errores.append(f"«{clave}»: la fuente «{fuente}» no es válida; usa {', '.join(FUENTES)}.")
        if _vacio(valor):
            pendientes.append(f"responder: {rotulo}")
        if _vacio(valor) or _es_no_sabe(valor):
            sin_declarar.append(rotulo)
        else:
            respondidas += 1
            if fuente == "tercero" and not _respuesta(origen.get(clave))[2]:
                avisos.append(f"«{clave}» dice «tercero verificable» pero no trae referencia: sin ella no se puede comprobar.")

    ant = ficha.get("antecedentes")
    ant_declarados = False
    if isinstance(ant, list):
        for i, a in enumerate(ant, 1):
            if not isinstance(a, dict) or _vacio(a.get("hecho")):
                errores.append(f"el antecedente {i} debe ser {{hecho, referencia}}.")
            elif _vacio(a.get("referencia")):
                avisos.append(f"el antecedente {i} no tiene referencia: no se registra, porque no se podría comprobar.")
            else:
                ant_declarados = True
    elif isinstance(ant, str) and not _vacio(ant):
        ant_declarados = True
    elif ant is not None:
        errores.append("«antecedentes» debe ser una lista de {hecho, referencia} o un texto («no encontré» / «no sé»).")
    if not ant_declarados:
        sin_declarar.append("antecedentes documentados")
        pendientes.append("declarar los antecedentes documentados (con referencia) o escribir «no encontré» / «no sé»")

    limpieza = ficha.get("limpieza")
    limpieza_declarada = isinstance(limpieza, dict) and (limpieza.get("filas_eliminadas") is not None or not _vacio(limpieza.get("criterio")))
    if limpieza is not None and not isinstance(limpieza, dict):
        errores.append("«limpieza» debe ser {filas_eliminadas, criterio}.")
    if not limpieza_declarada:
        sin_declarar.append("limpieza aplicada")
        pendientes.append("declarar la limpieza aplicada (si se eliminaron filas y con qué criterio)")

    return {"presente": True, "ok": not errores, "completa": not errores and not pendientes, "errores": errores, "avisos": avisos,
            "completitud": {"columnas": [len(descritas), len(columnas)], "origen": [respondidas, len(ORIGEN)], "antecedentes": ant_declarados, "limpieza": bool(limpieza_declarada)},
            "sin_declarar": sin_declarar, "pendientes": pendientes}


def ficha_a_declaraciones(ficha: dict[str, Any]) -> dict[str, str]:
    """Las declaraciones que sale de una ficha ya validada. Solo se registra lo respondido: lo vacío no se inventa, y un antecedente sin referencia no entra."""
    out: dict[str, str] = {}
    origen = ficha.get("origen") or {}
    for clave, (campo, _) in ORIGEN.items():
        valor, fuente, ref = _respuesta(origen.get(clave))
        if not _vacio(valor):
            out[campo] = valor if _es_no_sabe(valor) else _con_fuente(valor, fuente, ref)
    ant = ficha.get("antecedentes")
    if isinstance(ant, str) and not _vacio(ant):
        out["creator_track_record"] = ant.strip()
    elif isinstance(ant, list):
        hechos = [f"{a['hecho'].strip()} (referencia: {str(a['referencia']).strip()})" for a in ant if isinstance(a, dict) and not _vacio(a.get("hecho")) and not _vacio(a.get("referencia"))]
        if hechos:
            out["creator_track_record"] = "; ".join(hechos)
    limpieza = ficha.get("limpieza")
    if isinstance(limpieza, dict):
        partes = []
        if limpieza.get("filas_eliminadas") is not None:
            partes.append("se eliminaron filas" if limpieza["filas_eliminadas"] else "no se eliminaron filas")
        if not _vacio(limpieza.get("criterio")):
            partes.append(f"criterio: {str(limpieza['criterio']).strip()}")
        if partes:
            out["cleaning_applied"] = "; ".join(partes)
    return out


def descripciones_de_columnas(ficha: Optional[dict[str, Any]]) -> dict[str, str]:
    """Nombre de columna -> descripción entregada en la ficha (solo las que la traen)."""
    if not isinstance(ficha, dict) or not isinstance(ficha.get("columnas"), list):
        return {}
    return {str(c["nombre"]).strip(): str(c["descripcion"]).strip() for c in ficha["columnas"]
            if isinstance(c, dict) and not _vacio(c.get("nombre")) and not _vacio(c.get("descripcion"))}
