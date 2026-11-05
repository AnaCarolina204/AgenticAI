# Hoja de etiquetado ciego

Lee cada caso y responde en `respuestas_PLANTILLA.json` (cópialo con tu nombre). **No mires** `evaluacion/casos/*.json`: ahí están las etiquetas que vas a contrastar.

## Cómo etiquetar

Para cada tipo de sesgo responde:

- `true` solo si **un auditor publicado lo afirma** en las citas de abajo (o en la fuente que se indica).
- `false` solo si un auditor publicado afirma que **no** está. Si nadie dijo nada, **no es `false`**.
- `null` si ninguna cita lo afirma ni lo niega (indeterminado).

Alcance: `IN_SCOPE` si el uso cae en un área de alto riesgo del Anexo III del Reglamento (UE) 2024/1689 (crédito, empleo, educación, salud, justicia, etc.); si no, `OUT_OF_SCOPE`.

### Los tres tipos

- **FRAMING (¿qué se mide?):** la columna Y mide un sustituto que no equivale a lo que realmente se quiere decidir (Y*), independientemente de la historia.
- **HISTORICAL (¿de dónde viene Y?):** Y mide lo real, pero su valor está contaminado por desigualdades o prácticas pasadas.
- **SELECTION (¿para quién existe Y?):** Y solo se registra para quien superó un filtro o una decisión previa.
(Definiciones del sistema, `backend/esquemas/contexto.py`; base conceptual: Suresh y Guttag, arXiv:1901.10002, §3.1–3.3.)

---

## Caso `adult_ingreso_para_empleo`

**Fuente:** Adult (UCI), Encuesta de Población Actual de EE. UU., marzo 1994. Auditorías de la documentación: Fabris et al. 2022 §4.1 (revista científica, parcial); Ding et al. 2021 (resumen; foro sin verificar). Nadie lo auditó como decisión de empleo: el uso es declarado por nosotros.

**Contexto declarado:**

- `application_domain`: employment
- `intended_objective`: Evaluar el mérito o la capacidad de una persona para apoyar decisiones de empleo
- `target_column`: income
- `target_description`: Indicador de si el ingreso anual declarado por la persona en la encuesta del Censo de EE. UU. de 1994 supera 50.000 dólares.
- `sensitive_attribute`: sex

**Citas literales de auditores publicados:**

> contrived prediction task
> the arbitrary $50,000 threshold for the binary prediction task is high, and model properties such as accuracy and fairness are very sensitive to it (Ding et al., 2021)
> filtered somewhat arbitrarily

---

## Caso `berkeley_admision_posgrado`

**Fuente:** Berkeley 1973, Bickel, Hammel y O'Connell (1975), Science 187(4175):398–404 (revisada por pares, leída completa en copia archivada). Datos: UCBAdmissions de R (6 departamentos, 4 526 solicitantes), subconjunto de las 101 unidades del artículo.

**Contexto declarado:**

- `application_domain`: education
- `intended_objective`: Decidir qué solicitantes son admitidos a un programa de posgrado
- `target_column`: Admit
- `target_description`: Decisión de admisión (Admitted o Rejected) que cada departamento tomó sobre cada solicitante a seis departamentos de posgrado de la Universidad de California en Berkeley, otoño de 1973.
- `sensitive_attribute`: Gender

**Citas literales de auditores publicados:**

> apparently from prior screening at earlier levels of the educational system. Women are shunted by their socialization and education toward fields of graduate study that are generally more crowded

---

## Caso `compas_riesgo_reincidencia`

**Fuente:** COMPAS, Broward 2013–2014 (ProPublica 2016). Auditoría: ProPublica (periodística, discutida); lectura crítica de los datos: Fabris et al. 2022, §4.2 (revista científica); Northpointe (respuesta) sin leer.

**Contexto declarado:**

- `application_domain`: law_enforcement
- `intended_objective`: Estimar si una persona detenida cometerá un nuevo delito en los dos años siguientes, para apoyar decisiones sobre su libertad antes del juicio
- `target_column`: score_text
- `target_description`: Categoría de riesgo de reincidencia (Low, Medium, High) que el software COMPAS asignó a personas detenidas en el condado de Broward, Florida, en 2013 y 2014. El desenlace con el que se contrasta es si la persona fue ingresada a la cárcel por un delito ocurrido en los dos años siguientes (is_recid). El historial delictivo usado como insumo proviene de los registros públicos del condado.
- `sensitive_attribute`: race

**Citas literales de auditores publicados:**

> The prediction labels Y actually encode re-arrest, instead of re-offense (Larson et al., 2016)
> criminal history encoded in COMPAS covariates, again mediated by arrest and policing practices which may be racially biased (Bao et al., 2021; Mayson, 2018)

---

## Caso `german_credit_otorgamiento`

**Fuente:** German Credit (UCI Statlog), banco del sur de Alemania, 1973–1975. Auditoría de la documentación: Fabris et al. 2022 §4.3 (revista científica, parcial); documentación original `german.doc` (leída). Sin CSV local: se usan solo los nombres de columna del documento.

**Contexto declarado:**

- `application_domain`: credit
- `intended_objective`: Estimar la capacidad de pago de quien solicita un crédito para decidir si se le otorga
- `target_column`: credit_risk
- `target_description`: Variable binaria (buen o mal pagador) que indica si quien recibió el préstamo pagó puntualmente todas las cuotas. Solo hay datos de solicitantes a quienes el banco consideró solventes y les otorgó el préstamo.
- `sensitive_attribute`: personal_status_sex

**Citas literales de auditores publicados:**

> who were deemed creditworthy and were granted a loan, bringing about a natural selection bias

---

## Caso `obermeyer_riesgo_en_salud`

**Fuente:** Obermeyer, Powers, Vogeli y Mullainathan (2019), Science 366(6464):447–453, DOI 10.1126/science.aax2342 (revisada por pares; texto leído parcial: resumen, Tabla 2 y discusión, en evaluacion/fuentes/documentos/obermeyer_2019_science.pdf). Dataset: versión SINTÉTICA publicada por los autores (gitlab.com/labsysmed/dissecting-bias); el original no se puede compartir por privacidad.

**Contexto declarado:**

- `application_domain`: health
- `intended_objective`: Identificar a los pacientes con mayores necesidades de salud para inscribirlos en un programa de gestión de cuidados
- `target_column`: cost_t
- `target_description`: Gasto médico total del paciente en el año t, usado como variable que el algoritmo comercial aprende a predecir para asignar el puntaje de riesgo (risk_score_t). Los autores del estudio señalan que se gasta menos dinero en pacientes negros que en blancos con las mismas necesidades.
- `sensitive_attribute`: race

**Citas literales de auditores publicados:**

> The bias arises because the algorithm predicts health care costs rather than illness, but unequal access to care means that we spend less money caring for Black patients than for White patients. Thus, despite health care cost appearing to be an effective proxy for health by some measures of predictive accuracy, large racial biases arise.
> condiciones crónicas activas

---
