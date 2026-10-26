"""Caché en disco de respuestas del LLM: apagada por defecto, aislada por repetición y sin guardar fallos."""
from __future__ import annotations

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import HumanMessage

from backend.nucleo.llm import cache as cache_module
from backend.nucleo.llm.cache import DiskLLMCache, namespace


class _Counting(FakeListChatModel):
    calls: int = 0

    def _generate(self, *args, **kwargs):
        self.calls += 1
        return super()._generate(*args, **kwargs)


def _model(tmp_path, responses=None):
    return _Counting(responses=responses or ["a", "b", "c"], cache=DiskLLMCache(tmp_path))


def test_it_is_off_by_default_and_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("AUDIT_LLM_CACHE", raising=False)
    model = _model(tmp_path)
    model.invoke([HumanMessage("hola")])
    model.invoke([HumanMessage("hola")])
    assert model.calls == 2 and not list(tmp_path.rglob("*.json"))


def test_when_on_an_identical_request_is_served_from_disk(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_LLM_CACHE", "on")
    first = _model(tmp_path).invoke([HumanMessage("hola")]).content
    second_model = _model(tmp_path)  # otro proceso/objeto: la respuesta sale del disco
    second = second_model.invoke([HumanMessage("hola")]).content
    assert first == second == "a" and second_model.calls == 0


def test_a_different_prompt_is_never_served_a_stored_answer(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_LLM_CACHE", "on")
    model = _model(tmp_path)
    model.invoke([HumanMessage("uno")])
    model.invoke([HumanMessage("dos")])
    assert model.calls == 2


def test_each_namespace_keeps_its_own_answer_so_repetitions_still_vary(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_LLM_CACHE", "on")
    model = _model(tmp_path)
    with namespace("rep0"):
        a = model.invoke([HumanMessage("x")]).content
    with namespace("rep1"):
        b = model.invoke([HumanMessage("x")]).content
    replay = _model(tmp_path)
    with namespace("rep1"):
        again = replay.invoke([HumanMessage("x")]).content
    assert (a, b) == ("a", "b") and again == "b" and replay.calls == 0


def test_a_failed_call_is_not_stored_and_is_retried(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_LLM_CACHE", "on")

    class Failing(FakeListChatModel):
        def _generate(self, *args, **kwargs):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")

    failing = Failing(responses=["x"], cache=DiskLLMCache(tmp_path))
    with pytest.raises(RuntimeError):
        failing.invoke([HumanMessage("hola")])
    assert not list(tmp_path.rglob("*.json"))
    assert _model(tmp_path).invoke([HumanMessage("hola")]).content == "a"


def test_a_corrupt_cache_file_falls_back_to_the_model(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_LLM_CACHE", "on")
    _model(tmp_path).invoke([HumanMessage("hola")])
    for path in tmp_path.rglob("*.json"):
        path.write_text("{no es json", encoding="utf-8")
    fresh = _model(tmp_path)
    assert fresh.invoke([HumanMessage("hola")]).content == "a" and fresh.calls == 1


def test_clear_removes_everything(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_LLM_CACHE", "on")
    _model(tmp_path).invoke([HumanMessage("hola")])
    DiskLLMCache(tmp_path).clear()
    assert not list(tmp_path.rglob("*.json"))


def test_the_cache_directory_is_not_versioned():
    import subprocess
    from pathlib import Path
    root = Path(cache_module.CACHE_DIR).parents[1]
    out = subprocess.run(["git", "check-ignore", str(cache_module.CACHE_DIR / "x.json")], cwd=root, capture_output=True, text=True)
    assert out.returncode == 0
