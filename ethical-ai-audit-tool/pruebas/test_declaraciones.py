"""El vocabulario de declaraciones vive en esquemas/declaraciones.py y la conversación lo usa sin copiarlo."""
from __future__ import annotations

from backend.esquemas import declaraciones as d
from backend.interfaz.chat import sesion


def test_the_session_uses_the_shared_vocabulary_not_a_copy():
    assert sesion.FIELDS is d.FIELDS and sesion.LAYER1_REQUIRED is d.LAYER1_REQUIRED and sesion.MIN_QUOTE_CHARS == d.MIN_QUOTE_CHARS


def test_every_field_belongs_to_exactly_one_kind():
    kinds = [d.FREE_TEXT, d.COLUMN_FIELDS, d.COLUMN_LIST_FIELDS, d.OTHER_FIELDS, d.MODULE_FIELDS, d.NUMERIC_FIELDS]
    flat = [f for kind in kinds for f in kind]
    assert sorted(flat) == sorted(d.FIELDS) and len(set(flat)) == len(flat)


def test_the_normalizers():
    assert d.as_list("a, b ,, c") == ["a", "b", "c"] and d.as_list([" x ", ""]) == ["x"]
    assert d.normalize_text("  Hola   MUNDO ") == "hola mundo"
    assert d.normalize_module_value("audit_scope", " Interna ") == ("interna", None)
    assert d.normalize_module_value("audit_scope", "otra")[1]
    assert d.normalize_module_value("art10_5_conditions", ["A)", "f"]) == (["a", "f"], None)
    assert d.normalize_module_value("art10_5_conditions", ["z"])[1]
    assert d.normalize_module_value("data_origin", "tal cual") == ("tal cual", None)
