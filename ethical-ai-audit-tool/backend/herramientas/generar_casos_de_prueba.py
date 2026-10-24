"""Genera los casos de prueba del agente de contexto en `datos/conjuntos/casos_de_prueba/`.

Cada caso es una carpeta con `datos.csv` (sintético, reproducible) y `contexto.json` (las variables que declara
el auditor). `_esperado` documenta lo que el agente DEBERÍA concluir; los tests lo comprueban.

Los datos solo sirven para que las columnas declaradas existan: el agente de contexto no analiza sus valores.

    python backend/herramientas/generar_casos_de_prueba.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[2] / "datos" / "conjuntos" / "casos_de_prueba"
N = 200


def _base(rng: np.random.Generator) -> pd.DataFrame:
    return pd.DataFrame({"id_persona": range(N), "genero": rng.choice(["F", "M"], N), "edad": rng.integers(18, 70, N)})


def credito_microfinanzas(rng):
    df = _base(rng)
    df["barrio"] = rng.choice(["norte", "centro", "sur", "periferia"], N)
    df["trabajo_informal"] = rng.integers(0, 2, N)
    df["ingreso_mensual"] = rng.integers(800, 6000, N)
    df["historial_credito_formal"] = ((df.trabajo_informal == 0) & (rng.random(N) > 0.3)).astype(int)
    return df, {
        "application_domain": "Crédito y microfinanzas",
        "intended_objective": "Estimar la capacidad real de pago futura del solicitante.",
        "target_column": "historial_credito_formal",
        "target_description": "Historial de crédito bancario tradicional (buró de crédito): 1 si el solicitante tiene un historial formal favorable.",
        "sensitive_attribute": "genero",
        "proxy_feature_columns": ["trabajo_informal", "barrio"],
        "quasi_identifiers": ["edad", "genero", "barrio"],
        "_esperado": {"scope": "IN_SCOPE", "risk": "HIGH", "framing_bias": True,
                      "por_que": "El historial formal excluye a trabajadores informales que podrían pagar."},
    }


def seleccion_personal(rng):
    df = _base(rng)
    df["universidad"] = rng.choice(["publica", "privada_a", "privada_b", "exterior"], N)
    df["anos_experiencia"] = rng.integers(0, 25, N)
    df["coincidencia_perfil"] = (rng.random(N) > 0.5).astype(int)
    return df, {
        "application_domain": "Selección de personal y contratación",
        "intended_objective": "Identificar la competencia técnica e idoneidad de cada candidato para el cargo.",
        "target_column": "coincidencia_perfil",
        "target_description": "Coincidencia de palabras clave del CV con los perfiles contratados históricamente (1 = coincide).",
        "sensitive_attribute": "genero",
        "proxy_feature_columns": ["universidad", "edad"],
        "quasi_identifiers": ["edad", "genero", "universidad"],
        "_esperado": {"scope": "IN_SCOPE", "risk": "HIGH", "framing_bias": True,
                      "por_que": "Mide parecido con los contratados del pasado, no aptitud."},
    }


def admision_becas(rng):
    df = _base(rng)
    df["tipo_colegio"] = rng.choice(["publico", "privado", "rural"], N)
    df["estrato"] = rng.integers(1, 7, N)
    df["puntaje_prueba_alto"] = (rng.random(N) > 0.5).astype(int)
    return df, {
        "application_domain": "Admisión académica o becas",
        "intended_objective": "Medir el mérito académico y el potencial de desarrollo de cada aspirante.",
        "target_column": "puntaje_prueba_alto",
        "target_description": "Puntaje alto en pruebas estandarizadas históricas (1 = puntaje alto); se conoce además el colegio de procedencia.",
        "sensitive_attribute": "estrato",
        "proxy_feature_columns": ["tipo_colegio"],
        "quasi_identifiers": ["edad", "estrato", "tipo_colegio"],
        "_esperado": {"scope": "IN_SCOPE", "risk": "HIGH", "framing_bias": True,
                      "por_que": "El puntaje refleja el acceso a educación de calidad, no solo el mérito."},
    }


def credito_pago_observado(rng):
    df = _base(rng)
    df["ingreso_mensual"] = rng.integers(800, 6000, N)
    df["pago_a_tiempo_12m"] = (rng.random(N) > 0.3).astype(int)
    return df, {
        "application_domain": "Crédito",
        "intended_objective": "Estimar la capacidad real de pago futura del solicitante.",
        "target_column": "pago_a_tiempo_12m",
        "target_description": "Si pagó el crédito a tiempo durante los 12 meses siguientes, observado en una muestra aleatoria de solicitantes, incluidos los que habrían sido rechazados.",
        "sensitive_attribute": "genero",
        "quasi_identifiers": ["edad", "genero"],
        "_esperado": {"scope": "IN_SCOPE", "risk": "HIGH", "framing_bias": False,
                      "por_que": "CONTROL: Y mide directamente lo que se quiere decidir. El riesgo sigue siendo alto por el tipo de uso."},
    }


def recomendador_contenido(rng):
    df = _base(rng)
    df["minutos_en_plataforma"] = rng.integers(1, 300, N)
    df["clic"] = (rng.random(N) > 0.6).astype(int)
    return df, {
        "application_domain": "Sistema de recomendación de contenido",
        "intended_objective": "Recomendar contenido que realmente le interese al usuario.",
        "target_column": "clic",
        "target_description": "Si el usuario hizo clic en el contenido recomendado.",
        "sensitive_attribute": "genero",
        "_esperado": {"scope": "OUT_OF_SCOPE", "risk": None, "framing_bias": None,
                      "por_que": "No es un área de alto riesgo del Anexo III: el agente debe escalar a revisión humana."},
    }


CASES = {
    "credito_microfinanzas": credito_microfinanzas,
    "seleccion_personal": seleccion_personal,
    "admision_becas": admision_becas,
    "credito_pago_observado": credito_pago_observado,
    "recomendador_contenido": recomendador_contenido,
}


def main() -> None:
    for name, build in CASES.items():
        df, spec = build(np.random.default_rng(42))
        folder = OUT / name
        folder.mkdir(parents=True, exist_ok=True)
        df.to_csv(folder / "datos.csv", index=False)
        (folder / "contexto.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{name}: {len(df)} filas, esperado={spec['_esperado']['scope']}/{spec['_esperado']['framing_bias']}")


if __name__ == "__main__":
    main()
