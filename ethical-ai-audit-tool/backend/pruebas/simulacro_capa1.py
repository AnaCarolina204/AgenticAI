"""Capa 1 simulada para los tests del analizador: sin Gemini ni RAG."""
from __future__ import annotations

from typing import Any, Optional

from auditoria_etica.capa1_contexto.agente_capa1 import FragmentoCitable, OutputLayer1AuditPlan, nivel_desde_idc

CITA_LEY = {
    "archivo": "ReglamentoIAUE.md", "seccion": "ANEXO III > 5. Acceso a servicios esenciales", "jerarquia": "1_LEY",
    "campo": "justificacion_legal", "texto": "[ReglamentoIAUE.md · ANEXO III]\nevaluar la solvencia de personas físicas",
}
CITA_ISO = {
    "archivo": "ISO_24027_Sintesis.md", "seccion": "3.1 Sesgo de Encuadre", "jerarquia": "2_ESTANDAR",
    "campo": "fundamentacion_teorica", "texto": "[ISO_24027_Sintesis.md · 3.1]\n[LIT] Descalce entre Y* e Y.",
}


def make_plan(
    *, riesgo: str = "ALTO", categoria: Optional[str] = "5. Acceso a servicios esenciales", idc: int = 60, subtipos: tuple = (),
    evidencia: tuple = (), proxies: tuple = (), pruebas: tuple = (), y: str = "loan_approved", parametros: Optional[dict] = None,
) -> OutputLayer1AuditPlan:
    return OutputLayer1AuditPlan.model_validate(
        {
            "clasificacion_riesgo_eu_ai_act": {
                "nivel_riesgo": riesgo, "categoria_anexo_iii": categoria if riesgo != "NO_DETERMINABLE" else None,
                "justificacion_legal": "Uso de alto riesgo [ReglamentoIAUE.md · ANEXO III].",
            },
            "evaluacion_sesgo_medicion": {
                "constructo_Y_star": "Capacidad de pago", "variable_Y": y, "idc": idc, "nivel_riesgo": nivel_desde_idc(idc).value,
                "subtipos_sesgo_detectados": list(subtipos), "evidencia_textual": list(evidencia),
                "fundamentacion_teorica": "Fundamentación de la Capa 1 [ISO_24027_Sintesis.md · 3.1].",
            },
            "atributos_y_proxies_identificados": {
                "atributos_directos": ["gender"],
                "proxies_sospechosas": [
                    {"variable": v, "atributo_sensible_relacionado": "gender", "justificacion": "puede delatar el atributo"} for v in proxies
                ],
            },
            "instrucciones_para_capa_2": {
                "ejecutar_capa_2": bool(pruebas),
                "pruebas_estadisticas_solicitadas": [
                    {"nombre_prueba": n, "variables_involucradas": list(v), "justificacion": "verifica la sospecha"} for n, v in pruebas
                ],
                "parametros_evaluacion": parametros or {
                    "origen": "NO_DEFINIDO", "resultado_favorable": None, "umbral_favorable": None, "grupos_referencia": [], "justificacion": "Sin escala declarada.",
                },
            },
        }
    )


class FakeAgent:
    """Hace de `ContextAgentLayer1`: devuelve el plan, o lanza `error`, y expone las citas como el agente real."""

    def __init__(
        self, plan: Optional[OutputLayer1AuditPlan] = None, *, citas: Optional[list[dict[str, str]]] = None,
        invalidas: Optional[list[str]] = None, error: Optional[Exception] = None, recuperados: Optional[list[FragmentoCitable]] = None,
    ):
        self.plan, self.error = plan, error
        self.ultimas_citas = [CITA_LEY] if citas is None else citas
        self.ultimas_citas_invalidas = invalidas or []
        self.ultima_recuperacion = recuperados if recuperados is not None else [
            FragmentoCitable("ReglamentoIAUE.md", "ANEXO III", "1_LEY", "t"), FragmentoCitable("ISO_24027_Sintesis.md", "3.1", "2_ESTANDAR", "t"),
        ]
        self.requests: list[Any] = []

    def ejecutar_auditoria_contextual(self, request):
        self.requests.append(request)
        if self.error:
            raise self.error
        return self.plan
