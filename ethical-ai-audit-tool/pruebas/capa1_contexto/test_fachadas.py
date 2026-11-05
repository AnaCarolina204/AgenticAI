"""Los tres módulos de la arquitectura de la Capa 1 son fachadas: apuntan a las MISMAS funciones que ya estaban probadas, sin copiarlas."""
from __future__ import annotations

from backend.capa1_contexto import agente_capa1, analizador, buscador_normas, fundamentacion, puente_capa1, reglas_fallback, validador_citas
from backend.capa1_contexto.conocimiento import recuperador


def test_the_search_facade_points_to_the_original_functions():
    assert buscador_normas.abrir_indice_del_agente is agente_capa1.abrir_vector_store
    assert buscador_normas.consultar_indice_del_agente is agente_capa1.consultar_base_conocimiento
    assert buscador_normas.corpus_de_reglas is recuperador.corpus
    assert buscador_normas.buscador_de_reglas is recuperador.get_retriever
    assert buscador_normas.pasaje_por_id is recuperador.get_chunk


def test_the_citation_facade_points_to_the_original_functions():
    assert validador_citas.extraer_citas_validas is agente_capa1.extraer_citas
    assert validador_citas.validar_coherencia_del_plan is agente_capa1._validar_coherencia
    assert validador_citas.registros_de_citas is puente_capa1.citation_records
    assert validador_citas.PlanInconsistenteError is agente_capa1.PlanInconsistenteError


def test_the_fallback_facade_points_to_the_original_functions():
    assert reglas_fallback.analisis_base is analizador.build_baseline_analysis
    assert reglas_fallback.coincidencias_por_reglas is analizador._rule_matches
    assert reglas_fallback.fundamentar_con_normas is fundamentacion.build_grounding


def test_every_exported_name_exists():
    for module in (buscador_normas, validador_citas, reglas_fallback):
        assert all(hasattr(module, name) for name in module.__all__)
