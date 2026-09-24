import { useEffect, useState } from "react";

function MultiSelect({ options, value, onChange }) {
  const toggle = (opt) => {
    if (value.includes(opt)) onChange(value.filter((v) => v !== opt));
    else onChange([...value, opt]);
  };
  return (
    <div className="multiselect">
      {options.map((opt) => (
        <label key={opt} className="multiselect-option">
          <input
            type="checkbox"
            checked={value.includes(opt)}
            onChange={() => toggle(opt)}
          />
          {opt}
        </label>
      ))}
    </div>
  );
}

const emptyDefaults = () => ({
  sensitive_attribute: "",
  outcome_column: "",
  favorable_outcome: "",
  target_column: "",
  true_outcome_column: "",
  predicted_outcome_column: "",
  privileged_group: "",
  unprivileged_group: "",
  proxy_feature_columns: [],
  feature_columns: [],
  pii_text_columns: [],
  quasi_identifiers: [],
  data_source: "",
  collection_date: "",
  dataset_owner: "",
  informed_consent: false,
});

export default function ConfigPanel({
  columns,
  columnUniqueValues,
  defaultsFromConfig,
  isDemo,
  onSubmit,
  submitting,
  error,
  open,
  onToggleOpen,
}) {
  const [form, setForm] = useState(emptyDefaults());

  useEffect(() => {
    const base = emptyDefaults();
    if (isDemo && defaultsFromConfig && defaultsFromConfig.dataset_metadata) {
      const dm = defaultsFromConfig.dataset_metadata;
      Object.keys(base).forEach((key) => {
        if (dm[key] !== undefined) base[key] = dm[key];
      });
      if (typeof base.proxy_feature_columns === "string") {
        base.proxy_feature_columns = base.proxy_feature_columns
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean);
      }
    } else if (columns.length > 0) {
      base.sensitive_attribute = columns[0];
      base.outcome_column = columns[0];
      base.target_column = columns[0];
      base.true_outcome_column = columns[0];
      base.predicted_outcome_column = columns[0];
    }
    // Never crash if a default isn't among the actual columns: leave as-is,
    // selects will just render an "unmatched" state via value below.
    setForm(base);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [columns, defaultsFromConfig, isDemo]);

  const set = (key, val) => setForm((f) => ({ ...f, [key]: val }));

  const sensitiveValues =
    (columnUniqueValues && columnUniqueValues[form.sensitive_attribute]) || [];
  const outcomeValues =
    (columnUniqueValues && columnUniqueValues[form.outcome_column]) || [];

  const safeValue = (val, options) =>
    options.includes(val) ? val : options[0] || "";

  const handleSubmit = (e) => {
    e.preventDefault();
    onSubmit(form);
  };

  return (
    <div className="config-panel card">
      <button className="config-panel-header" onClick={onToggleOpen} type="button">
        <span>Configuración de la auditoría</span>
        <span>{open ? "▲" : "▼"}</span>
      </button>
      {open && (
        <form className="config-panel-body" onSubmit={handleSubmit}>
          <div className="config-grid">
            <label>
              Atributo sensible
              <select
                value={safeValue(form.sensitive_attribute, columns)}
                onChange={(e) => set("sensitive_attribute", e.target.value)}
              >
                {columns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Columna de resultado (outcome)
              <select
                value={safeValue(form.outcome_column, columns)}
                onChange={(e) => set("outcome_column", e.target.value)}
              >
                {columns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Resultado favorable
              <select
                value={safeValue(form.favorable_outcome, outcomeValues)}
                onChange={(e) => set("favorable_outcome", e.target.value)}
              >
                {outcomeValues.map((v) => (
                  <option key={String(v)} value={v}>
                    {String(v)}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Columna objetivo (target)
              <select
                value={safeValue(form.target_column, columns)}
                onChange={(e) => set("target_column", e.target.value)}
              >
                {columns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Resultado verdadero
              <select
                value={safeValue(form.true_outcome_column, columns)}
                onChange={(e) => set("true_outcome_column", e.target.value)}
              >
                {columns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Resultado predicho
              <select
                value={safeValue(form.predicted_outcome_column, columns)}
                onChange={(e) => set("predicted_outcome_column", e.target.value)}
              >
                {columns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Grupo privilegiado
              <select
                value={safeValue(form.privileged_group, sensitiveValues)}
                onChange={(e) => set("privileged_group", e.target.value)}
              >
                {sensitiveValues.map((v) => (
                  <option key={String(v)} value={v}>
                    {String(v)}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Grupo no privilegiado
              <select
                value={safeValue(form.unprivileged_group, sensitiveValues)}
                onChange={(e) => set("unprivileged_group", e.target.value)}
              >
                {sensitiveValues.map((v) => (
                  <option key={String(v)} value={v}>
                    {String(v)}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="config-multiselects">
            <div>
              <h4>Columnas proxy (posibles proxies de atributos sensibles)</h4>
              <MultiSelect
                options={columns}
                value={form.proxy_feature_columns}
                onChange={(v) => set("proxy_feature_columns", v)}
              />
            </div>
            <div>
              <h4>Columnas de features (usadas por el modelo)</h4>
              <MultiSelect
                options={columns}
                value={form.feature_columns}
                onChange={(v) => set("feature_columns", v)}
              />
            </div>
            <div>
              <h4>Columnas de texto con PII</h4>
              <MultiSelect
                options={columns}
                value={form.pii_text_columns}
                onChange={(v) => set("pii_text_columns", v)}
              />
            </div>
            <div>
              <h4>Cuasi-identificadores</h4>
              <MultiSelect
                options={columns}
                value={form.quasi_identifiers}
                onChange={(v) => set("quasi_identifiers", v)}
              />
            </div>
          </div>

          <div className="config-grid">
            <label>
              Fuente de datos
              <input
                type="text"
                value={form.data_source}
                onChange={(e) => set("data_source", e.target.value)}
              />
            </label>
            <label>
              Fecha de recolección
              <input
                type="text"
                placeholder="YYYY-MM-DD"
                value={form.collection_date}
                onChange={(e) => set("collection_date", e.target.value)}
              />
            </label>
            <label>
              Responsable del dataset
              <input
                type="text"
                value={form.dataset_owner}
                onChange={(e) => set("dataset_owner", e.target.value)}
              />
            </label>
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={form.informed_consent}
                onChange={(e) => set("informed_consent", e.target.checked)}
              />
              Consentimiento informado obtenido
            </label>
          </div>

          {error && <p className="inline-error">{error}</p>}

          <button className="btn-pill" type="submit" disabled={submitting}>
            {submitting ? "Ejecutando auditoría…" : "Ejecutar auditoría"}
          </button>
        </form>
      )}
    </div>
  );
}
