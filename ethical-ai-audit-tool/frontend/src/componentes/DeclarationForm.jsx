import React, { useEffect, useState } from "react";
import { api } from "../servicios/api.js";
import { ART10_5, FIELD_LABELS } from "../etiquetas.js";

// Orden de guardado: Y primero, porque el valor favorable y el atributo protegido se validan contra ella.
const ORDER = [
  "target_column", "application_domain", "intended_objective", "target_description",
  "sensitive_attribute", "reference_group", "favorable_outcome", "ground_truth_column", "ground_truth_positive", "legitimate_factors", "quasi_identifiers", "k_threshold", "privacy_sensitive_attribute", "l_threshold", "generalization_bins", "necessary_columns",
  "data_origin", "known_limitations", "dataset_creator", "dataset_funder", "dataset_source_reference", "dataset_original_purpose", "creator_track_record", "collection_period", "collection_consent", "collection_ethics_review", "dataset_prior_uses", "dataset_unsuitable_uses", "accountable_party", "human_oversight", "policies", "audit_scope", "art10_5_conditions",
];

const initial = (declarations) => ({
  application_domain: declarations.application_domain || "",
  intended_objective: declarations.intended_objective || "",
  target_column: declarations.target_column || "",
  target_description: declarations.target_description || "",
  sensitive_attribute: declarations.sensitive_attribute || "",
  reference_group: declarations.reference_group || "",
  favorable_outcome: declarations.favorable_outcome || "",
  ground_truth_column: declarations.ground_truth_column || "",
  ground_truth_positive: declarations.ground_truth_positive || "",
  legitimate_factors: declarations.legitimate_factors || [],
  quasi_identifiers: declarations.quasi_identifiers || [],
  k_threshold: declarations.k_threshold == null ? "" : String(declarations.k_threshold),
  privacy_sensitive_attribute: declarations.privacy_sensitive_attribute || "",
  l_threshold: declarations.l_threshold == null ? "" : String(declarations.l_threshold),
  generalization_bins: declarations.generalization_bins == null ? "" : String(declarations.generalization_bins),
  necessary_columns: declarations.necessary_columns || [],
  data_origin: declarations.data_origin || "",
  known_limitations: declarations.known_limitations || "",
  dataset_creator: declarations.dataset_creator || "",
  dataset_funder: declarations.dataset_funder || "",
  dataset_source_reference: declarations.dataset_source_reference || "",
  dataset_original_purpose: declarations.dataset_original_purpose || "",
  creator_track_record: declarations.creator_track_record || "",
  collection_period: declarations.collection_period || "",
  collection_consent: declarations.collection_consent || "",
  collection_ethics_review: declarations.collection_ethics_review || "",
  dataset_prior_uses: declarations.dataset_prior_uses || "",
  dataset_unsuitable_uses: declarations.dataset_unsuitable_uses || "",
  accountable_party: declarations.accountable_party || "",
  human_oversight: declarations.human_oversight || "",
  policies: (declarations.policies || []).join(", "),
  audit_scope: declarations.audit_scope || "",
  art10_5_conditions: declarations.art10_5_conditions || [],
});

export default function DeclarationForm({ session, overview, onSaved }) {
  const [form, setForm] = useState(() => initial(session.declarations));
  const [errors, setErrors] = useState({});
  const [values, setValues] = useState([]);
  const [truthValues, setTruthValues] = useState([]);
  const [groupValues, setGroupValues] = useState([]);
  const [saving, setSaving] = useState(false);
  const columns = overview?.columns?.map((c) => c.name) || [];
  const set = (field, value) => setForm((f) => ({ ...f, [field]: value }));

  // Los valores posibles de Y se consultan al elegir la columna, para que el valor favorable lo escoja la persona.
  useEffect(() => {
    if (!form.target_column) {
      setValues([]);
      return;
    }
    api.column(session.id, form.target_column).then((info) => setValues((info.top_values || []).map((v) => v.value))).catch(() => setValues([]));
  }, [form.target_column, session.id]);

  useEffect(() => {
    if (!form.ground_truth_column) {
      setTruthValues([]);
      return;
    }
    api.column(session.id, form.ground_truth_column).then((info) => setTruthValues((info.top_values || []).map((v) => v.value))).catch(() => setTruthValues([]));
  }, [form.ground_truth_column, session.id]);

  useEffect(() => {
    if (!form.sensitive_attribute) {
      setGroupValues([]);
      return;
    }
    api.column(session.id, form.sensitive_attribute).then((info) => setGroupValues((info.top_values || []).map((v) => v.value))).catch(() => setGroupValues([]));
  }, [form.sensitive_attribute, session.id]);

  const toggle = (field, column) =>
    set(field, form[field].includes(column) ? form[field].filter((c) => c !== column) : [...form[field], column]);

  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    const found = {};
    for (const field of ORDER) {
      const value = form[field];
      const empty = Array.isArray(value) ? value.length === 0 : !String(value).trim();
      if (empty) continue;
      try {
        await api.declare(session.id, field, value);
      } catch (e) {
        found[field] = e.message;
      }
    }
    setErrors(found);
    setSaving(false);
    await onSaved();
  };

  const textField = (field, multiline) => (
    <div className="field">
      <label htmlFor={`f-${field}`}>{FIELD_LABELS[field]}</label>
      {multiline ? (
        <textarea id={`f-${field}`} className="input" value={form[field]} onChange={(e) => set(field, e.target.value)} />
      ) : (
        <input id={`f-${field}`} className="input" value={form[field]} onChange={(e) => set(field, e.target.value)} />
      )}
      {errors[field] && <span className="small" style={{ color: "#6a2a1c" }}>{errors[field]}</span>}
    </div>
  );

  const columnSelect = (field) => (
    <div className="field">
      <label htmlFor={`f-${field}`}>{FIELD_LABELS[field]}</label>
      <select id={`f-${field}`} className="input" value={form[field]} onChange={(e) => set(field, e.target.value)}>
        <option value="">— elegir —</option>
        {columns.map((c) => <option key={c} value={c}>{c}</option>)}
      </select>
      {errors[field] && <span className="small" style={{ color: "#6a2a1c" }}>{errors[field]}</span>}
    </div>
  );

  const columnChecks = (field) => (
    <fieldset className="field">
      <legend>{FIELD_LABELS[field]} (opcional)</legend>
      <div className="checks">
        {columns.map((c) => (
          <label key={c}>
            <input type="checkbox" checked={form[field].includes(c)} onChange={() => toggle(field, c)} /> {c}
          </label>
        ))}
      </div>
      {errors[field] && <span className="small" style={{ color: "#6a2a1c" }}>{errors[field]}</span>}
    </fieldset>
  );

  return (
    <form className="card stack" onSubmit={save}>
      <h2 style={{ fontSize: 17 }}>Formulario de declaración</h2>
      <p className="muted small">Lo que escribes aquí cuenta como declaración tuya. Las columnas se validan contra el CSV.</p>
      {textField("application_domain")}
      {textField("intended_objective", true)}
      {columnSelect("target_column")}
      {textField("target_description", true)}
      {columnSelect("sensitive_attribute")}
      <div className="field">
        <label htmlFor="f-reference_group">{FIELD_LABELS.reference_group}</label>
        <input id="f-reference_group" className="input" list="group-values" value={form.reference_group} onChange={(e) => set("reference_group", e.target.value)} placeholder="Si lo dejas vacío, se compara con el grupo de mayor tasa" />
        <datalist id="group-values">{groupValues.map((v) => <option key={v} value={v} />)}</datalist>
        {errors.reference_group && <span className="small" style={{ color: "#6a2a1c" }}>{errors.reference_group}</span>}
      </div>
      <div className="field">
        <label htmlFor="f-favorable_outcome">{FIELD_LABELS.favorable_outcome}</label>
        <input id="f-favorable_outcome" className="input" list="favorable-values" value={form.favorable_outcome} onChange={(e) => set("favorable_outcome", e.target.value)} />
        <datalist id="favorable-values">{values.map((v) => <option key={v} value={v} />)}</datalist>
        {errors.favorable_outcome && <span className="small" style={{ color: "#6a2a1c" }}>{errors.favorable_outcome}</span>}
      </div>
      <p className="muted small">Si el dataset trae el resultado real posterior a la decisión (p. ej. si la persona pagó), declararlo permite comparar los errores de la decisión entre grupos.</p>
      {columnSelect("ground_truth_column")}
      <div className="field">
        <label htmlFor="f-ground_truth_positive">{FIELD_LABELS.ground_truth_positive}</label>
        <input id="f-ground_truth_positive" className="input" list="truth-values" value={form.ground_truth_positive} onChange={(e) => set("ground_truth_positive", e.target.value)} />
        <datalist id="truth-values">{truthValues.map((v) => <option key={v} value={v} />)}</datalist>
        {errors.ground_truth_positive && <span className="small" style={{ color: "#6a2a1c" }}>{errors.ground_truth_positive}</span>}
      </div>
      {columnChecks("legitimate_factors")}
      {columnChecks("quasi_identifiers")}
      <div className="field">
        <label htmlFor="f-k_threshold">{FIELD_LABELS.k_threshold}</label>
        <input id="f-k_threshold" className="input" inputMode="numeric" placeholder="vacío = 5" value={form.k_threshold} onChange={(e) => set("k_threshold", e.target.value)} />
        <span className="muted small">Lo fija quien custodia los datos (NIST SP 800-188). Si lo dejas vacío se usa k = 5, una convención.</span>
        {errors.k_threshold && <span className="small" style={{ color: "#6a2a1c" }}>{errors.k_threshold}</span>}
      </div>
      <h3 style={{ fontSize: 15, marginTop: 8 }}>Módulos opcionales de privacidad</h3>
      <p className="muted small">Los usan la diversidad-l y la simulación de anonimización. El atributo sensible de privacidad es lo que no debería poder deducirse (no es el atributo protegido de los sesgos); si no lo declaras, ese módulo responde «no concluyente».</p>
      {columnSelect("privacy_sensitive_attribute")}
      <div className="field">
        <label htmlFor="f-l_threshold">{FIELD_LABELS.l_threshold}</label>
        <input id="f-l_threshold" className="input" inputMode="numeric" placeholder="vacío = 2" value={form.l_threshold} onChange={(e) => set("l_threshold", e.target.value)} />
        <span className="muted small">Valores distintos mínimos del atributo sensible en cada grupo. ℓ = 2 es el mínimo del principio de ℓ-diversidad (Machanavajjhala et al., 2007); uno mayor lo decide quien custodia los datos.</span>
        {errors.l_threshold && <span className="small" style={{ color: "#6a2a1c" }}>{errors.l_threshold}</span>}
      </div>
      <div className="field">
        <label htmlFor="f-generalization_bins">{FIELD_LABELS.generalization_bins}</label>
        <input id="f-generalization_bins" className="input" inputMode="numeric" placeholder="vacío = 5" value={form.generalization_bins} onChange={(e) => set("generalization_bins", e.target.value)} />
        <span className="muted small">Solo para la simulación: en cuántos rangos de igual ancho se agrupan las columnas numéricas. Es criterio de la autora, no una norma.</span>
        {errors.generalization_bins && <span className="small" style={{ color: "#6a2a1c" }}>{errors.generalization_bins}</span>}
      </div>
      <p className="muted small">Minimización de datos: marca las columnas que el modelo necesita para su objetivo. Las demás se señalan como datos sin necesidad declarada; el sistema no decide por ti.</p>
      {columnChecks("necessary_columns")}
      <h3 style={{ fontSize: 15, marginTop: 8 }}>Documentación y gobernanza (opcional)</h3>
      <p className="muted small">Las usan los módulos opcionales. Solo se comprueba que existan estas declaraciones, no que sean ciertas ni que se cumplan.</p>
      {textField("data_origin", true)}
      {textField("known_limitations", true)}
      {textField("dataset_creator")}
      {textField("dataset_funder")}
      {textField("dataset_source_reference")}
      {textField("dataset_original_purpose")}
      {textField("creator_track_record", true)}
      {textField("collection_period")}
      {textField("collection_consent")}
      {textField("collection_ethics_review")}
      {textField("dataset_prior_uses")}
      {textField("dataset_unsuitable_uses")}
      {textField("accountable_party")}
      {textField("human_oversight")}
      {textField("policies")}
      <div className="field">
        <label htmlFor="f-audit_scope">{FIELD_LABELS.audit_scope}</label>
        <select id="f-audit_scope" className="input" value={form.audit_scope} onChange={(e) => set("audit_scope", e.target.value)}>
          <option value="">— elegir —</option>
          <option value="interna">interna</option>
          <option value="externa">externa</option>
        </select>
        {errors.audit_scope && <span className="small" style={{ color: "#6a2a1c" }}>{errors.audit_scope}</span>}
      </div>
      <fieldset className="field">
        <legend>{FIELD_LABELS.art10_5_conditions}</legend>
        <div className="checks">
          {Object.entries(ART10_5).map(([letter, text]) => (
            <label key={letter}>
              <input type="checkbox" checked={form.art10_5_conditions.includes(letter)} onChange={() => toggle("art10_5_conditions", letter)} /> {text}
            </label>
          ))}
        </div>
        {errors.art10_5_conditions && <span className="small" style={{ color: "#6a2a1c" }}>{errors.art10_5_conditions}</span>}
      </fieldset>
      <button type="submit" className="btn primary" disabled={saving}>{saving ? "Guardando…" : "Guardar declaraciones"}</button>
    </form>
  );
}
