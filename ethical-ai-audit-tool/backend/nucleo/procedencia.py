"""Procedencia de cada elemento de cada agente: de qué fuente sale y qué tan respaldado está.

Es un registro honesto, no decorativo: `leida` solo se usa para fuentes cuyo texto se leyó (verbatim) al construir el sistema;
`convencion` marca umbrales que son prácticas aceptadas, no pruebas; `criterio_autor` marca decisiones sin fuente;
`no_leida` marca referencias usadas sin haber leído la fuente original (hay que verificarlas antes de citarlas como respaldo).
"""
from __future__ import annotations

from typing import Any

LEIDA, CONVENCION, CRITERIO, NO_LEIDA = "leida", "convencion", "criterio_autor", "no_leida"

SURESH = "Suresh y Guttag, arXiv:1901.10002 (v5)"
MEHRABI = "Mehrabi et al., arXiv:1908.09635"

PROVENANCE: dict[str, list[dict[str, str]]] = {
    "DISPARITY_AGENT": [
        {"element": "Hipótesis de sesgo histórico", "source": f"{SURESH}, §3.1", "status": LEIDA},
        {"element": "Paridad demográfica (la métrica)", "source": f"{MEHRABI}, Def. 3", "status": LEIDA},
        {"element": "Umbral 0,8 en la razón de tasas", "source": "29 CFR 1607.4(D), regla de los cuatro quintos (leída); Feldman et al., KDD 2015, arXiv:1412.3756, adoptan una generalización de la regla del 80 % de la EEOC para datos de aprendizaje automático y aclaran que el impacto dispar en sí no es ilegal (leída). Es norma de empleo en EE. UU.: extenderla a otros usos es criterio del autor", "status": CONVENCION},
        {"element": "Significancia α = 0,05", "source": "Convención. ASA (Wasserstein y Lazar, 2016), leída: las conclusiones «no deben basarse solo en si un valor p supera un umbral» ni usar reglas mecánicas como p < 0,05; por eso el veredicto exige además la razón de tasas, y se muestran intervalos y tamaños", "status": CONVENCION},
        {"element": "Aproximación chi-cuadrado válida si ≤ 20 % de celdas con frecuencia esperada < 5 y ninguna < 1; si no, prueba exacta o resultado no concluyente", "source": "Kim (2017), Restor Dent Endod 42(2):152-155, leída", "status": LEIDA},
        {"element": "Comparación por pares con α corregido por Bonferroni (α / número de pares)", "source": "Kim (2017), ejemplo de comparación por pares tras un chi-cuadrado global, leída; ASA (2016), principio 4 sobre análisis múltiples", "status": LEIDA},
        {"element": "V de Cramér como tamaño del efecto: V = √(χ²/(n·df*)), referencia 0,10 pequeño, 0,30 mediano, 0,50 grande para df* = 1", "source": "Kim (2017), tabla 2, leída (reproduce las convenciones de Cohen, 1988, que no se leyó)", "status": LEIDA},
        {"element": "Intervalo de Katz para la razón", "source": "Fórmula estándar; fuente original sin leer", "status": NO_LEIDA},
        {"element": "Mínimo de 30 casos por grupo", "source": "Sin fuente", "status": CRITERIO},
    ],
    "CONDITIONAL_DISPARITY_AGENT": [
        {"element": "Paridad estadística condicional («factores legítimos»)", "source": f"{MEHRABI}, Def. 10 (cita a Corbett-Davies et al., 2017)", "status": LEIDA},
        {"element": "Paradoja de Simpson como motivo de condicionar", "source": f"{MEHRABI} (caso Berkeley)", "status": LEIDA},
        {"element": "Corrección de Firth y simulación de Krinsky–Robb", "source": "Referencias originales sin leer", "status": NO_LEIDA},
        {"element": "Mínimo de 10 filas por parámetro y descarte de ajustes casi perfectos", "source": "Sin fuente", "status": CRITERIO},
    ],
    "MISSINGNESS_AGENT": [
        {"element": "Hipótesis de sesgo de selección", "source": f"{SURESH}, §3.2 (representación y muestreo); Lakkaraju et al., KDD 2017 (etiquetas selectivas)", "status": LEIDA},
        {"element": "Tipos de faltantes MCAR / MAR / MNAR", "source": "Rubin (1976), sin leer", "status": NO_LEIDA},
        {"element": "Umbrales: AUC 0,60, razón de tasas 1,25, mínimo 50 casos", "source": "Sin fuente", "status": CRITERIO},
    ],
    "ERROR_DISPARITY_AGENT": [
        {"element": "Hipótesis de sesgo de medición/encuadre (un sustituto medido distinto según el grupo)", "source": f"{SURESH}, §3.3 (caso del proxy «arrest»)", "status": LEIDA},
        {"element": "Igualdad de oportunidades: tasa de verdaderos positivos por grupo", "source": f"{MEHRABI}, Def. 2", "status": LEIDA},
        {"element": "Equalized odds: verdaderos y falsos positivos por grupo", "source": f"{MEHRABI}, Def. 1", "status": LEIDA},
        {"element": "Aviso de etiquetas selectivas (resultado real solo observado tras la decisión favorable)", "source": "Lakkaraju et al., KDD 2017", "status": LEIDA},
        {"element": "Con prevalencias distintas entre grupos, un clasificador con igual valor predictivo no puede tener tasas de error iguales (FPR = p/(1−p) · (1−PPV)/PPV · (1−FNR))", "source": "Chouldechova (2017), arXiv:1610.07524, ec. 2.4 (leída; verificada con COMPAS)", "status": LEIDA},
        {"element": "Diferencia de prevalencias ≥ 0,05 entre grupos como señal para mostrar el aviso anterior", "source": "Sin fuente", "status": CRITERIO},
        {"element": "Umbral 0,8 aplicado a las tasas de error", "source": "Extensión de la regla de los cuatro quintos (29 CFR 1607.4(D)) a TPR y FPR; las definiciones piden igualdad, no umbral", "status": CRITERIO},
        {"element": "Significancia α = 0,05 y mínimo de 30 casos por clase y grupo", "source": "α por uso habitual; el mínimo sin fuente", "status": CONVENCION},
        {"element": "Diferencia de faltantes del resultado real ≥ 20 puntos entre decisiones como señal de etiquetas selectivas", "source": "Sin fuente", "status": CRITERIO},
    ],
    "MINIMIZATION_AGENT": [
        {"element": "Criterio de minimización: solo los datos necesarios para un objetivo específico y legítimo; un dato no esencial no se recoge ni se guarda", "source": "Hoyos (2025), dimensión «Privacidad diferencial y anonimización», criterio «Minimización de datos» (leída; trabajo de grado, no norma)", "status": LEIDA},
        {"element": "La minimización de datos y la protección de datos desde el diseño y por defecto se aplican cuando se tratan datos personales", "source": "Reglamento de IA de la UE, considerando 69 (leída)", "status": LEIDA},
        {"element": "El atributo protegido y el resultado real se conservan por necesidad de la auditoría", "source": "Reglamento de IA de la UE, art. 10 (tratamiento excepcional de categorías especiales «en la medida en que sea estrictamente necesario» para detectar y corregir sesgos) (leída)", "status": LEIDA},
        {"element": "Qué columnas necesita el modelo", "source": "Lo declara la persona auditora; el sistema no lo decide", "status": CRITERIO},
        {"element": "Indicios de dato personal: identificador directo por nombre de columna o por la forma de los valores (correo, teléfono móvil colombiano, documento con puntos, IP); cuasi-identificador solo si se declaró", "source": "Sin fuente (lista de nombres del autor)", "status": CRITERIO},
        {"element": "Columnas constantes o idénticas a otra como redundancia", "source": "Hecho observable en los datos, sin umbral", "status": CONVENCION},
    ],
    "EXPLAINABILITY_AGENT": [
        {"element": "Transparencia y auditabilidad como criterios de la dimensión de explicabilidad", "source": "Hoyos (2025), dimensión «Explicabilidad de la IA (XAI)» (leída)", "status": LEIDA},
        {"element": "Secciones de documentación del dataset (diez: motivación, composición, recolección, limitaciones, creador, financiación, fuente, consentimiento, revisión ética y usos no recomendados)", "source": "Gebru et al., Datasheets for Datasets (leído en sesiones anteriores); que sean estas diez las exigidas es selección del autor", "status": CRITERIO},
        {"element": "Cinco de esas secciones (motivación, composición, origen y recolección, limitaciones y fuente) tienen respaldo en lo que el Reglamento pide documentar sobre los datos", "source": "Reglamento (UE) 2024/1689, art. 10(2)(b), (d) y (h), y anexo IV, apartado 2, letra d) (leídos en datos/normas/normativas/texto_limpio/ReglamentoIAUE.md). Es un requisito de los sistemas de IA de alto riesgo, usado aquí como criterio de qué documentar; creador, financiación, consentimiento, revisión ética y usos no recomendados no tienen norma leída que los exija a los datos de entrenamiento", "status": LEIDA},
        {"element": "Registro de la auditoría: huella del dataset, versión del código, parámetros y umbrales", "source": "Hoyos (2025): «registros detallados de los datos de entrada, las salidas, los parámetros del modelo y las versiones» (leída); Reglamento de IA, art. 12, conservación de registros (apartado inicial leído)", "status": LEIDA},
        {"element": "Confianza del usuario y explicabilidad propia no se evalúan sin un modelo entrenado", "source": "Hoyos (2025): LIME, SHAP e InterpretML explican modelos ya entrenados (leída)", "status": LEIDA},
    ],
    "GOVERNANCE_RISK_AGENT": [
        {"element": "Criterios: rendición de cuentas, cumplimiento normativo, gestión de riesgos éticos, gestión de políticas y auditoría de IA", "source": "Hoyos (2025), dimensión «Gobernanza y gestión de riesgos de IA» (leída)", "status": LEIDA},
        {"element": "Condiciones a) a f) del tratamiento de categorías especiales de datos para detectar sesgos", "source": "Reglamento de IA de la UE, art. 10, apartado 5 (leído completo)", "status": LEIDA},
        {"element": "Prácticas de gobernanza de datos (letras a a h) y evidencia presente de cada una en la auditoría", "source": "Reglamento (UE) 2024/1689, art. 10(2), letras a) a h) (leído en datos/normas/normativas/texto_limpio/ReglamentoIAUE.md, con cita textual). Es un requisito de sistemas de IA de alto riesgo, usado aquí como criterio. Qué evidencia cuenta para cada letra es criterio del autor", "status": LEIDA},
        {"element": "Registro de riesgos a partir de los hallazgos", "source": "Hoyos (2025), gestión de riesgos éticos (leída); el formato del registro es criterio del autor", "status": CRITERIO},
        {"element": "Qué roles y políticas se piden declarar", "source": "Sin fuente: tomado de la descripción de Hoyos, selección del autor", "status": CRITERIO},
    ],
    "MITIGATION_AGENT": [
        {"element": "La técnica: reponderar los registros por (grupo, resultado) antes de entrenar, una técnica de pre-procesamiento", "source": "Bellamy et al., AI Fairness 360, arXiv:1810.01943, §8.2 (leída): «Reweighing (Kamiran & Calders, 2012) generates weights for the training examples in each (group, label) combination differently to ensure fairness before classification»; Hoyos (2025), «ajustar los datos de entrenamiento mediante técnicas de re-muestreo o ponderación para que los resultados de la IA no dependan de esos atributos protegidos» (leída)", "status": LEIDA},
        {"element": "Peso w(g, y) = n_g · n_y / (N · n_gy), que hace independientes el grupo y el resultado", "source": "Kamiran y Calders (2012), artículo original SIN LEER: la fórmula es la definición de independencia estadística (frecuencia esperada entre observada) y una prueba comprueba que las tasas ponderadas quedan iguales; no se cita el artículo como respaldo de ella", "status": NO_LEIDA},
        {"element": "Tamaño efectivo de muestra (Σw)² / Σw²", "source": "Fórmula estándar de muestreo por encuestas (atribuida a Kish, 1965); fuente sin leer", "status": NO_LEIDA},
        {"element": "Cuándo se propone: la misma brecha, el mismo umbral 0,8 y los mismos grupos que el agente de disparidad", "source": "Ver DISPARITY_AGENT: el umbral es una convención", "status": CONVENCION},
        {"element": "Quedan fuera la mitigación durante el entrenamiento y la posterior a él", "source": "Bellamy et al. (2018), §8.2 (leída): las tres familias; las otras dos necesitan un modelo entrenado", "status": LEIDA},
    ],
    "QI_SENSITIVITY_AGENT": [
        {"element": "Por qué importa: el k depende de qué columnas se consideran cuasi-identificadores, y «subir k reduciendo los cuasi-identificadores» es un error frecuente", "source": "Grupo del Artículo 29, Opinion 05/2014 (WP216), §3.2.1.2 (leída en parte)", "status": LEIDA},
        {"element": "El método: recalcular k sin cada cuasi-identificador declarado, de a uno", "source": "Diseño de la autora, motivado por lo anterior; sin fuente propia", "status": CRITERIO},
        {"element": "Umbral k (el mismo del verificador de reidentificación; declarable)", "source": "Ver REIDENTIFICATION_AGENT: NIST SP 800-188 y El Emam y Dankar (2008), leídas; el valor 5 es una convención", "status": CONVENCION},
        {"element": "No estima la unicidad en la población", "source": "Dankar et al. (2012), BMC Med Inform Decis Mak 12:66 (leída en parte): no hay un estimador que funcione en todas las condiciones", "status": LEIDA},
    ],
    "L_DIVERSITY_AGENT": [
        {"element": "Ataque de homogeneidad: un grupo k-anónimo donde todos comparten el valor sensible lo revela sin identificar a nadie", "source": "Machanavajjhala et al., ACM TKDD 1(1), 2007, §1.1 y observación 1 (leída en parte)", "status": LEIDA},
        {"element": "Principio de ℓ-diversidad: al menos ℓ ≥ 2 valores sensibles «bien representados» por grupo", "source": "Machanavajjhala et al. (2007), principio 2 (leída en parte)", "status": LEIDA},
        {"element": "ℓ efectiva por entropía, exp(H) ≥ ℓ", "source": "Machanavajjhala et al. (2007), definición 4.1 (leída en parte; atribuida a Ohrn y Ohno-Machado, 1999)", "status": LEIDA},
        {"element": "El k-anonimato no previene la inferencia; la ℓ-diversidad exige al menos ℓ valores distintos por clase y sigue expuesta si los valores son desiguales", "source": "Grupo del Artículo 29, WP216 (2014), §3.2.1 y §3.2.2 (leída en parte)", "status": LEIDA},
        {"element": "ℓ = 2 por defecto; un ℓ mayor lo declara quien custodia los datos", "source": "Machanavajjhala et al. (2007) fija ℓ ≥ 2 en el principio y no recomienda un valor mayor; usar 2 por defecto es decisión de la autora", "status": CRITERIO},
        {"element": "El veredicto usa las clases de dos o más registros con menos de ℓ valores distintos; la entropía solo se informa", "source": "Criterio de la autora: contar valores distintos es necesario pero no suficiente (Machanavajjhala et al., 2007); con entropía como veredicto casi todo grupo con tasas desiguales fallaría", "status": CRITERIO},
        {"element": "Atributo sensible continuo (numérico con más de 20 valores distintos) no se evalúa", "source": "Machanavajjhala et al. (2007), conclusiones (leída en parte): los atributos sensibles continuos quedan como trabajo futuro; el corte de 20 valores es criterio de la autora", "status": CRITERIO},
    ],
    "ANONYMIZATION_SIMULATION_AGENT": [
        {"element": "Las dos operaciones: generalización (reemplazar un valor por otro menos específico pero coherente) y supresión (no publicar un valor)", "source": "Sweeney (2002), «Achieving k-anonymity privacy protection using generalization and suppression», IJUFKS 10(5):571–588 (leída en parte); NIST SP 800-188 (leída)", "status": LEIDA},
        {"element": "Requisito de k-anonimato de una tabla generalizada, con k ≥ 2", "source": "Sweeney (2002), definición 3 (leída en parte)", "status": LEIDA},
        {"element": "Escoger la vía de menor pérdida entre los escenarios", "source": "Adaptación de la autora de la generalización mínima (definiciones 4 y 6 de Sweeney, 2002): sin jerarquías, la pérdida se mide como registros suprimidos", "status": CRITERIO},
        {"element": "Rangos de igual ancho, 5 por defecto, solo en columnas numéricas con más valores distintos que rangos", "source": "Sin fuente: Sweeney (2002) usa una jerarquía de generalización por atributo, que aquí no existe", "status": CRITERIO},
        {"element": "No se calcula la métrica de precisión Prec", "source": "Sweeney (2002), definición 5 (leída en parte): requiere una jerarquía por atributo", "status": LEIDA},
        {"element": "Advertencia: suprimir clases pequeñas puede quitar desproporcionadamente a los grupos pequeños", "source": "Sin fuente: advertencia de la autora", "status": CRITERIO},
    ],
    "REIDENTIFICATION_AGENT": [
        {"element": "Con datos personales, documentar el proceso de recogida, el origen y la finalidad original de la recogida", "source": "Reglamento (UE) 2024/1689, art. 10(2)(b): «los procesos de recogida de datos y el origen de los datos y, en el caso de los datos personales, la finalidad original de la recogida de datos»; considerando 67: transparencia sobre el fin original de la recopilación (leída en datos/normas/normativas/texto_limpio/ReglamentoIAUE.md). Es un requisito de sistemas de alto riesgo; aquí se usa como criterio de lo que debe estar declarado", "status": LEIDA},
        {"element": "Consentimiento y revisión ética de la recolección: se muestran, sin alerta", "source": "El Reglamento no los exige para datos de entrenamiento (su consentimiento informado, art. 61, es el de pruebas en condiciones reales). La pregunta viene de Gebru et al. (2021), sin leer", "status": NO_LEIDA},
        {"element": "Contradicción entre la limpieza declarada y los identificadores presentes, detectada por palabras del texto", "source": "El art. 10(2)(c) del Reglamento (leído) incluye entre las prácticas «las operaciones de tratamiento oportunas para la preparación de los datos, como […] la depuración»; el contraste por palabras clave es criterio del autor", "status": CRITERIO},
        {"element": "k-anonimato y riesgo de reidentificación", "source": "Sweeney (2002), sin leer", "status": NO_LEIDA},
        {"element": "Definición de k-anonimato, clases de equivalencia, l-diversidad y t-closeness", "source": "NIST SP 800-188 (2023), sección de modelos formales de privacidad (leída)", "status": LEIDA},
        {"element": "Umbral k ≥ 5 (riesgo máximo de reidentificación 1/k = 0,2 en el escenario del fiscal)", "source": "El Emam y Dankar, JAMIA 15(5), 2008: «a minimum k value of 3 is often suggested, a common recommendation in practice is to ensure that there are at least five similar observations (k = 5)» y es poco común usar k > 5 (leída). Aplica al escenario del fiscal; el escenario del periodista requiere otro cálculo que el sistema no hace", "status": CONVENCION},
        {"element": "k declarable: el umbral se puede declarar (entero ≥ 2); sin declaración rige k = 5", "source": "NIST SP 800-188 y El Emam y Dankar (2008), arriba (leídas): el custodio de los datos fija el umbral. El mínimo de 2 es criterio del autor (k = 1 no exige nada)", "status": LEIDA},
        {"element": "El umbral de riesgo lo fija quien custodia los datos, de forma conservadora", "source": "NIST SP 800-188: «Determine the re-identification risk threshold»; elegir «the most conservative threshold possible that achieves the utility goals» (leída); El Emam y Dankar: el custodio elige k según el riesgo que tolera", "status": LEIDA},
        {"element": "Regla del umbral en tablas de frecuencias (cinco o tres casos por celda)", "source": "Glosario de OECD citado en NIST SP 800-188 (leída): «some agencies require at least five respondents in a cell, others require three»", "status": CONVENCION},
        {"element": "Lista de identificadores directos por nombre de columna, excepciones (tipo, conteo, verificado…) y formas de contenido", "source": "Sin fuente", "status": CRITERIO},
    ],
}


def provenance_for(agent: str) -> list[dict[str, Any]]:
    return [dict(item) for item in PROVENANCE.get(agent, [])]
