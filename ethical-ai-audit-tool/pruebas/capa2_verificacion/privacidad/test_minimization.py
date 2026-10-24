"""Minimización de datos: compara las columnas presentes con las declaradas como necesarias; no decide cuáles lo son."""
import pandas as pd

from auditoria_etica.capa2_verificacion.privacidad.minimizacion.agente import minimization_agent_node
from auditoria_etica.nucleo.ontologia.estado import AuditState
from auditoria_etica.capa2_verificacion.privacidad.minimizacion.verificador import check_minimization


def _df():
    return pd.DataFrame({
        "name": ["Ana", "Luis", "Eva", "Omar"], "age": [30, 40, 50, 60], "sex": ["F", "M", "F", "M"], "income": [1, 2, 3, 4],
        "city": ["A", "B", "A", "B"], "city_copy": ["A", "B", "A", "B"], "country": ["CO"] * 4, "approved": [1, 0, 1, 0],
    })


def _check(**kw):
    base = dict(necessary_columns=["income", "age"], target_column="approved", sensitive_attribute="sex", quasi_identifiers=["age", "sex", "city"])
    return check_minimization(_df(), **{**base, **kw})


def test_without_a_declaration_nothing_is_guessed():
    f = _check(necessary_columns=[])
    assert f.status.value == "INCONCLUSIVE" and "necessary_columns" in f.reason


def test_columns_that_do_not_exist_are_reported_not_ignored():
    assert "no existen" in _check(necessary_columns=["salario"]).reason


def test_extra_columns_are_classified_by_what_the_data_and_declarations_show():
    f = _check()
    levels = {r["column"]: r["level"] for r in f.measurements["without_declared_need"]}
    assert f.status.value == "SUPPORTED"
    assert levels == {"name": "identificador_directo", "city": "cuasi_identificador", "city_copy": "no_reconocido", "country": "no_reconocido"}
    assert "name" in f.summary and f.measurements["personal_indicators"] == ["name", "city"]


def test_the_audit_keeps_its_own_columns_and_the_report_says_why():
    f = _check()
    assert set(f.measurements["needed_by_audit"]) == {"approved", "sex"}  # Y y atributo protegido no se reportan como sobrantes
    assert all(r["column"] not in ("approved", "sex") for r in f.measurements["without_declared_need"])
    assert any("art. 10" in limit for limit in f.limits)


def test_redundant_columns_are_noted_from_the_data():
    rows = {r["column"]: r for r in _check().measurements["without_declared_need"]}
    assert "un solo valor" in rows["country"]["redundancy"] and "city" in rows["city_copy"]["redundancy"]


def test_legitimate_factors_count_as_needed_and_everything_declared_gives_no_finding():
    f = _check(necessary_columns=["income", "age", "name", "city", "city_copy", "country"])
    assert f.status.value == "NOT_SUPPORTED" and f.measurements["without_declared_need"] == []
    g = _check(legitimate_factors=["city", "city_copy", "country", "name"])
    assert g.status.value == "NOT_SUPPORTED"


def test_the_agent_node_reads_the_declarations_and_writes_a_privacy_finding(tmp_path):
    path = tmp_path / "d.csv"
    _df().to_csv(path, index=False)
    state = AuditState(dataset_reference=str(path), dataset_metadata={"necessary_columns": ["income"], "target_column": "approved", "sensitive_attribute": "sex"})
    finding = minimization_agent_node(state)["findings"][0]
    assert finding["agent"] == "MINIMIZATION_AGENT" and finding["dimension"].startswith("Privacidad") and finding["status"] == "SUPPORTED"


def test_first_last_and_birth_date_columns_are_not_missed_but_last_login_is_not_a_surname():
    df = pd.DataFrame({"first": ["a", "b"], "last": ["c", "d"], "dob": ["1990-01-01", "1985-05-05"], "last_login": ["x", "y"], "y": [1, 0], "f": [1, 2]})
    f = check_minimization(df, ["f"], target_column="y")
    levels = {r["column"]: r["level"] for r in f.measurements["without_declared_need"]}
    assert levels == {"first": "identificador_directo", "last": "identificador_directo", "dob": "cuasi_identificador_probable", "last_login": "no_reconocido"}
