"""Módulos opcionales de la auditoría, que se pueden conectar o desconectar sin tocar el resto del sistema.

Son tres módulos de las dimensiones de Hoyos (2025) que no son el núcleo validado del proyecto: explicabilidad (documentación y trazabilidad
del dataset; NO explica modelos), gobernanza (verifica que existan declaraciones, no que se cumplan) y mitigación (propone reponderar los
registros cuando hay una brecha; NO cambia datos ni entrena modelos). Desconectados, sus nodos del grafo no hacen nada: no emiten
hallazgos y el orquestador raíz lo registra.

Cómo se decide si están conectados (de menor a mayor prioridad):
  1. Por defecto, todos conectados.
  2. La variable de entorno `AUDIT_OPTIONAL_MODULES`: `all`, `none` o una lista separada por comas (`explainability,governance,mitigation,qi_sensitivity,l_diversity,anonymization_simulation`).
  3. El estado de cada corrida (`AuditState.optional_modules`): la interfaz, `--disable` en la línea de comandos o quien invoque el grafo.
"""
from __future__ import annotations

import os
from typing import Any, Mapping, Optional

from ..esquemas.contexto import DIM_BIAS, DIM_GOV, DIM_PRIVACY, DIM_XAI
from .configuracion import modulos_opcionales_entorno

ENV_VAR = "AUDIT_OPTIONAL_MODULES"
MODULES: dict[str, dict[str, str]] = {
    "explainability": {
        "label": "Explicabilidad: documentación y trazabilidad",
        "dimension": DIM_XAI,
        "description": "Documentación del dataset y huella de la auditoría. No explica modelos: eso necesita un modelo entrenado.",
    },
    "governance": {
        "label": "Gobernanza y gestión de riesgos",
        "dimension": DIM_GOV,
        "description": "Comprueba que estén declarados roles, políticas y condiciones del art. 10(5), y arma un registro de riesgos. No verifica que se cumplan.",
    },
    "mitigation": {
        "label": "Mitigación de sesgos: reponderación (alcance limitado)",
        "dimension": DIM_BIAS,
        "description": "Si hay una brecha, propone reponderar los registros por grupo y resultado antes de entrenar. No cambia los datos ni entrena modelos.",
    },
    "qi_sensitivity": {
        "label": "Privacidad: sensibilidad a los cuasi-identificadores",
        "dimension": DIM_PRIVACY,
        "description": "Recalcula k quitando un cuasi-identificador por vez, para ver cuánto depende el riesgo del conjunto declarado. No detecta cuasi-identificadores que no se declararon.",
    },
    "l_diversity": {
        "label": "Privacidad: diversidad-l (inferencia de un atributo sensible)",
        "dimension": DIM_PRIVACY,
        "description": "Detecta grupos de registros que comparten el mismo valor de un atributo sensible (ataque de homogeneidad). Pide declarar cuál es el atributo sensible.",
    },
    "anonymization_simulation": {
        "label": "Privacidad: simulación de anonimización (supresión y generalización)",
        "dimension": DIM_PRIVACY,
        "description": "Calcula qué k se alcanzaría suprimiendo las clases pequeñas o agrupando las columnas numéricas en rangos, y cuántos registros se pierden. No cambia los datos.",
    },
}

# Agentes de módulos opcionales cuya dimensión es una del NÚCLEO (sesgos o privacidad): sus hallazgos NO cuentan como verificadores de esa dimensión, ni en las filas
# de dimensión del orquestador raíz, ni en el contraste del dictamen, ni en el registro de riesgos de gobernanza.
MODULE_AGENTS_IN_CORE_DIMENSION = frozenset({"MITIGATION_AGENT", "QI_SENSITIVITY_AGENT", "L_DIVERSITY_AGENT", "ANONYMIZATION_SIMULATION_AGENT"})
# Todos los agentes de módulos opcionales (también los de las dimensiones propias de explicabilidad y gobernanza).
ALL_MODULE_AGENTS = MODULE_AGENTS_IN_CORE_DIMENSION | {"EXPLAINABILITY_AGENT", "GOVERNANCE_RISK_AGENT"}


def default_modules() -> dict[str, bool]:
    """Estado inicial de los módulos: todos conectados salvo lo que diga `AUDIT_OPTIONAL_MODULES`."""
    raw = modulos_opcionales_entorno()
    if raw in ("", "all"):
        return {name: True for name in MODULES}
    if raw == "none":
        return {name: False for name in MODULES}
    wanted = {part.strip() for part in raw.split(",") if part.strip()}
    unknown = wanted - set(MODULES)
    if unknown:
        raise ValueError(f"{ENV_VAR} menciona módulos desconocidos {sorted(unknown)}; válidos: {sorted(MODULES)}, `all` o `none`.")
    return {name: name in wanted for name in MODULES}


def normalize(modules: Optional[Mapping[str, Any]]) -> dict[str, bool]:
    """Completa con el valor por defecto lo que no se indique y rechaza nombres desconocidos."""
    base = default_modules()
    for name, enabled in (modules or {}).items():
        if name not in MODULES:
            raise ValueError(f"módulo desconocido '{name}'; válidos: {sorted(MODULES)}.")
        base[name] = bool(enabled)
    return base


def is_enabled(state: Any, name: str) -> bool:
    return bool(getattr(state, "optional_modules", {}).get(name, False))
