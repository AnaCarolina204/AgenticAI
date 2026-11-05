export const FIELD_LABELS = {
  application_domain: "Uso del modelo (dominio)",
  intended_objective: "Lo que se quiere decidir (Y*)",
  target_column: "Columna registrada (Y)",
  target_description: "Qué representa Y y cómo se generó",
  sensitive_attribute: "Atributo protegido",
  favorable_outcome: "Valor favorable de Y",
  ground_truth_column: "Resultado real posterior (opcional)",
  ground_truth_positive: "Valor positivo del resultado real",
  reference_group: "Grupo de referencia (opcional)",
  legitimate_factors: "Factores legítimos",
  quasi_identifiers: "Cuasi-identificadores",
  necessary_columns: "Columnas que el modelo necesita (opcional)",
  proxy_feature_columns: "Columnas que podrían ser proxy",
  organizational_values: "Valores de la organización",
  data_origin: "De dónde salen los datos y cómo se recogieron",
  known_limitations: "Limitaciones o sesgos de los datos que ya se conocen",
  dataset_creator: "Quién creó el dataset",
  dataset_funder: "Quién lo financió",
  dataset_source_reference: "Dónde está documentado (enlace, documento o «no sé»)",
  dataset_original_purpose: "Para qué se creó el dataset",
  creator_track_record: "Antecedentes documentados de quien lo creó (sanciones, sentencias, auditorías previas) con su referencia",
  cleaning_applied: "Limpieza aplicada al dataset antes de entregarlo",
  collection_period: "Período en que se recogieron los datos",
  collection_consent: "Consentimiento de las personas cuyos datos se recogieron",
  collection_ethics_review: "Revisión ética de la recolección (comité u otra)",
  dataset_prior_uses: "Para qué se ha usado ya este dataset",
  dataset_unsuitable_uses: "Para qué NO debería usarse",
  accountable_party: "Quién responde por los datos y las decisiones del modelo",
  human_oversight: "Supervisión humana prevista",
  policies: "Políticas internas aplicables (separadas por comas)",
  audit_scope: "Esta auditoría es",
  k_threshold: "Umbral de k-anonimato (opcional)",
  privacy_sensitive_attribute: "Atributo sensible de privacidad (opcional)",
  l_threshold: "Umbral ℓ de diversidad (opcional)",
  generalization_bins: "Rangos para agrupar columnas numéricas (opcional)",
  art10_5_conditions: "Condiciones del art. 10(5) del Reglamento de IA que declaras cumplidas",
};

// Condiciones del art. 10(5) (tratamiento de categorías especiales de datos para detectar sesgos), resumidas.
export const ART10_5 = {
  a: "a) no bastan otros datos (sintéticos o anonimizados)",
  b: "b) limitaciones técnicas y seguridad, incluida la seudonimización",
  c: "c) controles de acceso documentados",
  d: "d) no se transmiten a terceros",
  e: "e) se eliminan al corregir el sesgo",
  f: "f) se registran las razones por las que era necesario",
};

export const DIM_XAI = "Explicabilidad de la IA (XAI)";
export const DIM_GOV = "Gobernanza y gestión de riesgos de IA";

export const MODULE_STATUS = {
  completa: "Completa", incompleta: "Incompleta", registrado: "Registrado", declarado: "Declarado", falta: "Falta", no_evaluable: "No evaluable",
};

export const REQUIRED = ["application_domain", "intended_objective", "target_column", "target_description"];

export const BIAS_LABELS = {
  HISTORICAL: "Sesgo histórico",
  SELECTION: "Sesgo de selección",
  FRAMING: "Sesgo de encuadre",
};

export const BIAS_CHECKS = {
  HISTORICAL: { title: "Disparidad entre grupos", agent: "DISPARITY_AGENT" },
  SELECTION: { title: "Patrón de valores faltantes", agent: "MISSINGNESS_AGENT" },
  FRAMING: { title: "Disparidad de errores (Y frente al resultado real)", agent: "ERROR_DISPARITY_AGENT" },
};

export const AGENT_TITLES = {
  DISPARITY_AGENT: "Disparidad entre grupos",
  CONDITIONAL_DISPARITY_AGENT: "Disparidad condicionada por factores legítimos",
  MISSINGNESS_AGENT: "Patrón de valores faltantes",
  ERROR_DISPARITY_AGENT: "Disparidad de errores entre grupos",
  REIDENTIFICATION_AGENT: "Riesgo de reidentificación",
  MINIMIZATION_AGENT: "Minimización de datos",
  EXPLAINABILITY_AGENT: "Explicabilidad: documentación y trazabilidad",
  GOVERNANCE_RISK_AGENT: "Gobernanza y gestión de riesgos",
  MITIGATION_AGENT: "Mitigación de sesgos: reponderación",
  QI_SENSITIVITY_AGENT: "Privacidad: sensibilidad a los cuasi-identificadores",
  L_DIVERSITY_AGENT: "Privacidad: diversidad-l (inferencia de un atributo sensible)",
  ANONYMIZATION_SIMULATION_AGENT: "Privacidad: simulación de anonimización",
};

export const PRIVACY_MODULE_AGENTS = ["QI_SENSITIVITY_AGENT", "L_DIVERSITY_AGENT", "ANONYMIZATION_SIMULATION_AGENT"];

export const STATUS = {
  SUPPORTED: { label: "Respaldado", tone: "solid" },
  NOT_SUPPORTED: { label: "No respaldado", tone: "outline" },
  INCONCLUSIVE: { label: "No concluyente", tone: "dashed" },
};

export const RISK_LABELS = { HIGH: "Alta", LIMITED: "Limitada", MINIMAL: "Mínima", UNACCEPTABLE: "Inaceptable" };

export const SCOPE_LABELS = {
  IN_SCOPE: "Dentro de cobertura",
  OUT_OF_SCOPE: "Fuera de cobertura (el uso no está en el Anexo III)",
};

export const PROVENANCE_LABELS = {
  leida: { label: "Fuente leída", tone: "green" },
  convencion: { label: "Convención, no prueba", tone: "ochre" },
  criterio_autor: { label: "Criterio del autor", tone: "dashed" },
  no_leida: { label: "Referencia sin leer", tone: "dashed" },
};

export const DIM_PRIVACY = "Privacidad diferencial y anonimización";

export const DICTAMEN = {
  REPROBADO: { label: "Reprobado", tone: "dashed" },
  INCOMPLETO_CON_ALERTAS: { label: "Incompleto, con alertas", tone: "dashed" },
  APROBADO: { label: "Aprobado", tone: "solid" },
};
