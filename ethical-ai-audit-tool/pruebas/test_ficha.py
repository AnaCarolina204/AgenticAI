"""Ficha de auditoría del dataset: validación contra las columnas del CSV y traducción a declaraciones."""
import json

import pytest

from backend.esquemas.ficha import ORIGEN as ORIGEN_CLAVES, FichaInvalida, descripciones_de_columnas, ficha_a_declaraciones, validar_ficha

COLS = ["edad", "sexo", "resultado"]


def _ficha(**cambios):
    base = {
        "columnas": [{"nombre": "edad", "descripcion": "años cumplidos"}, {"nombre": "sexo", "descripcion": "sexo registrado"}, {"nombre": "resultado", "descripcion": "admitido"}],
        "origen": {"proposito": {"valor": "gestionar admisiones", "fuente": "creador"}, "creador": "Oficina de admisiones",
                   "financiador": "no sé", "consentimiento": {"valor": "no se recogió consentimiento", "fuente": "creador"}},
        "antecedentes": [{"hecho": "auditoría previa", "referencia": "informe 2020"}, {"hecho": "rumor sin respaldo", "referencia": ""}],
        "limpieza": {"filas_eliminadas": True, "criterio": "sin valor en resultado"},
    }
    base.update(cambios)
    return base


def test_sin_ficha_todo_queda_sin_declarar_y_no_bloquea():
    r = validar_ficha(None, COLS)
    assert r["presente"] is False and r["ok"] is True and "limpieza aplicada" in r["sin_declarar"] and r["completitud"]["columnas"] == [0, 3]


def test_ficha_valida_cuenta_lo_respondido_y_lista_lo_que_falta():
    r = validar_ficha(_ficha(), COLS)
    assert r["ok"] and r["completitud"]["columnas"] == [3, 3] and r["completitud"]["origen"] == [3, 11]
    assert "quién lo financió" in r["sin_declarar"] and "cómo se recogieron los datos" in r["sin_declarar"]  # «no sé» y vacío no cuentan como respondido
    assert any("sin referencia" in a or "no tiene referencia" in a for a in r["avisos"])


def test_columna_inexistente_o_pregunta_desconocida_son_errores():
    f = _ficha(columnas=[{"nombre": "inventada", "descripcion": "x"}], origen={"inventada": "x", "proposito": {"valor": "a", "fuente": "nadie"}})
    errores = " ".join(validar_ficha(f, COLS)["errores"])
    assert "no existe en el CSV" in errores and "desconocidas" in errores and "no es válida" in errores


def test_una_ficha_que_no_es_objeto_se_rechaza():
    with pytest.raises(FichaInvalida):
        validar_ficha(["no soy un objeto"], COLS)


def test_declaraciones_llevan_su_fuente_y_no_se_inventa_lo_vacio():
    d = ficha_a_declaraciones(_ficha())
    assert d["dataset_original_purpose"] == "gestionar admisiones [fuente: autodeclarado por el creador]"
    assert d["dataset_creator"].endswith("[fuente: declarado por quien audita]")
    assert d["dataset_funder"] == "no sé"  # «no sé» se conserva tal cual, sin rotular
    assert "data_origin" not in d and "collection_period" not in d
    assert d["creator_track_record"] == "auditoría previa (referencia: informe 2020)"  # el antecedente sin referencia no entra
    assert d["cleaning_applied"] == "se eliminaron filas; criterio: sin valor en resultado"


def test_no_se_confunde_una_respuesta_real_con_no_sabe():
    d = ficha_a_declaraciones(_ficha())
    assert "[fuente:" in d["collection_consent"]  # «no se recogió consentimiento» es una respuesta, no un «no sé»
    assert "consentimiento de las personas" not in validar_ficha(_ficha(), COLS)["sin_declarar"]


def test_antecedentes_como_texto_y_descripciones():
    assert ficha_a_declaraciones(_ficha(antecedentes="no encontré"))["creator_track_record"] == "no encontré"
    assert descripciones_de_columnas(_ficha()) == {"edad": "años cumplidos", "sexo": "sexo registrado", "resultado": "admitido"}


def test_sesion_aplica_la_ficha_y_con_errores_no_aplica_nada(tmp_path):
    from backend.interfaz.chat.sesion import ChatSession

    csv = tmp_path / "d.csv"
    csv.write_text("edad,sexo,resultado\n20,F,1\n30,M,0\n", encoding="utf-8")
    sesion = ChatSession(str(csv), confirm=lambda f, v: True)
    malo = sesion.load_ficha(_ficha(columnas=[{"nombre": "inventada", "descripcion": "x"}]))
    assert malo["ok"] is False and sesion.declarations == {}
    ok = sesion.load_ficha(_ficha())
    assert ok["ok"] and "dataset_creator" in sesion.declarations and sesion.reception["presente"]
    assert next(c for c in sesion.overview()["columns"] if c["name"] == "edad")["description"] == "años cumplidos"
    assert json.dumps(sesion.reception)  # serializable para la API


def test_sin_la_ficha_completa_no_se_audita_y_con_no_se_si(tmp_path):
    from backend.interfaz.chat.sesion import ChatSession

    csv = tmp_path / "d.csv"
    csv.write_text("edad,sexo,resultado\n20,F,1\n30,M,0\n", encoding="utf-8")
    sesion = ChatSession(str(csv), confirm=lambda f, v: True)
    for campo, valor in [("application_domain", "credit"), ("intended_objective", "decidir"), ("target_column", "resultado"), ("target_description", "aprobación histórica")]:
        sesion.declarations[campo] = valor
    sin = sesion.run_audit()
    assert sin["ok"] is False and "ficha" in sin["reason"] and sin["ficha_pendiente"]

    incompleta = sesion.load_ficha(_ficha())  # faltan varias preguntas de origen: están VACÍAS, no «no sé»
    assert incompleta["ok"] and not sesion.reception["completa"] and any("responder" in p for p in sesion.ficha_pendiente())

    todo = {"columnas": [{"nombre": c, "descripcion": "x"} for c in COLS], "origen": {k: "no sé" for k in ORIGEN_CLAVES}, "antecedentes": "no sé", "limpieza": {"filas_eliminadas": False}}
    assert sesion.load_ficha(todo)["reception"]["completa"] and sesion.ficha_pendiente() == []  # «no sé» es una respuesta: lo que no se puede es no contestar


def test_los_identificadores_se_contrastan_con_la_recoleccion_declarada():
    import pandas as pd

    from backend.capa2_verificadores.privacidad.reidentificacion.verificador import check_reidentification, con_contexto_de_recoleccion

    df = pd.DataFrame({"correo": [f"p{i}@x.co" for i in range(8)], "edad": [30] * 8})
    base = check_reidentification(df, [], "")

    sin = con_contexto_de_recoleccion(base, {})
    alertas = sin.measurements["collection_context"]["alerts"]
    assert any("proceso de recogida y el origen de los datos está sin declarar" in a for a in alertas)
    assert any("finalidad original de la recogida está sin declarar" in a for a in alertas)

    no_sabe = con_contexto_de_recoleccion(base, {"data_origin": "No sé", "dataset_original_purpose": "gestión de admisiones [fuente: autodeclarado por el creador]"})
    alertas = no_sabe.measurements["collection_context"]["alerts"]
    assert alertas[0].endswith("no se sabe") and len(alertas) == 1

    # el consentimiento y la revisión ética se muestran, pero NO generan alerta: la fuente leída (art. 10(2)(b)) no los exige
    sin_consentimiento = con_contexto_de_recoleccion(base, {"data_origin": "registros", "dataset_original_purpose": "admisiones"})
    ctx = sin_consentimiento.measurements["collection_context"]
    assert ctx["alerts"] == [] and ctx["shown_without_alert"] == {"consent": "sin declarar", "ethics_review": "sin declarar"}

    contradiccion = con_contexto_de_recoleccion(base, {"data_origin": "r", "dataset_original_purpose": "a", "cleaning_applied": "se seudonimizaron los identificadores"})
    assert any("limpieza declarada menciona" in a for a in contradiccion.measurements["collection_context"]["alerts"])

    assert contradiccion.status == base.status  # el contexto no cambia el estado: es información, no un veredicto
    assert "art. 10(2)(b)" in " ".join(contradiccion.limits)


def test_sin_identificadores_directos_el_contexto_no_actua():
    import pandas as pd

    from backend.capa2_verificadores.privacidad.reidentificacion.verificador import check_reidentification, con_contexto_de_recoleccion

    f = check_reidentification(pd.DataFrame({"edad": [30, 40] * 5}), ["edad"], "")
    assert con_contexto_de_recoleccion(f, {}) is f


@pytest.mark.parametrize("nombre", ["adult", "berkeley_1973", "compas", "credit_scoring_sample_v1"])
def test_las_fichas_de_los_datasets_de_ejemplo_son_validas_y_completas(nombre):
    from pathlib import Path

    from backend.nucleo.herramientas.lectura_csv import leer_csv
    from backend.nucleo import rutas

    base = Path(rutas.RAIZ) / "datos" / "conjuntos"
    ficha = json.loads((base / f"{nombre}.ficha.json").read_text(encoding="utf-8"))
    informe = validar_ficha(ficha, list(leer_csv(base / f"{nombre}.csv").columns))
    assert informe["ok"] and informe["completa"], (informe["errores"], informe["pendientes"])
