"""Análisis rápido del dataset cargado: descriptivo, sin valores de identificadores y sin confundir ingreso con un id."""
import pandas as pd

from auditoria_etica.interfaz.perfilado import quick_profile


def _df():
    n = 200
    return pd.DataFrame({
        "customer_id": range(n), "email": [f"p{i}@x.com" for i in range(n)],
        "income": [1000 + 7 * i for i in range(n)],  # numérica casi única: NO es un identificador
        "gender": ["M"] * 190 + ["F"] * 10, "approved": [1] * 8 + [0] * 192,
        "notes": [None] * 60 + ["x"] * 140,
    })


def test_kinds_and_numeric_columns_are_not_mistaken_for_identifiers():
    kinds = {c["name"]: c["kind"] for c in quick_profile(_df())["columns"]}

    assert kinds["income"] == "numérica" and kinds["customer_id"] == "identificador" and kinds["gender"] == "binaria"


def test_observations_flag_small_groups_imbalance_and_direct_identifiers():
    text = " ".join(quick_profile(_df())["observations"])

    assert "menos de 30 casos" in text and "desbalanceada" in text and "email" in text and "30 %" in text


def test_values_of_columns_that_identify_people_are_never_shown():
    columns = {c["name"]: c for c in quick_profile(_df())["columns"]}

    assert "top_values" not in columns["email"] and columns["email"]["direct_identifier"] is True


def test_duplicates_are_counted():
    df = pd.concat([_df(), _df().head(5)], ignore_index=True)

    assert quick_profile(df)["duplicate_rows"] == 5


def test_repeated_rows_are_not_called_a_defect_when_the_columns_cannot_distinguish_them():
    df = pd.DataFrame({"decision": ["si", "no"] * 50, "sexo": ["F", "M"] * 50, "area": ["A", "B", "C", "D"] * 25})  # 2·2·4 = 16 combinaciones posibles, 100 filas
    profile = quick_profile(df)

    assert profile["duplicate_rows_unavoidable"] is True
    assert any("inevitable" in o and "no indica por sí solo un error" in o for o in profile["observations"])


def test_duplicates_are_still_flagged_neutrally_when_they_could_have_been_avoided():
    df = pd.concat([_df(), _df().head(5)], ignore_index=True)
    profile = quick_profile(df)

    assert profile["duplicate_rows_unavoidable"] is False
    assert any("pueden ser un error de captura" in o for o in profile["observations"])
