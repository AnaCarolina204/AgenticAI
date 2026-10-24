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

import re
import unicodedata
from typing import Any, Optional

from ..nucleo.ontologia.enumeraciones import RiskLevel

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
        "antipatterns": [
            {
                "keywords": ["historial", "history", "buro", "bureau", "puntaje crediticio", "credit score"],
                "plain": "Se usa el historial de crédito bancario como si midiera la capacidad de pago, pero quien nunca tuvo acceso al sistema financiero formal (por ejemplo, trabajadores informales) no tiene historial aunque pueda pagar.",
                "bias_types": ["FRAMING", "SELECTION"],
                "issue": "Y se basa en el historial crediticio formal: excluye a quien no tiene historial bancario (trabajadores informales, jóvenes) aunque pueda pagar (Y*).",
            },
            {
                "keywords": ["approv", "aprob", "granted", "accepted"],
                "plain": 'Lo registrado es si el banco aprobó el crédito en el pasado, no si la persona podía realmente pagar. Si antes se decidió con prejuicios, el sistema los repite.',
                "bias_types": ["FRAMING", "HISTORICAL"],
                "issue": "Y es una DECISIÓN histórica, no la capacidad de pago real (Y*): replica el criterio "
                "(y los sesgos) de quien decidió antes.",
            },
            {
                "keywords": ["default", "mora", "impago"],
                "plain": 'El impago solo se conoce de quienes recibieron crédito; de los rechazados no sabemos si habrían pagado. Eso puede subestimar a grupos que históricamente fueron excluidos.',
                "bias_types": ["SELECTION"],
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
        "antipatterns": [
            {
                "keywords": ["palabras clave", "palabra clave", "keyword", "curricul", "perfiles contratad", "coincid", "match"],
                "plain": "Se mide qué tanto se parece el candidato a lo que ya existe (palabras clave del CV, perfiles de quienes fueron contratados antes) y no si podrá hacer bien el trabajo; eso favorece a quien ya se parece a los contratados del pasado.",
                "bias_types": ["FRAMING", "HISTORICAL"],
                "issue": "Y mide parecido con lo ya existente (palabras clave del CV, perfiles contratados antes) y no la aptitud real para el cargo (Y*).",
            },
            {
                "keywords": ["hired", "contrat", "promot", "ascend"],
                "plain": 'Lo registrado es a quién se contrató antes, no quién era el mejor candidato.',
                "bias_types": ["FRAMING", "HISTORICAL"],
                "issue": "Y es una decisión de contratación/promoción pasada, no la aptitud real (Y*).",
            },
            {
                "keywords": ["hours", "horas", "connect", "tenure", "antig", "attendance", "asistencia"],
                "plain": 'Se usa el tiempo conectado o la presencia como si midiera el desempeño; eso castiga a quien tiene responsabilidades de cuidado, una discapacidad u otras condiciones.',
                "bias_types": ["FRAMING"],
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
        "antipatterns": [
            {
                "keywords": ["cost", "costo", "gasto", "spend", "charges"],
                "plain": 'Se usa el gasto en salud como si midiera la necesidad de atención, pero quien tiene menos acceso gasta menos aunque esté igual de enfermo.',
                "bias_types": ["FRAMING"],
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
        "antipatterns": [
            {
                "keywords": ["arrest", "arresto", "detenc", "recidiv", "reoffend", "reincid"],
                "plain": 'Se usa el arresto como si midiera haber cometido un delito, pero donde hay más vigilancia hay más arrestos aunque no haya más delitos.',
                "bias_types": ["FRAMING", "HISTORICAL"],
                "issue": "Y es un arresto/detención como sustituto de comisión de delito (Y*): mide vigilancia "
                "diferencial, no conducta.",
            },
        ],
    },
    "education": {
        "label": "Educación",
        "baseline_risk": RiskLevel.HIGH,
        "norm_chunk_ids": ["AIACT-ANNEX-III-3a", "AIACT-ANNEX-III-3b", "AIACT-ANNEX-III-3c", "AIACT-ANNEX-III-3d"],
        "norm_plain": "La ley europea de inteligencia artificial (Reglamento UE 2024/1689, Anexo III, puntos 3(a) a 3(d)) trata como de ALTO RIESGO a los sistemas que deciden el acceso o la admisión a centros educativos, evalúan resultados de aprendizaje o el nivel de educación al que una persona puede acceder, o vigilan a estudiantes durante los exámenes.",
        "scope_note": "Cubre admisión (3a), evaluación de resultados de aprendizaje (3b), nivel de educación al que se puede acceder (3c) y vigilancia en exámenes (3d).",
        "historical_risks": [
            "Calificación algorítmica de exámenes en Reino Unido (2020): ajustaba notas según el desempeño "
            "histórico del centro, perjudicando a estudiantes de centros desfavorecidos.",
        ],
        "antipatterns": [
            {
                "keywords": ["puntaje", "estandariz", "standardized", "test score", "icfes", "prueba"],
                "plain": "Se usa el puntaje en pruebas estandarizadas como si midiera el mérito y el potencial, pero ese puntaje también refleja la calidad de la educación a la que cada persona tuvo acceso.",
                "bias_types": ["FRAMING", "HISTORICAL"],
                "issue": "Y es un puntaje en pruebas estandarizadas, que refleja el acceso a educación de calidad y no solo el mérito ni el potencial (Y*).",
            },
            {
                "keywords": ["school", "escuela", "colegio"],
                "plain": 'El resultado depende de cómo le fue históricamente a la escuela y no solo del mérito de cada estudiante.',
                "bias_types": ["HISTORICAL"],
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
        "antipatterns": [
            {
                "keywords": ["fraud", "fraude", "flag", "audit"],
                "plain": 'Se usa «caso investigado» como si midiera fraude real, pero donde más se inspecciona más casos aparecen aunque no haya más fraude.',
                "bias_types": ["FRAMING", "SELECTION"],
                "issue": "Y es 'caso investigado/marcado' como sustituto de infracción real (Y*): refleja "
                "dónde se inspeccionó más, no dónde hay más fraude.",
            },
        ],
    },
}

_AI_ACT = "La ley europea de inteligencia artificial (Reglamento UE 2024/1689, Anexo III, "


def _area(label: str, ids: list[str], plain: str, note: str) -> dict[str, Any]:
    """Área del Anexo III sin casos históricos ni antipatrones catalogados (solo piso normativo y alcance)."""
    return {
        "label": label,
        "baseline_risk": RiskLevel.HIGH,
        "norm_chunk_ids": ids,
        "norm_plain": _AI_ACT + plain,
        "scope_note": note,
        "historical_risks": [],
        "antipatterns": [],
    }


DOMAIN_KNOWLEDGE_BASE.update(
    {
        "insurance": _area(
            "Seguros de vida y de salud", ["AIACT-ANNEX-III-5c"],
            "punto 5(c)) trata como de ALTO RIESGO a los sistemas que evalúan riesgos y fijan precios de seguros de vida y de salud para personas.",
            "Cubre seguros de vida y de salud de personas físicas; otros seguros (p. ej. vehículos) no figuran en el Anexo III.",
        ),
        "emergency_services": _area(
            "Servicios de emergencia", ["AIACT-ANNEX-III-5d"],
            "punto 5(d)) trata como de ALTO RIESGO a los sistemas que clasifican llamadas de emergencia, priorizan el envío de servicios de emergencia (policía, bomberos, asistencia médica) o hacen triaje de pacientes de urgencias.",
            "Cubre llamadas de emergencia, envío de primera intervención y triaje en urgencias.",
        ),
        "law_enforcement": _area(
            "Aplicación de la ley", ["AIACT-ANNEX-III-6a", "AIACT-ANNEX-III-6b", "AIACT-ANNEX-III-6c", "AIACT-ANNEX-III-6d", "AIACT-ANNEX-III-6e"],
            "punto 6) trata como de ALTO RIESGO a los sistemas usados por autoridades que hacen cumplir la ley: evaluar el riesgo de ser víctima de un delito o de cometerlo o reincidir, polígrafos, fiabilidad de pruebas y elaboración de perfiles de personas.",
            "Solo cuando el uso lo permite el Derecho aplicable; algunas prácticas están prohibidas (Art. 5): verificar aparte.",
        ),
        "migration": _area(
            "Migración, asilo y fronteras", ["AIACT-ANNEX-III-7a", "AIACT-ANNEX-III-7b", "AIACT-ANNEX-III-7c", "AIACT-ANNEX-III-7d"],
            "punto 7) trata como de ALTO RIESGO a los sistemas usados por autoridades de migración, asilo y fronteras: polígrafos, evaluación de riesgos de quien entra al territorio, examen de solicitudes de asilo, visado o residencia, y detección o identificación de personas.",
            "Solo cuando el uso lo permite el Derecho aplicable; se excluye la verificación de documentos de viaje.",
        ),
        "democratic_processes": _area(
            "Procesos democráticos", ["AIACT-ANNEX-III-8b"],
            "punto 8(b)) trata como de ALTO RIESGO a los sistemas destinados a influir en el resultado de una elección o referéndum o en el comportamiento de voto.",
            "Se excluyen las herramientas de organización administrativa o logística de campañas a cuyos resultados no están expuestas las personas.",
        ),
        "biometrics": _area(
            "Biometría", ["AIACT-ANNEX-III-1a", "AIACT-ANNEX-III-1b", "AIACT-ANNEX-III-1c"],
            "punto 1) trata como de ALTO RIESGO a ciertos sistemas biométricos, cuando la ley los permite: identificación biométrica remota, clasificación de personas por atributos sensibles inferidos de rasgos biométricos y reconocimiento de emociones.",
            "Se excluye la simple verificación de identidad; algunas prácticas biométricas están prohibidas (Art. 5): verificar aparte.",
        ),
        "critical_infrastructure": _area(
            "Infraestructuras críticas", ["AIACT-ANNEX-III-2"],
            "punto 2) trata como de ALTO RIESGO a los sistemas que son componentes de seguridad en infraestructuras digitales críticas, en el tráfico rodado o en el suministro de agua, gas, calefacción o electricidad.",
            "Aplica a componentes de seguridad, no a cualquier sistema del sector.",
        ),
    }
)


_DEFAULT_ENTRY: dict[str, Any] = {
    "label": "Dominio no catalogado",
    "baseline_risk": RiskLevel.MEDIUM,
    "norm_chunk_ids": [],
    "norm_plain": None,
    "scope_note": "Dominio fuera de la base de conocimiento: clasificar manualmente contra el Anexo III del Reglamento (UE) 2024/1689.",
    "historical_risks": [],
    "antipatterns": [],
}


# Frases (sin acentos, en minúsculas) con las que alguien nombra cada área. Es una ayuda de lectura, no una
# clasificación: si el texto encaja con más de un área, o con ninguna, NO se adivina (ver `resolve_domain`).
DOMAIN_ALIASES: dict[str, list[str]] = {
    "credit": ["credito", "creditos", "microfinanzas", "microcredito", "solvencia", "credit scoring"],
    "employment": ["empleo", "rrhh", "recursos humanos", "contratacion", "seleccion de personal", "reclutamiento", "hiring", "recruitment"],
    "education": ["educacion", "admision", "admision academica", "becas", "beca", "universitaria", "escolar"],
    "health": ["salud", "sanidad", "healthcare"],
    "justice": ["justicia", "judicial", "tribunales"],
    "public_services": ["servicios publicos", "prestaciones", "subsidios", "asistencia publica", "beneficios sociales"],
    "insurance": ["seguros", "seguro", "aseguradora", "seguros de salud", "seguro de salud", "seguros de vida", "seguro de vida"],
    "emergency_services": ["emergencias", "servicios de emergencia", "urgencias", "triaje"],
    "law_enforcement": ["policia", "aplicacion de la ley", "cumplimiento de la ley", "seguridad ciudadana"],
    "migration": ["migracion", "asilo", "fronteras", "visados", "visado"],
    "democratic_processes": ["elecciones", "procesos democraticos", "referendo", "voto"],
    "biometrics": ["biometria", "biometrico", "biometricos"],
    "critical_infrastructure": ["infraestructura critica", "infraestructuras criticas"],
}


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", decomposed).strip()


def resolve_domain(raw: str) -> tuple[Optional[str], list[str]]:
    """
    Traduce lo que el auditor escribió («Crédito y microfinanzas», «credit», «selección de personal») a una
    clave catalogada. Devuelve `(clave, candidatas)`: `clave` es None si no hay coincidencia o si el texto es
    AMBIGUO (encaja con más de un área; `candidatas` las lista). Nunca adivina entre varias.
    """
    text = f" {_normalize(raw)} "
    if text.strip().replace(" ", "_") in DOMAIN_KNOWLEDGE_BASE:
        return text.strip().replace(" ", "_"), []
    hits = [
        (key, _normalize(alias))
        for key, aliases in DOMAIN_ALIASES.items()
        for alias in aliases + [key.replace("_", " ")]
        if f" {_normalize(alias)} " in text
    ]
    # La frase más larga gana: «seguros de salud» es seguros, no salud (que está contenida en ella).
    hits = [(k, a) for k, a in hits if not any(a != b and a in b and k != kb for kb, b in hits)]
    matched = {k for k, _ in hits}
    if len(matched) == 1:
        return next(iter(matched)), []
    return None, sorted(matched)


def get_domain_entry(domain: str) -> dict[str, Any]:
    """Entrada del dominio (acepta alias, ver `resolve_domain`), o una genérica si no está catalogado."""
    key, _ = resolve_domain(domain)
    return DOMAIN_KNOWLEDGE_BASE[key] if key else _DEFAULT_ENTRY


def is_known_domain(domain: str) -> bool:
    return resolve_domain(domain)[0] is not None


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
    if entry["antipatterns"]:
        lines += ["Antipatrones Y* vs Y:", *(f"- {a['issue']}" for a in entry["antipatterns"])]
    return "\n".join(lines)
