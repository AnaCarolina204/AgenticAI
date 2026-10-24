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
};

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
