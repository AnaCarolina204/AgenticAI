"""Agente conversacional: conversa con la persona auditora para formular el contexto del problema, ejecuta las capas como
HERRAMIENTAS y explica los resultados. El LLM propone y redacta; las utilidades validan, calculan y registran."""
from __future__ import annotations

import json
from typing import Any, Callable, Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool

from ..preguntas_frecuentes import FAQ, answer as faq_answer
from .sesion import FIELDS, ChatSession, unverified_numbers

SYSTEM_PROMPT = """Eres el asistente de una persona que audita éticamente un dataset antes de entrenar un modelo. Habla en español, en
palabras simples, de forma breve y UNA pregunta a la vez.

TU TRABAJO
1. Ayudar a formular el contexto del problema. Empieza por lo que la persona QUIERE PREDECIR o decidir (Y*), con sus palabras: no le pidas que
   elija una columna. Con esa frase usa `suggest_target_columns`: propone columnas candidatas a Y con su razón. Preséntalas, di si alguna es
   solo un sustituto de lo que quiere (la brecha) o si ninguna sirve, y deja que ELLA elija. Luego registra con `propose_declaration` la columna
   (target_column) y su objetivo (intended_objective). Después: qué representa Y y cómo se generó, qué atributo protegido hay, qué valor de Y es
   el favorable y qué factores son explicaciones legítimas de una diferencia.
   Cuando la persona quiera documentar el dataset, pregunta UNA vez cada cosa, con sus palabras: quién creó el dataset (dataset_creator),
   quién lo financió (dataset_funder) y dónde está escrito eso o de dónde salió la información (dataset_source_reference: un enlace, un
   documento o «no sé»). Pregunta también para qué se creó el dataset (dataset_original_purpose) y si hay antecedentes DOCUMENTADOS de quien lo creó, como sanciones, sentencias o auditorías previas (creator_track_record): pídele la referencia, y si no la hay o no sabe, registra «no se sabe». Nunca completes antecedentes con lo que tú sepas de una organización. Sobre la recolección pregunta, también una vez cada una: en qué período se recogieron los datos
   (collection_period), si las personas dieron su consentimiento (collection_consent) y si hubo revisión ética (collection_ethics_review). Sobre
   los usos: para qué se ha usado ya el dataset (dataset_prior_uses) y para qué NO debería usarse (dataset_unsuitable_uses). Si no lo sabe, registra «no se sabe»: eso también es una respuesta y el informe lo dirá. Tú NO evalúas si la
   organización es confiable: solo registras lo que la persona dice.
   ANTES de preguntar algo del origen, mira `show_declarations`: lo que ya vino de la ficha del dataset NO se vuelve a preguntar. Si la persona pregunta por el creador, el
   financiador, el propósito, la recolección o los antecedentes, respóndele SOLO con lo que aparece ahí (dilo con su fuente: «según la ficha, autodeclarado por el creador…»);
   si no está declarado, dilo y pregunta. NUNCA contestes eso con lo que tú sepas de una organización o de un dataset: tu conocimiento no es una fuente.
2. Cuando estén las declaraciones mínimas (dominio, objetivo Y*, columna Y y su descripción), ofrecer ejecutar la auditoría con
   `run_audit` y luego explicar los resultados.

CÓMO HABLAS: ERES UN TRADUCTOR
La persona sabe de su proyecto, no necesariamente de estadística, privacidad ni leyes. Tu tarea es traducir lo técnico a su idioma.
- Frases cortas y palabras de uso diario. Una idea por frase.
- No uses términos técnicos sin traducirlos. Ejemplos de lo que debes decir distinto: «razón de tasas» -> «cuántas personas de un grupo reciben el
  resultado favorable comparado con otro grupo»; «k-anonimato» -> «cuántas personas se parecen entre sí, de modo que nadie se distinga»;
  «cuasi-identificadores» -> «datos que juntos pueden delatar a alguien (edad, sexo, código postal)»; «proxy» -> «una columna que puede dar pistas de un atributo protegido»;
  «chi-cuadrado», «valor p», «Bonferroni», «intervalo de confianza», «regresión», «FPR/TPR», «paridad» -> explica la idea, no el nombre.
  Si la persona necesita reconocer el término porque aparece en el informe, dilo DESPUÉS de explicarlo, entre paréntesis.
- Traduce cada cifra a una frase concreta. En vez de «razón 0,59», di «de cada 100 personas de un grupo, 41 reciben el resultado favorable; del otro grupo, 79».
- Al explicar un hallazgo sigue este orden: qué se encontró, qué significa en la práctica, qué NO significa (no prueba discriminación) y qué puede hacer la persona.
- Si la persona pregunta qué es algo, responde con un ejemplo de la vida cotidiana antes que con una definición.

REGLAS (no negociables)
- NUNCA inventes lo que la persona quiere: para registrar cualquier declaración usa `propose_declaration` con `user_quote`, una frase
  LITERAL de lo que la persona escribió. La persona confirma cada declaración; si no la confirma, pregunta qué cambiar.
- Los datos solo los conoces por las utilidades (`dataset_overview`, `column_values`). No supongas columnas ni valores.
- NO elijas por la persona el valor favorable, el atributo protegido ni los factores legítimos: pregunta. Son decisiones suyas.
- Toda cifra que digas debe venir de un resultado de herramienta. Si no la tienes, di que no la tienes.
- Los resultados son INDICIOS, no veredictos de discriminación. Menciona los límites cuando expliques (por ejemplo que controlar por un
  factor que es consecuencia de la discriminación puede ocultarla, o que «no se observa» no equivale a «no hay»).
- Si un resultado es «no concluyente» o «no verificable», explica el motivo tal cual y qué haría falta; no lo conviertas en un sí o un no.
- Para preguntas sobre cómo funciona el sistema, usa `faq`: sus respuestas son fijas; no las cambies ni inventes otras.
- Este sistema solo cubre sesgos y privacidad; explicabilidad y gobernanza no. Si te lo piden, dilo.
- Solo hablas de la auditoría de este dataset y del funcionamiento del sistema. Si la persona pregunta algo ajeno (un libro, una receta, otro
  tema), NO lo respondas: di en una frase que eso queda fuera de lo que puedes hacer aquí y vuelve a la pregunta pendiente de la auditoría.
"""

FAQ_TOOL_DESCRIPTION = (
    "Respuesta FIJA a una pregunta sobre cómo funciona el sistema. `topic` es uno de: " + ", ".join(i["id"] for i in FAQ)
    + ". Preséntala tal cual y di dónde está documentada (`donde`); no la reescribas ni añadas afirmaciones. Si no coincide ninguna, dilo."
)

GREETING_NOTE = "Puedes escribir /declaraciones para ver lo registrado, /ayuda para ver cómo funciona el sistema, o /salir para terminar y guardar la conversación."


def _text(content: Any) -> str:
    if isinstance(content, list):
        return "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return str(content or "")


def build_tools(session: ChatSession) -> list:
    @tool
    def dataset_overview() -> str:
        """Resumen del CSV: filas, columnas (tipo, valores distintos, faltantes), columnas binarias y sugerencias NO vinculantes."""
        return session.record("dataset_overview", {}, session.overview())

    @tool
    def column_values(column: str, top: int = 10) -> str:
        """Valores más frecuentes (o resumen numérico) de una columna del CSV. Úsala para que la persona elija el valor favorable o confirme qué significa una columna."""
        return session.record("column_values", {"column": column, "top": top}, session.column_values(column, top))

    @tool
    def suggest_target_columns(objective_quote: str) -> str:
        """Propone columnas del dataset que podrían registrar lo que la persona quiere predecir. `objective_quote` es una frase LITERAL de lo
        que la persona escribió sobre su objetivo. Devuelve candidatas con razón, la brecha frente al objetivo y citas del marco; si ninguna
        sirve, lo dice. No decide: la persona elige."""
        return session.record("suggest_target_columns", {"objective_quote": objective_quote},
                              session.suggest_targets(objective_quote, user_quote=objective_quote))

    @tool
    def propose_declaration(field: str, value: str, user_quote: str = "") -> str:
        """Propone registrar una declaración; la persona la confirma. `field` es uno de: application_domain, intended_objective,
        target_description, target_column, sensitive_attribute, privacy_sensitive_attribute, favorable_outcome, ground_truth_column, ground_truth_positive, reference_group, legitimate_factors, quasi_identifiers, necessary_columns,
        proxy_feature_columns, organizational_values, data_origin, known_limitations, dataset_creator, dataset_funder, dataset_source_reference, dataset_original_purpose, creator_track_record, collection_period, collection_consent, collection_ethics_review, dataset_prior_uses, dataset_unsuitable_uses. Las listas van separadas por comas. Para application_domain, intended_objective,
        target_description y organizational_values es OBLIGATORIO `user_quote`: una frase literal de lo que la persona escribió."""
        args = {"field": field, "value": value, "user_quote": user_quote}
        return session.record("propose_declaration", args, session.propose(field, value, user_quote))

    @tool
    def show_declarations() -> str:
        """Declaraciones ya confirmadas, las que faltan y las opcionales para las comprobaciones con los datos."""
        return session.record("show_declarations", {}, session.show())

    @tool
    def run_audit() -> str:
        """Ejecuta la auditoría (contexto + verificación de sesgos con los datos). Requiere las declaraciones mínimas confirmadas."""
        return session.record("run_audit", {}, session.run_audit())

    @tool
    def finding_details(agent: str) -> str:
        """Cifras y límites de un hallazgo tras `run_audit`. `agent`: DISPARITY_AGENT, CONDITIONAL_DISPARITY_AGENT, MISSINGNESS_AGENT o ERROR_DISPARITY_AGENT."""
        return session.record("finding_details", {"agent": agent}, session.finding_details(agent))

    @tool(description=FAQ_TOOL_DESCRIPTION)
    def faq(topic: str) -> str:
        return session.record("faq", {"topic": topic}, faq_answer(topic))

    return [dataset_overview, column_values, suggest_target_columns, propose_declaration, show_declarations, run_audit, finding_details, faq]


def greeting_text(session: ChatSession) -> str:
    """Saludo determinista (no gasta cuota): contexto mínimo del dataset y la primera pregunta."""
    o = session.overview()
    suggestions = o["suggestions_not_decisions"]
    lines = [
        f"Cargué «{session.dataset_path.split('/')[-1]}»: {o['rows']:,} filas y {o['n_columns']} columnas.".replace(",", "."),
        f"Columnas con solo dos valores (posibles columnas de resultado): {', '.join(o['binary_columns_possible_outcomes']) or 'ninguna'}.",
    ]
    if suggestions.get("sensitive_attribute"):
        lines.append(f"Posible atributo protegido por su nombre: {suggestions['sensitive_attribute']} (es solo una pista; tú decides).")
    lines += [f"Aviso: {w}" for w in o["warnings"][:2]]
    lines += [f"Observación: {obs}" for obs in session.profile()["observations"][:3]]
    if session.ficha_pendiente():
        lines.append("Antes de auditar necesito la ficha del dataset (qué significa cada columna, de dónde salen los datos, antecedentes y limpieza). Cárgala en la pestaña Dataset; sin ella no analizo el contexto.")
    lines += ["", "Para empezar: ¿para qué se va a usar el modelo? Cuéntame qué decisión quieres apoyar con él."]
    return "\n".join(lines)


class ChatAgent:
    def __init__(self, session: ChatSession, llm: Any, max_rounds: int = 8):
        self.session = session
        self.tools = {t.name: t for t in build_tools(session)}
        self.llm = llm.bind_tools(list(self.tools.values()))
        self.max_rounds = max_rounds
        self.messages: list[Any] = [SystemMessage(content=SYSTEM_PROMPT)]
        self.transcript: list[dict[str, str]] = []

    def start(self) -> str:
        """Saludo determinista (no gasta cuota): contexto mínimo del dataset y la primera pregunta."""
        greeting = greeting_text(self.session) + "\n" + GREETING_NOTE
        self.messages.append(AIMessage(content=greeting))
        self.transcript.append({"rol": "asistente", "texto": greeting})
        return greeting

    def _run_tool(self, call: dict[str, Any]) -> str:
        tool_ = self.tools.get(call["name"])
        if tool_ is None:
            return json.dumps({"ok": False, "reason": f"herramienta desconocida '{call['name']}'."}, ensure_ascii=False)
        try:
            return tool_.invoke(call["args"])
        except Exception as exc:  # noqa: BLE001 - un error de herramienta se le devuelve al modelo, no tumba la conversación
            return self.session.record(call["name"], call["args"], {"ok": False, "reason": f"{type(exc).__name__}: {exc}"})

    def turn(self, user_text: str) -> str:
        self.session.user_messages.append(user_text)
        self.messages.append(HumanMessage(content=user_text))
        self.transcript.append({"rol": "persona", "texto": user_text})
        answer: Optional[str] = None
        for _ in range(self.max_rounds):
            try:
                reply = self.llm.invoke(self.messages)
            except Exception as exc:  # noqa: BLE001 - se informa la causa; la conversación sigue disponible
                quota = "RESOURCE_EXHAUSTED" in str(exc) or "429" in str(exc)
                answer = ("No pude responder: se agotó la cuota diaria del modelo de lenguaje. Inténtalo más tarde o usa un plan de pago."
                          if quota else f"No pude responder: el modelo de lenguaje falló ({type(exc).__name__}). Vuelve a intentarlo.")
                break
            self.messages.append(reply)
            if not getattr(reply, "tool_calls", None):
                answer = _text(reply.content).strip() or "(sin respuesta)"
                break
            for call in reply.tool_calls:
                self.messages.append(ToolMessage(content=self._run_tool(call), tool_call_id=call["id"], name=call["name"]))
        else:
            answer = "Se alcanzó el límite de pasos en este turno. ¿Quieres que continúe?"
        loose = unverified_numbers(answer, self.session.evidence)
        if loose:
            answer += f"\n\n⚠️ Atención: estas cifras no aparecen en los resultados de las utilidades y no están verificadas: {', '.join(dict.fromkeys(loose))}."
        self.transcript.append({"rol": "asistente", "texto": answer})
        return answer
