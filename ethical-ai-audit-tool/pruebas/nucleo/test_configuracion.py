"""Configuración centralizada: un único lugar lee el entorno, y todo lo que se lee está documentado."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from backend.nucleo import configuracion as cfg

BACKEND = Path(cfg.__file__).resolve().parents[1]


def _touches_environment(path: Path) -> bool:
    """¿Usa `os.getenv` u `os.environ` en el código? (se mira el árbol sintáctico: una mención en un comentario o un docstring no cuenta)"""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "os" and node.attr in ("getenv", "environ"):
            return True
    return False


def test_only_the_configuration_module_reads_the_environment():
    readers = [p.name for p in BACKEND.rglob("*.py") if p.name != "configuracion.py" and _touches_environment(p)]
    assert readers == [], f"leen el entorno por su cuenta: {readers}"


def test_every_variable_has_a_default_and_a_description():
    assert set(cfg.VARIABLES_DE_ENTORNO) == {"GOOGLE_API_KEY", "AUDIT_OPTIONAL_MODULES", "AUDIT_LLM_CACHE", "NORMS_RETRIEVER"}
    assert all(isinstance(default, str) and len(text) > 20 for default, text in cfg.VARIABLES_DE_ENTORNO.values())


def test_the_variables_are_read_at_call_time(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "  ")
    assert cfg.llm_disponible() is False
    monkeypatch.setenv("GOOGLE_API_KEY", "abc")
    assert cfg.llm_disponible() is True
    monkeypatch.setenv("AUDIT_LLM_CACHE", "ON")
    assert cfg.cache_llm_activa() is True
    monkeypatch.setenv("AUDIT_LLM_CACHE", "off")
    assert cfg.cache_llm_activa() is False
    monkeypatch.setenv("NORMS_RETRIEVER", " TFIDF ")
    assert cfg.recuperador_forzado_tfidf() is True
    monkeypatch.setenv("AUDIT_OPTIONAL_MODULES", " None ")
    assert cfg.modulos_opcionales_entorno() == "none"


def test_activating_the_cache_turns_it_on(monkeypatch):
    monkeypatch.delenv("AUDIT_LLM_CACHE", raising=False)
    assert cfg.cache_llm_activa() is False
    cfg.activar_cache_llm()
    try:
        assert cfg.cache_llm_activa() is True
    finally:
        monkeypatch.delenv("AUDIT_LLM_CACHE", raising=False)


def test_the_names_other_modules_import_still_resolve_to_the_same_values():
    from backend.nucleo.llm import cliente
    assert cliente._DEFAULT_MODEL == cfg.MODELO_LLM == "gemini-3.6-flash"
