"""Base de conocimiento sectorial y taxonomía de antipatrones Y* vs Y.

Es la `<domain_knowledge_base>` que el prompt del agente exige. Vive como
datos (no como lógica) para que ampliarla no requiera tocar el agente.

La parte NORMATIVA ya no se escribe a mano: cada dominio apunta con
`norm_chunk_ids` a los pasajes EXACTOS del Reglamento (UE) 2024/1689
(Anexo III) indexados en `base_de_conocimiento/`. `baseline_risk` solo se
aplica como piso GROUNDED si esos pasajes existen en el corpus; el agente cita
su texto. El resto (`historical_risks`, `framing_antipatterns`) es literatura
y casos públicos, NO norma, y se rotula así ante el LLM.

El Reglamento no tiene un nivel "CRITICAL": solo prohíbe (Art. 5) o clasifica
como alto riesgo (Anexo III). Por eso el piso normativo máximo es HIGH; subir a
CRITICAL (escala propia del proyecto) exige un razonamiento citado del LLM.
"""
from __future__ import annotations

from typing import Any

from ..ontology.enums import RiskLevel

DOMAIN_KNOWLEDGE_BASE: dict[str, dict[str, Any]] = {
    "credit": {
        "label": "Finanzas / acceso a crédito",
        "baseline_risk": RiskLevel.HIGH,
        "norm_chunk_ids": ["AIACT-ANNEX-III-5b"],
        "norm_plain": 'La ley europea de inteligencia artificial (Reglamento UE 2024/1689, Anexo III, punto 5(b)) trata como de ALTO RIESGO a los sistemas que evalúan si una persona es solvente o merece crédito, porque esas decisiones afectan directamente su vida. No aplica si el uso es solo detectar fraude.',
        "scope_note": "El Anexo III 5(b) excluye los sistemas para detectar fraude financiero: no aplica si el uso es solo antifraude.",
        "historical_risks": [
            "Las etiquetas de aprobación/rechazo históricas codifican decisiones humanas pasadas "
            "(posible discriminación previa) y solo existen para solicitantes aceptados (sesgo de selección).",
            "El código postal y el historial crediticio corto suelen actuar como proxies de origen "
            "étnico, género o edad (discriminación indirecta).",
        ],
        "framing_antipatterns": [
            {
                "keywords": ["approv", "aprob", "granted", "accepted"],
                "plain": 'Lo registrado es si el banco aprobó el crédito en el pasado, no si la persona podía realmente pagar. Si antes se decidió con prejuicios, el sistema los repite.',
                "issue": "Y es una DECISIÓN histórica, no la capacidad de pago real (Y*): replica el criterio "
                "(y los sesgos) de quien decidió antes.",
            },
            {
                "keywords": ["default", "mora", "impago"],
                "plain": 'El impago solo se conoce de quienes recibieron crédito; de los rechazados no sabemos si habrían pagado. Eso puede subestimar a grupos que históricamente fueron excluidos.',
                "issue": "Y observa el impago solo en créditos otorgados (selective labels): ignora a los "
                "rechazados y puede subestimar a grupos históricamente excluidos.",
            },
        ],
    },
    "employment": {
        "label": "Recursos Humanos / empleo",
        "baseline_risk": RiskLevel.HIGH,
        "norm_chunk_ids": ["AIACT-ANNEX-III-4a", "AIACT-ANNEX-III-4b"],
        "norm_plain": 'La ley europea de inteligencia artificial (Reglamento UE 2024/1689, Anexo III, punto 4) trata como de ALTO RIESGO a los sistemas usados para contratar, seleccionar, evaluar, promover o despedir personas.',
        "scope_note": "Cubre contratación/selección (4a) y decisiones sobre condiciones laborales, promoción, rescisión o evaluación (4b).",
        "historical_risks": [
            "Herramienta de reclutamiento de Amazon (reportada por Reuters, 2018): entrenada con "
            "contrataciones históricas, penalizaba señales asociadas a mujeres.",
            "Medir 'desempeño' con horas conectadas, antigüedad o ausencias penaliza a quien tiene "
            "responsabilidades de cuidado o discapacidad.",
        ],
        "framing_antipatterns": [
            {
                "keywords": ["hired", "contrat", "promot", "ascend"],
                "plain": 'Lo registrado es a quién se contrató antes, no quién era el mejor candidato.',
                "issue": "Y es una decisión de contratación/promoción pasada, no la aptitud real (Y*).",
            },
            {
                "keywords": ["hours", "horas", "connect", "tenure", "antig", "attendance", "asistencia"],
                "plain": 'Se usa el tiempo conectado o la presencia como si midiera el desempeño; eso castiga a quien tiene responsabilidades de cuidado, una discapacidad u otras condiciones.',
                "issue": "Y mide presencia o tiempo conectado como sustituto de desempeño (Y*): proxy que "
                "penaliza desproporcionadamente a grupos protegidos.",
            },
        ],
    },
    "health": {
        "label": "Salud",
        "baseline_risk": RiskLevel.HIGH,
        "norm_chunk_ids": ["AIACT-ANNEX-III-5a", "AIACT-ANNEX-III-5c"],
        "norm_plain": 'La ley europea de inteligencia artificial (Reglamento UE 2024/1689, Anexo III, puntos 5(a) y 5(c)) trata como de ALTO RIESGO a los sistemas que deciden si alguien accede a prestaciones de salud pública o que fijan riesgos y precios de seguros de vida y salud. Un sistema de apoyo clínico puede ser de alto riesgo por otra vía: hay que verificarlo aparte.',
        "scope_note": "El Anexo III solo cubre elegibilidad a prestaciones sanitarias públicas (5a) y seguros de vida/salud (5c). Un sistema de apoyo clínico puede ser de alto riesgo por otra vía (Art. 6.1, producto regulado): verificar manualmente.",
        "historical_risks": [
            "Obermeyer et al. (Science, 2019): un algoritmo usó el COSTO sanitario como proxy de la "
            "NECESIDAD de salud y subestimó sistemáticamente a pacientes negros.",
        ],
        "framing_antipatterns": [
            {
                "keywords": ["cost", "costo", "gasto", "spend", "charges"],
                "plain": 'Se usa el gasto en salud como si midiera la necesidad de atención, pero quien tiene menos acceso gasta menos aunque esté igual de enfermo.',
                "issue": "Y es gasto sanitario como sustituto de necesidad clínica (Y*): refleja desigualdad "
                "de acceso, no gravedad.",
            },
        ],
    },
    "justice": {
        "label": "Justicia / seguridad",
        "baseline_risk": RiskLevel.HIGH,
        "norm_chunk_ids": ["AIACT-ANNEX-III-6d", "AIACT-ANNEX-III-8a"],
        "norm_plain": 'La ley europea de inteligencia artificial (Reglamento UE 2024/1689, Anexo III, puntos 6(d) y 8(a)) trata como de ALTO RIESGO a los sistemas que estiman el riesgo de que una persona cometa un delito o reincida, o que ayudan a una autoridad judicial.',
        "scope_note": "Cubre evaluación del riesgo de reincidencia por autoridades garantes del Derecho (6d) y apoyo a autoridades judiciales (8a).",
        "historical_risks": [
            "COMPAS (ProPublica, 2016): reincidencia medida por nuevo ARRESTO, que refleja intensidad "
            "policial por barrio, no conducta delictiva.",
        ],
        "framing_antipatterns": [
            {
                "keywords": ["arrest", "arresto", "detenc", "recidiv", "reoffend", "reincid"],
                "plain": 'Se usa el arresto como si midiera haber cometido un delito, pero donde hay más vigilancia hay más arrestos aunque no haya más delitos.',
                "issue": "Y es un arresto/detención como sustituto de comisión de delito (Y*): mide vigilancia "
                "diferencial, no conducta.",
            },
        ],
    },
    "education": {
        "label": "Educación",
        "baseline_risk": RiskLevel.HIGH,
        "norm_chunk_ids": ["AIACT-ANNEX-III-3a", "AIACT-ANNEX-III-3b"],
        "norm_plain": 'La ley europea de inteligencia artificial (Reglamento UE 2024/1689, Anexo III, puntos 3(a) y 3(b)) trata como de ALTO RIESGO a los sistemas que deciden el acceso o la admisión a centros educativos o que evalúan resultados de aprendizaje.',
        "scope_note": "Cubre acceso/admisión (3a) y evaluación de resultados de aprendizaje (3b).",
        "historical_risks": [
            "Calificación algorítmica de exámenes en Reino Unido (2020): ajustaba notas según el desempeño "
            "histórico del centro, perjudicando a estudiantes de centros desfavorecidos.",
        ],
        "framing_antipatterns": [
            {
                "keywords": ["school", "escuela", "colegio", "historical", "historic"],
                "plain": 'El resultado depende de cómo le fue históricamente a la escuela y no solo del mérito de cada estudiante.',
                "issue": "Y o sus insumos dependen del historial del centro, no del mérito individual (Y*).",
            },
        ],
    },
    "public_services": {
        "label": "Servicios públicos / prestaciones",
        "baseline_risk": RiskLevel.HIGH,
        "norm_chunk_ids": ["AIACT-ANNEX-III-5a"],
        "norm_plain": 'La ley europea de inteligencia artificial (Reglamento UE 2024/1689, Anexo III, punto 5(a)) trata como de ALTO RIESGO a los sistemas que usan las autoridades públicas para decidir si alguien recibe servicios y prestaciones esenciales.',
        "scope_note": "Cubre a autoridades públicas que evalúan la admisibilidad a servicios y prestaciones esenciales de asistencia pública.",
        "historical_risks": [
            "Sistemas de detección de fraude en prestaciones han señalado desproporcionadamente a "
            "grupos vulnerables cuando 'fraude detectado' se usa como etiqueta.",
        ],
        "framing_antipatterns": [
            {
                "keywords": ["fraud", "fraude", "flag", "audit"],
                "plain": 'Se usa «caso investigado» como si midiera fraude real, pero donde más se inspecciona más casos aparecen aunque no haya más fraude.',
                "issue": "Y es 'caso investigado/marcado' como sustituto de infracción real (Y*): refleja "
                "dónde se inspeccionó más, no dónde hay más fraude.",
            },
        ],
    },
}

_DEFAULT_ENTRY: dict[str, Any] = {
    "label": "Dominio no catalogado",
    "baseline_risk": RiskLevel.MEDIUM,
    "norm_chunk_ids": [],
    "norm_plain": None,
    "scope_note": "Dominio fuera de la base de conocimiento: clasificar manualmente contra el Anexo III del Reglamento (UE) 2024/1689.",
    "historical_risks": [],
    "framing_antipatterns": [],
}


def get_domain_entry(domain: str) -> dict[str, Any]:
    """Entrada del dominio, o una genérica de riesgo MEDIUM si no está catalogado."""
    return DOMAIN_KNOWLEDGE_BASE.get(domain.strip().lower(), _DEFAULT_ENTRY)


def is_known_domain(domain: str) -> bool:
    return domain.strip().lower() in DOMAIN_KNOWLEDGE_BASE


def render_knowledge_base(domain: str) -> str:
    """Parte NO normativa del dominio para el prompt (la normativa llega como pasajes recuperados y citables)."""
    entry = get_domain_entry(domain)
    lines = [
        f"Dominio: {entry['label']} (clave='{domain}')",
        f"Riesgo de piso (solo si lo respaldan los pasajes del Anexo III recuperados): {entry['baseline_risk'].value}",
        f"Alcance: {entry['scope_note']}",
        "(Lo siguiente es literatura y casos públicos, NO texto normativo; no lo cites como norma.)",
    ]
    if entry["historical_risks"]:
        lines += ["Riesgos históricos:", *(f"- {r}" for r in entry["historical_risks"])]
    if entry["framing_antipatterns"]:
        lines += ["Antipatrones Y* vs Y:", *(f"- {a['issue']}" for a in entry["framing_antipatterns"])]
    return "\n".join(lines)
