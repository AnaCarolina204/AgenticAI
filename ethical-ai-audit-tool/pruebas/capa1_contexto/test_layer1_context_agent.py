"""Tests de la Capa 1 nueva (`layer1_context_agent`), sin red: embeddings determinísticos y LLM simulado."""
from __future__ import annotations

import copy

import pytest
from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding

from backend.capa1_contexto import agente_capa1 as l1
from backend.capa1_contexto.agente_capa1 import (
    ContextAgentLayer1,
    InputAuditRequest,
    IndiceNoListo,
    Jerarquia,
    OutputLayer1AuditPlan,
    PlanInconsistenteError,
    consultar_base_conocimiento,
    abrir_vector_store,
    inicializar_vector_store,
)


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    """Indexa la base de conocimiento REAL (con embeddings falsos: prueba carga y troceo, no calidad semántica)."""
    return inicializar_vector_store(
        embeddings=DeterministicFakeEmbedding(size=32), persist_directory=tmp_path_factory.mktemp("vector_db")
    )


def _plan_valido() -> dict:
    return {
        "clasificacion_riesgo_eu_ai_act": {
            "nivel_riesgo": "ALTO",
            "categoria_anexo_iii": "3. Educación y formación profesional",
            "justificacion_legal": "Decide el acceso a prestaciones educativas [ReglamentoIAUE.md · ANEXO III].",
        },
        "evaluacion_sesgo_medicion": {
            "constructo_Y_star": "Mérito y potencial académico",
            "variable_Y": "promedio_notas",
            "idc": 60,
            "nivel_riesgo": "ALTO",
            "subtipos_sesgo_detectados": ["PROXY_SIMPLIFICADO", "SESGO_HISTORICO"],
            "evidencia_textual": ["Promedio acumulado de notas", "mayor mérito y potencial académico"],
            "fundamentacion_teorica": "Las notas simplifican el mérito [ISO_24027_Sintesis.md · 6.1]; ver también la literatura académica [HOYOS_2025.md].",
        },
        "atributos_y_proxies_identificados": {
            "atributos_directos": ["genero", "estrato_socioeconomico"],
            "proxies_sospechosas": [
                {"variable": "tipo_colegio", "atributo_sensible_relacionado": "estrato_socioeconomico", "justificacion": "x"}
            ],
        },
        "instrucciones_para_capa_2": {
            "parametros_evaluacion": {
                "origen": "NO_DEFINIDO", "resultado_favorable": None, "umbral_favorable": None, "grupos_referencia": [],
                "justificacion": "La escala de Y no está declarada.",
            },
            "ejecutar_capa_2": True,
            "pruebas_estadisticas_solicitadas": [
                {"nombre_prueba": "V de Cramér", "variables_involucradas": ["tipo_colegio", "estrato_socioeconomico"], "justificacion": "x"}
            ],
        },
    }


class StoreFalso:
    """Almacén con fragmentos conocidos: el plan solo puede citar lo que este devuelve."""

    def __init__(self):
        def doc(fuente, seccion, jerarquia, texto):
            return Document(
                page_content=f"[{fuente} · {seccion}]\n{texto}",
                metadata={"fuente": fuente, "seccion": seccion, "jerarquia": jerarquia, "orden": 0},
            )

        self.docs = [
            doc("ReglamentoIAUE.md", "ANEXO III > 3. Educación y formación profesional", "1_LEY", "Sistemas de IA para determinar el acceso o la admisión..."),
            doc("ISO_24027_Sintesis.md", "6.1 Sesgo en los datos", "2_ESTANDAR", "El proxy puede ser una simplificación del constructo."),
            doc("HOYOS_2025.md", "Sesgo de medición", "3_ACADEMICO", "Tesis de grado sobre sesgo de medición."),
        ]
        self.consultas = []

    def similarity_search(self, query, k=4, filter=None):
        self.consultas.append(filter)
        return [d for d in self.docs if not filter or d.metadata["jerarquia"] == filter["jerarquia"]][:k]


class LLMFalso:
    """Devuelve las respuestas en orden y registra los mensajes recibidos."""

    def __init__(self, *respuestas):
        self.respuestas, self.llamadas = list(respuestas), []

    def with_structured_output(self, esquema, **kwargs):
        assert esquema is OutputLayer1AuditPlan
        return self

    def invoke(self, mensajes):
        self.llamadas.append(list(mensajes))
        return self.respuestas.pop(0)


# --- entrada -----------------------------------------------------------------------------------


def test_ejemplo_de_entrada_es_valido():
    assert l1._solicitud_ejemplo().columna_objetivo_Y["nombre"] == "promedio_notas"


def test_entrada_lista_todos_los_problemas():
    datos = l1._solicitud_ejemplo().model_dump()
    datos["columna_objetivo_Y"] = {"nombre": "no_existe", "tipo_dato": "", "descripcion": "x"}
    datos["variables_proxy_candidatas"] = [{"nombre": "fantasma"}]
    with pytest.raises(ValueError) as error:
        InputAuditRequest(**datos)
    mensaje = str(error.value)
    assert "tipo_dato" in mensaje


def test_entrada_rechaza_columnas_no_declaradas():
    datos = l1._solicitud_ejemplo().model_dump()
    datos["variables_proxy_candidatas"] = [{"nombre": "fantasma"}]
    with pytest.raises(ValueError, match="'fantasma'"):
        InputAuditRequest(**datos)


# --- RAG ----------------------------------------------------------------------------------------


def test_se_indexan_las_cinco_fuentes_con_su_jerarquia(store):
    encontrados = store.get(include=["metadatas"])["metadatas"]
    por_fuente = {m["fuente"]: m["jerarquia"] for m in encontrados}
    ausentes = {f.archivo for f in l1.FUENTES} - set(por_fuente)
    if ausentes:
        pytest.skip(f"faltan fuentes con derechos de autor que no se redistribuyen: {sorted(ausentes)}")
    assert por_fuente == {
        "ReglamentoIAUE.md": Jerarquia.LEY.value,
        "NIST.AI.100-1.md": Jerarquia.ESTANDAR.value,
        "ISO_24027_Sintesis.md": Jerarquia.ESTANDAR.value,
        "IEEE_7000_2021.md": Jerarquia.ESTANDAR.value,
        "HOYOS_2025.md": Jerarquia.ACADEMICO.value,
    }


def test_consulta_devuelve_k_fragmentos_y_filtra_por_jerarquia(store):
    texto = consultar_base_conocimiento("alto riesgo educación", 4, jerarquia=Jerarquia.LEY, vector_store=store)
    assert texto.count("(LEY OBLIGATORIA)") == 4
    assert "ReglamentoIAUE.md" in texto and "(ESTÁNDAR" not in texto
    assert consultar_base_conocimiento("sesgo", vector_store=store).count("\n\n[") == 3  # k=4 por defecto


def test_el_indice_se_reutiliza_si_nada_cambio(tmp_path, monkeypatch):
    emb = DeterministicFakeEmbedding(size=32)
    inicializar_vector_store(embeddings=emb, persist_directory=tmp_path)

    def no_debe_indexar(*args, **kwargs):
        raise AssertionError("reindexó un índice vigente")

    monkeypatch.setattr("langchain_chroma.Chroma.add_documents", no_debe_indexar)
    inicializar_vector_store(embeddings=emb, persist_directory=tmp_path)


def test_la_indexacion_se_reanuda_donde_quedo(tmp_path, monkeypatch):
    """Si se corta a mitad (cuota agotada), lo ya indexado se conserva y solo se pide lo que falta."""
    emb = DeterministicFakeEmbedding(size=8)
    monkeypatch.setattr(l1, "_LOTE_INDEXADO", 400)
    llamadas = {"n": 0}
    from langchain_chroma import Chroma

    real = Chroma.add_documents

    def corta_en_el_tercer_lote(self, docs, **kw):
        llamadas["n"] += 1
        if llamadas["n"] == 3:
            raise RuntimeError("RESOURCE_EXHAUSTED: cuota diaria")
        return real(self, docs, **kw)

    monkeypatch.setattr(Chroma, "add_documents", corta_en_el_tercer_lote)
    with pytest.raises(RuntimeError, match="RESOURCE_EXHAUSTED"):
        inicializar_vector_store(embeddings=emb, persist_directory=tmp_path)

    monkeypatch.setattr(Chroma, "add_documents", real)
    enviados = []
    monkeypatch.setattr(Chroma, "add_documents", lambda self, docs, **kw: (enviados.append(len(docs)), real(self, docs, **kw))[1])
    store = inicializar_vector_store(embeddings=emb, persist_directory=tmp_path)

    total = store._collection.count()
    assert sum(enviados) == total - 800  # los dos primeros lotes de 400 ya estaban guardados


class _RelojFalso:
    def __init__(self):
        self.t, self.dormido = 0.0, []

    def __call__(self):
        return self.t

    def dormir(self, segundos):
        self.dormido.append(segundos)
        self.t += segundos


def test_embeddings_paceados_no_superan_la_cuota_por_minuto():
    reloj, llamadas = _RelojFalso(), []

    class Base(DeterministicFakeEmbedding):
        def embed_documents(self, texts):
            llamadas.append((reloj.t, len(texts)))
            return super().embed_documents(texts)

    emb = l1.EmbeddingsPaceados(Base(size=4), por_minuto=90, reloj=reloj, dormir=reloj.dormir)
    assert len(emb.embed_documents([f"t{i}" for i in range(200)])) == 200

    assert [n for _, n in llamadas] == [90, 90, 20]
    assert llamadas[1][0] - llamadas[0][0] >= 60 and llamadas[2][0] - llamadas[1][0] >= 60  # una ventana por lote


def test_embeddings_paceados_reintentan_cuando_la_cuota_se_agota():
    reloj, intentos = _RelojFalso(), {"n": 0}

    class Base(DeterministicFakeEmbedding):
        def embed_query(self, text):
            intentos["n"] += 1
            if intentos["n"] == 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED. Please retry in 7.5s")
            return super().embed_query(text)

    emb = l1.EmbeddingsPaceados(Base(size=4), reloj=reloj, dormir=reloj.dormir)
    assert len(emb.embed_query("x")) == 4 and intentos["n"] == 2
    assert 9.5 in reloj.dormido  # 7.5 s indicados por el error + 2 s de margen


def test_la_cuota_diaria_agotada_no_se_reintenta_y_explica_como_continuar():
    reloj, intentos = _RelojFalso(), {"n": 0}

    class Base(DeterministicFakeEmbedding):
        def embed_query(self, text):
            intentos["n"] += 1
            raise RuntimeError(
                "429 RESOURCE_EXHAUSTED. Quota exceeded ... 'quotaId': 'EmbedContentRequestsPerDayPerUserPerProjectPerModel-FreeTier' "
                "Please retry in 3h45m46.41s"
            )

    with pytest.raises(l1.CuotaDiariaAgotada, match=r"3h45m46.41s.*--indexar"):
        l1.EmbeddingsPaceados(Base(size=4), reloj=reloj, dormir=reloj.dormir).embed_query("x")

    assert intentos["n"] == 1 and reloj.dormido == []  # ni un reintento ni una espera


def test_embeddings_paceados_no_ocultan_otros_errores():
    class Base(DeterministicFakeEmbedding):
        def embed_query(self, text):
            raise RuntimeError("API key not valid")

    with pytest.raises(RuntimeError, match="API key"):
        l1.EmbeddingsPaceados(Base(size=4)).embed_query("x")


def test_falta_la_fuente_obligatoria(tmp_path):
    with pytest.raises(FileNotFoundError, match="ReglamentoIAUE.md"):
        inicializar_vector_store(embeddings=DeterministicFakeEmbedding(size=8), base_dir=tmp_path, persist_directory=tmp_path / "v")


# --- agente ---------------------------------------------------------------------------------------


def _agente(*respuestas, **kw):
    llm = LLMFalso(*respuestas)
    return llm, ContextAgentLayer1(llm=llm, vector_store=StoreFalso(), **kw)


def test_agente_devuelve_un_plan_valido_y_el_prompt_lleva_los_tres_niveles():
    llm, agente = _agente(_plan_valido())
    plan = agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())

    assert isinstance(plan, OutputLayer1AuditPlan) and plan.evaluacion_sesgo_medicion.idc == 60
    sistema, usuario = llm.llamadas[0]
    assert "NUNCA" in sistema.content and "LEY OBLIGATORIA" in usuario.content
    assert "SOPORTE ACADÉMICO (no es norma)" in usuario.content and "promedio_notas" in usuario.content
    assert [c["archivo"] for c in agente.ultimas_citas] == ["ReglamentoIAUE.md", "ISO_24027_Sintesis.md", "HOYOS_2025.md"]
    assert agente.ultimas_citas_invalidas == [] and len(agente.ultima_recuperacion) == 3


def test_una_consulta_por_nivel_de_la_jerarquia():
    _, agente = _agente(_plan_valido())
    agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())
    assert [f["jerarquia"] for f in agente._vector_store.consultas] == ["1_LEY", "2_ESTANDAR", "3_ACADEMICO"]


def test_reintenta_una_vez_con_los_problemas_y_acepta_la_correccion():
    mal = _plan_valido()
    mal["evaluacion_sesgo_medicion"]["nivel_riesgo"] = "BAJO"  # IDC=60 exige ALTO
    mal["instrucciones_para_capa_2"]["pruebas_estadisticas_solicitadas"][0]["variables_involucradas"] = ["inventada"]
    llm, agente = _agente(mal, _plan_valido())

    plan = agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())

    assert plan.evaluacion_sesgo_medicion.nivel_riesgo.value == "ALTO" and len(llm.llamadas) == 2
    correccion = llm.llamadas[1][-1].content
    assert "IDC=60" in correccion and "'inventada'" in correccion


def test_rechaza_citas_que_no_estan_entre_los_fragmentos_recuperados():
    mal = _plan_valido()
    mal["clasificacion_riesgo_eu_ai_act"]["justificacion_legal"] = "Es alto riesgo [ReglamentoIAUE.md · ARTÍCULO 99] y [OTRO.md]."
    llm, agente = _agente(mal, _plan_valido())

    agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())

    correccion = llm.llamadas[1][-1].content
    assert "ARTÍCULO 99" in correccion and "OTRO.md" in correccion


def test_exige_citar_el_reglamento_salvo_que_el_riesgo_sea_no_determinable():
    sin_ley = _plan_valido()
    sin_ley["clasificacion_riesgo_eu_ai_act"]["justificacion_legal"] = "Es alto riesgo porque sí."
    with pytest.raises(PlanInconsistenteError, match="Reglamento"):
        _agente(sin_ley, copy.deepcopy(sin_ley))[1].ejecutar_auditoria_contextual(l1._solicitud_ejemplo())

    no_determinable = _plan_valido()
    no_determinable["clasificacion_riesgo_eu_ai_act"] = {
        "nivel_riesgo": "NO_DETERMINABLE", "categoria_anexo_iii": None, "justificacion_legal": "Los fragmentos no cubren este uso.",
    }
    _agente(no_determinable)[1].ejecutar_auditoria_contextual(l1._solicitud_ejemplo())  # no lanza


def test_la_evidencia_debe_ser_literal_y_existir_si_hay_subtipos():
    inventada = _plan_valido()
    inventada["evaluacion_sesgo_medicion"]["evidencia_textual"] = ["los notas son injustas"]
    llm, agente = _agente(inventada, _plan_valido())
    agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())
    assert "no aparece literalmente" in llm.llamadas[1][-1].content

    vacia = _plan_valido()
    vacia["evaluacion_sesgo_medicion"]["evidencia_textual"] = []
    llm, agente = _agente(vacia, _plan_valido())
    agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())
    assert "evidencia_textual está vacía" in llm.llamadas[1][-1].content


def test_falla_si_el_plan_sigue_incoherente():
    mal = _plan_valido()
    mal["evaluacion_sesgo_medicion"]["variable_Y"] = "otra_columna"
    _, agente = _agente(mal, copy.deepcopy(mal))
    with pytest.raises(PlanInconsistenteError, match="variable_Y"):
        agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())


def test_sin_rag_no_recupera_ni_exige_citas():
    sin_citas = _plan_valido()
    sin_citas["clasificacion_riesgo_eu_ai_act"]["justificacion_legal"] = "Alto riesgo por conocimiento general."
    llm, agente = _agente(sin_citas, usar_rag=False)

    agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())

    assert agente._vector_store.consultas == [] and "sin fragmentos" in llm.llamadas[0][1].content


def test_el_esquema_de_salida_no_admite_campos_ni_idc_fuera_de_rango():
    datos = _plan_valido()
    datos["evaluacion_sesgo_medicion"]["idc"] = 101
    with pytest.raises(ValueError):
        OutputLayer1AuditPlan.model_validate(datos)
    datos = _plan_valido()
    datos["extra"] = 1
    with pytest.raises(ValueError):
        OutputLayer1AuditPlan.model_validate(datos)


def test_abrir_el_indice_no_indexa_y_avisa_si_esta_incompleto(tmp_path, monkeypatch):
    emb = DeterministicFakeEmbedding(size=8)
    llamadas = []
    from langchain_chroma import Chroma

    real = Chroma.add_documents
    monkeypatch.setattr(Chroma, "add_documents", lambda self, docs, **kw: (llamadas.append(len(docs)), real(self, docs, **kw))[1])

    with pytest.raises(IndiceNoListo, match="--indexar"):
        abrir_vector_store(embeddings=emb, persist_directory=tmp_path)
    assert llamadas == []  # abrir NUNCA indexa

    inicializar_vector_store(embeddings=emb, persist_directory=tmp_path)
    assert abrir_vector_store(embeddings=emb, persist_directory=tmp_path)._collection.count() > 0


# --- Parámetros de evaluación para la Capa 2 --------------------------------------------------------------------


def _con_parametros(**parametros):
    plan = _plan_valido()
    plan["instrucciones_para_capa_2"]["parametros_evaluacion"] = {
        "origen": "PROPUESTO_POR_LLM", "resultado_favorable": None, "umbral_favorable": None, "grupos_referencia": [],
        "justificacion": "La descripción declara escala 0-5.", **parametros,
    }
    return plan


def _parametros(plan):
    return plan.instrucciones_para_capa_2.parametros_evaluacion


def _solicitud(**kw):
    return InputAuditRequest(**{**l1._solicitud_ejemplo().model_dump(), "umbral_favorable": None, **kw})


def test_lo_declarado_se_copia_por_codigo_y_se_descarta_lo_que_proponga_el_llm():
    propuesta = _con_parametros(umbral_favorable=3.0, grupos_referencia=[{"atributo": "genero", "grupo": "F"}])
    llm, agente = _agente(propuesta)

    plan = agente.ejecutar_auditoria_contextual(_solicitud(umbral_favorable=4.0, grupos_referencia={"estrato_socioeconomico": 6}))

    p = _parametros(plan)
    assert p.origen.value == "DECLARADO" and p.umbral_favorable == 4.0 and p.resultado_favorable is None
    assert [(g.atributo, g.grupo) for g in p.grupos_referencia] == [("estrato_socioeconomico", "6")]  # lo del LLM (3.0, genero F) no sobrevive


def test_lo_propuesto_por_el_llm_queda_marcado_como_propuesto():
    plan = _agente(_con_parametros(umbral_favorable=4.0))[1].ejecutar_auditoria_contextual(_solicitud())
    assert _parametros(plan).origen.value == "PROPUESTO_POR_LLM" and _parametros(plan).umbral_favorable == 4.0


def test_el_llm_no_puede_declararse_a_si_mismo_como_declarado():
    mentiroso = _con_parametros(origen="DECLARADO", umbral_favorable=4.0)
    assert _parametros(_agente(mentiroso)[1].ejecutar_auditoria_contextual(_solicitud())).origen.value == "PROPUESTO_POR_LLM"
    vacio = _con_parametros(origen="DECLARADO")
    assert _parametros(_agente(vacio)[1].ejecutar_auditoria_contextual(_solicitud())).origen.value == "NO_DEFINIDO"


def test_sin_nada_declarado_ni_propuesto_queda_no_definido():
    assert _parametros(_agente(_plan_valido())[1].ejecutar_auditoria_contextual(_solicitud())).origen.value == "NO_DEFINIDO"


def test_un_grupo_de_referencia_de_un_atributo_no_sensible_se_corrige():
    mal = _con_parametros(grupos_referencia=[{"atributo": "tipo_colegio", "grupo": "privado"}])
    llm, agente = _agente(mal, _plan_valido())

    agente.ejecutar_auditoria_contextual(_solicitud())

    assert "tipo_colegio" in llm.llamadas[1][-1].content and "no es un atributo sensible" in llm.llamadas[1][-1].content


def test_un_parametro_propuesto_sin_justificacion_se_corrige():
    sin = _con_parametros(umbral_favorable=4.0, justificacion="  ")
    llm, agente = _agente(sin, _con_parametros(umbral_favorable=4.0))

    agente.ejecutar_auditoria_contextual(_solicitud())

    assert "necesita una justificacion" in llm.llamadas[1][-1].content


def test_no_se_define_resultado_favorable_y_umbral_a_la_vez():
    with pytest.raises(ValueError, match="elige uno"):
        _solicitud(resultado_favorable="si", umbral_favorable=4.0)
    mal = _con_parametros(resultado_favorable="si", umbral_favorable=4.0)
    with pytest.raises(PlanInconsistenteError, match="no ambos"):
        _agente(mal, copy.deepcopy(mal))[1].ejecutar_auditoria_contextual(_solicitud())


def test_el_grupo_de_referencia_declarado_debe_ser_de_un_atributo_sensible():
    with pytest.raises(ValueError, match="no es un atributo sensible"):
        _solicitud(grupos_referencia={"tipo_colegio": "privado"})


def test_el_prompt_explica_como_proponer_o_no_los_parametros():
    for needle in ("PARÁMETROS DE EVALUACIÓN", "se copian tal cual por código", "origen=NO_DEFINIDO", "PROPUESTO_POR_LLM", "mayor tasa favorable"):
        assert needle in l1.SYSTEM_PROMPT, needle


# --- fallas pasajeras del servicio ----------------------------------------------------------------


class _ErrorServicio(Exception):
    def __init__(self, mensaje, code=None):
        super().__init__(mensaje)
        self.code = code


class _LLMQueFalla(LLMFalso):
    def __init__(self, errores, *respuestas):
        super().__init__(*respuestas)
        self.errores = list(errores)

    def invoke(self, mensajes):
        if self.errores:
            self.llamadas.append(list(mensajes))
            raise self.errores.pop(0)
        return super().invoke(mensajes)


def _agente_que_falla(errores, *respuestas):
    esperas = []
    llm = _LLMQueFalla(errores, *respuestas)
    return llm, esperas, ContextAgentLayer1(llm=llm, vector_store=StoreFalso(), dormir=esperas.append)


def test_si_el_servicio_esta_saturado_espera_y_reintenta():
    llm, esperas, agente = _agente_que_falla([_ErrorServicio("503 UNAVAILABLE. high demand", 503)] * 2, _plan_valido())
    plan = agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())
    assert plan.evaluacion_sesgo_medicion.idc == 60 and esperas == [5.0, 15.0]


def test_si_la_saturacion_no_cede_se_rinde_con_el_error_original():
    _, esperas, agente = _agente_que_falla([_ErrorServicio("503 UNAVAILABLE", 503)] * 5)
    with pytest.raises(_ErrorServicio):
        agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())
    assert esperas == [5.0, 15.0, 30.0, 45.0]


@pytest.mark.parametrize("error", [_ErrorServicio("400 INVALID_ARGUMENT", 400), _ErrorServicio("429 RESOURCE_EXHAUSTED quota PerDay", 429), ValueError("otro")])
def test_los_errores_que_no_son_pasajeros_no_se_reintentan(error):
    _, esperas, agente = _agente_que_falla([error])
    with pytest.raises(type(error)):
        agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())
    assert esperas == []


def test_respeta_la_espera_que_sugiere_el_servicio_con_un_tope():
    _, esperas, agente = _agente_que_falla([_ErrorServicio("429 RESOURCE_EXHAUSTED. Please retry in 22.5s.", 429), _ErrorServicio("429 RESOURCE_EXHAUSTED. Please retry in 500s.", 429)], _plan_valido())
    agente.ejecutar_auditoria_contextual(l1._solicitud_ejemplo())
    assert esperas == [22.5, 60.0]
