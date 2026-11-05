"""Verificación de citas, en un solo lugar. No contiene lógica propia: reexporta lo que ya existe.

Una cita `[archivo · sección]` del plan del modelo solo vale si existe entre los fragmentos que se le entregaron al modelo; el resto se
descarta como inválida y se informa. Lo mismo para las citas de la línea base, que se resuelven por identificador de pasaje.
"""
from __future__ import annotations

from .agente_capa1 import FragmentoCitable
from .agente_capa1 import PlanInconsistenteError
from .agente_capa1 import _validar_coherencia as validar_coherencia_del_plan
from .agente_capa1 import extraer_citas as extraer_citas_validas
from .puente_capa1 import citation_records as registros_de_citas

__all__ = ["FragmentoCitable", "PlanInconsistenteError", "validar_coherencia_del_plan", "extraer_citas_validas", "registros_de_citas"]
