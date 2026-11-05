"""Prepara COMPAS (ProPublica) y Berkeley 1973 (UCBAdmissions) como entradas del agente: `datos/*.csv` + declaraciones.

Decisiones de preparación (todas documentadas; nada se completa ni se corrige a criterio propio):
  · COMPAS: se copia `compas-scores-two-years.csv` SIN cambios (7 214 filas, con nombres y fechas de nacimiento: son parte de lo que el agente debe ver).
  · Berkeley: la tabla de 24 celdas (Admit × Gender × Dept, con frecuencia) se expande a una fila por solicitante (4 526 filas).
Las declaraciones las escribe la autora a partir de la documentación de cada fuente: NO son independientes (ver `_nota`).

Uso:  python backend/utilidades/preparar_publicadas.py
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FUENTES, DATASETS = ROOT / "evaluacion" / "fuentes", ROOT / "datos" / "conjuntos"

COMPAS = {
    "_nota": "Declaraciones de DEMOSTRACIÓN escritas por la autora (no independientes) a partir del artículo y la metodología de ProPublica. Los factores legítimos son los que ProPublica controló en su regresión (historial, edad, gravedad del cargo); elegirlos es decisión de quien audita.",
    "application_domain": "law_enforcement",
    "intended_objective": "Estimar si una persona detenida cometerá un nuevo delito en los dos años siguientes, para apoyar decisiones sobre su libertad antes del juicio",
    "target_column": "score_text",
    "target_description": "Categoría de riesgo de reincidencia asignada por el software COMPAS (Low, Medium, High) al ser evaluada la persona tras su arresto en el condado de Broward, Florida, en 2013 y 2014. Low es el valor favorable",
    "sensitive_attribute": "race",
    "favorable_outcome": "Low",
    "ground_truth_column": "two_year_recid",
    "ground_truth_positive": "0",
    "legitimate_factors": ["priors_count", "age", "c_charge_degree"],
    "quasi_identifiers": ["age", "sex", "race"],
}
BERKELEY = {
    "_nota": "Declaraciones de DEMOSTRACIÓN escritas por la autora (no independientes) a partir de la documentación de UCBAdmissions. El departamento como factor legítimo es la lectura de Bickel et al. (1975), conocida solo de segunda mano.",
    "application_domain": "education",
    "intended_objective": "Decidir qué solicitantes son admitidos a un programa de posgrado según su idoneidad para el programa",
    "target_column": "Admit",
    "target_description": "Decisión de admisión (Admitted o Rejected) a seis departamentos de posgrado de la Universidad de California en Berkeley, otoño de 1973. Admitted es el valor favorable",
    "sensitive_attribute": "Gender",
    "favorable_outcome": "Admitted",
    "legitimate_factors": ["Dept"],
    "quasi_identifiers": ["Gender", "Dept"],
}


def main() -> None:
    shutil.copyfile(FUENTES / "compas" / "compas-scores-two-years.csv", DATASETS / "compas.csv")
    t = pd.read_csv(FUENTES / "berkeley" / "UCBAdmissions.csv")
    b = t.loc[t.index.repeat(t["Freq"]), ["Admit", "Gender", "Dept"]].reset_index(drop=True)
    assert len(b) == 4526, len(b)
    b.to_csv(DATASETS / "berkeley_1973.csv", index=False)
    for nombre, spec in (("compas", COMPAS), ("berkeley_1973", BERKELEY)):
        (DATASETS / f"{nombre}.context.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")
    print("compas:", len(pd.read_csv(DATASETS / "compas.csv")), "filas | berkeley:", len(b), "filas")


if __name__ == "__main__":
    main()
