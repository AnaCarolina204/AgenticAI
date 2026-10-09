"""Ontología de comunicación inter-agente: AgentCommunicationMessage (Pydantic v2)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .enums import AgentRole, EthicalDimension, RiskLevel


class MessageHeader(BaseModel):
    """
    Encabezado de enrutamiento, separado del contenido del mensaje.

    Se modela como sub-objeto propio (en vez de campos sueltos en
    `AgentCommunicationMessage`) porque el enrutamiento -- quién envía, a
    quién, con qué id de correlación -- es una responsabilidad de
    infraestructura de mensajería distinta del contenido ético analizado;
    separarlas permite auditar la traza de comunicación (quién habló con
    quién y cuándo) sin acoplarse al esquema del hallazgo.
    """

    model_config = ConfigDict(frozen=True)  # Un header no debe mutar tras su creación (trazabilidad).

    sender: AgentRole
    receiver: AgentRole
    # No lleva default: cada nodo debe pasar explícitamente `state.audit_id`
    # como correlation_id, para que TODOS los mensajes de una misma
    # auditoría (las 4 dimensiones) queden correlacionados entre sí --
    # patrón estándar de trazabilidad distribuida (correlation id).
    correlation_id: uuid.UUID
    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AgentCommunicationMessage(BaseModel):
    """
    Contrato de comunicación inter-agente: es el ÚNICO formato en el que un
    agente especialista puede reportar un hallazgo al Supervisor.

    `extra="forbid"` + `frozen=True`: un mensaje de auditoría es, por
    definición, un registro inmutable y estrictamente tipado -- si un campo
    no está declarado en el contrato, se rechaza en vez de aceptarse
    silenciosamente (falla rápido ante cambios de esquema no coordinados
    entre agentes).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    header: MessageHeader
    ethical_dimension: EthicalDimension
    risk_level: RiskLevel
    metric_name: str
    metric_value: float
    reference_threshold: float
    description: str
    # Chain-of-Thought: la secuencia de pasos que documenta CÓMO se llegó a
    # `risk_level`. Es obligatoria (ver validador) porque un hallazgo sin
    # razonamiento explícito no es auditable por un humano.
    reasoning_chain: list[str] = Field(default_factory=list)

    # Snippet de mitigación determinista (ej. Fairlearn), producido
    # exclusivamente por un motor de PRESCRIPCIÓN (ej. criterio "Reducción
    # de Prejuicios") -- nunca se ejecuta automáticamente ni modifica datos;
    # es texto para que un humano lo revise y aplique. Se declara como
    # campo explícito (no como entrada libre en `description`) para que
    # `extra="forbid"` lo siga rechazando si llega mal formado, en vez de
    # aceptarlo silenciosamente. Los hallazgos de medición (no prescriptivos)
    # simplemente lo dejan en `None`.
    remediation_recipe: Optional[str] = None

    # Cifras de fondo del hallazgo (tasas por grupo, columnas afectadas, ...), JSON-serializables. Es lo que
    # permite explicar el hallazgo en palabras simples sin re-parsear `description`: la capa de explicación
    # (`ethical_audit/explain/`) traduce `metric_name` + `evidence` a lenguaje llano, de forma determinista.
    evidence: dict[str, Any] = Field(default_factory=dict)

    @field_validator("reasoning_chain")
    @classmethod
    def _reasoning_chain_must_not_be_empty(cls, value: list[str]) -> list[str]:
        """
        Rechaza construir el mensaje si `reasoning_chain` llega vacío.

        Se valida a nivel de Pydantic (y no solo "se espera que el agente lo
        rellene") porque `AgentCommunicationMessage` es el contrato formal
        entre agentes: si un worker olvida generar la cadena de razonamiento,
        es preferible que falle aquí, de forma temprana y explícita, a que
        el hallazgo llegue al Supervisor/reporte final sin justificación
        auditable. `value` es la lista de pasos ya asignada al campo antes
        de la validación; se retorna sin modificar cuando pasa el chequeo.
        """
        if not value:
            raise ValueError(
                "reasoning_chain no puede estar vacío: toda conclusión debe ser explicable/auditable."
            )
        return value
