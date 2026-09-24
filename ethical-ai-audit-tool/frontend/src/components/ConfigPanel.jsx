import { useEffect, useState } from "react";

/**
 * MultiSelect — grupo de checkboxes que emula un selector múltiple simple,
 * usado para los campos de configuración que aceptan varias columnas a la
 * vez (columnas proxy, columnas de features, columnas con PII, cuasi-
 * identificadores). Se prefiere sobre un <select multiple> nativo por
 * usabilidad: es más claro visualmente cuáles columnas están marcadas.
 *
 * Props:
 * - options: la lista completa de columnas del dataset disponibles para
 *   elegir (viene de ConfigPanel, que a su vez la recibe de App.jsx).
 * - value: el subconjunto de `options` actualmente seleccionado, como
 *   arreglo de strings — se mantiene como arreglo en el estado del
 *   formulario (no como string) para poder hacer `.includes()`/`.filter()`
 *   cómodamente mientras el usuario interactúa; la conversión a string
 *   (para los campos que el backend espera como CSV, como
 *   proxy_feature_columns) ocurre recién al construir el payload final en
 *   App.handleAuditSubmit, no aquí.
 * - onChange: callback que recibe el nuevo arreglo completo tras marcar o
 *   desmarcar una opción.
 */
function MultiSelect({ options, value, onChange }) {
  // Alterna la pertenencia de `opt` en el arreglo `value`: si ya estaba
  // seleccionada la quita, si no estaba la agrega al final.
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

// Forma "vacía" del formulario de configuración de la auditoría: define
// todos los campos que el backend espera dentro de `dataset_metadata` al
// llamar a runAudit, con valores neutros. Se usa como base tanto cuando no
// hay ningún default disponible (dataset propio, sin config previa) como
// cuando sí lo hay (dataset demo), para garantizar que el objeto `form`
// siempre tenga TODAS las claves esperadas por el backend, nunca solo un
// subconjunto — evita enviar `undefined` en campos que el usuario no llegó
// a tocar.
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

/**
 * ConfigPanel — formulario de mapeo de columnas que traduce el dataset
 * "crudo" (solo nombres de columnas y sus valores únicos) al vocabulario
 * ético/estadístico que el motor de auditoría del backend necesita:
 * atributo sensible, columna de resultado, resultado favorable, columnas
 * objetivo/predicción para métricas de equidad, grupos privilegiado/no
 * privilegiado, columnas proxy, columnas de features, columnas con PII,
 * cuasi-identificadores, y metadatos de procedencia del dataset (fuente,
 * fecha de recolección, responsable, consentimiento informado).
 *
 * En el flujo chat-first, este panel aparece embebido en el hilo de chat
 * inmediatamente después de que el asistente resume el diagnóstico de
 * calidad, y es el paso previo obligatorio para poder ejecutar la
 * auditoría ética (runAudit).
 *
 * Props:
 * - columns: nombres de columnas del dataset cargado; alimenta todos los
 *   <select> de columnas y los MultiSelect.
 * - columnUniqueValues: mapa columna -> valores únicos observados en esa
 *   columna; se usa para poblar los selects que dependen de VALORES de una
 *   columna ya elegida (resultado favorable depende de outcome_column;
 *   grupo privilegiado/no privilegiado dependen de sensitive_attribute).
 * - defaultsFromConfig: metadata de configuración por defecto que devuelve
 *   el backend (GET /api/config/defaults); solo tiene sentido aplicarla
 *   cuando el dataset activo es el de demo (ver `isDemo`), porque son
 *   defaults calculados para ESE dataset específico y no para uno arbitrario
 *   subido por el usuario.
 * - isDemo: indica si el dataset activo es el de ejemplo; controla si se
 *   usan los defaults del backend o si se cae a una heurística genérica
 *   (elegir la primera columna disponible) para no dejar los selects vacíos.
 * - onSubmit: callback invocado con el objeto `form` completo al enviar el
 *   formulario; App.handleAuditSubmit se encarga de transformar
 *   proxy_feature_columns a CSV y de llamar a runAudit.
 * - submitting: deshabilita el botón de envío y cambia su texto mientras la
 *   auditoría está corriendo en el backend, para evitar envíos duplicados.
 * - error: mensaje de error de la última ejecución de auditoría fallida
 *   (viene de App.jsx), mostrado inline sobre el formulario.
 * - open / onToggleOpen: controlan si el cuerpo del formulario está
 *   expandido o colapsado; el panel se muestra colapsado por defecto tras
 *   completar una auditoría (ver App.handleAuditSubmit) para no ocupar
 *   espacio una vez que ya cumplió su propósito.
 */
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

  // Recalcula los valores iniciales del formulario cada vez que cambian las
  // columnas disponibles, los defaults del backend, o si el dataset es o no
  // el de demo. Esto es necesario porque el mismo ConfigPanel se reutiliza
  // para datasets distintos a lo largo de la sesión (subir uno nuevo,
  // cambiar a demo, etc.) y el formulario debe re-inicializarse en cada
  // caso en vez de arrastrar selección de un dataset anterior.
  useEffect(() => {
    const base = emptyDefaults();
    if (isDemo && defaultsFromConfig && defaultsFromConfig.dataset_metadata) {
      // Caso dataset de ejemplo: el backend ya conoce el mapeo "correcto"
      // de columnas para este dataset específico, así que se copian todas
      // las claves presentes en dataset_metadata sobre la base vacía
      // (dejando en su valor neutro cualquier clave que el backend no
      // hubiera incluido).
      const dm = defaultsFromConfig.dataset_metadata;
      Object.keys(base).forEach((key) => {
        if (dm[key] !== undefined) base[key] = dm[key];
      });
      // El backend entrega proxy_feature_columns como string separado por
      // comas (mismo formato que se vuelve a generar al enviar el
      // formulario, ver App.handleAuditSubmit), pero el estado local del
      // formulario y el componente MultiSelect trabajan con arreglos — se
      // convierte aquí una sola vez al cargar los defaults.
      if (typeof base.proxy_feature_columns === "string") {
        base.proxy_feature_columns = base.proxy_feature_columns
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean);
      }
    } else if (columns.length > 0) {
      // Caso dataset propio del usuario (o demo sin defaults disponibles):
      // no hay forma de saber de antemano cuál columna es la "correcta"
      // para cada campo, así que se preselecciona la primera columna del
      // dataset en todos los selects de columna única. Esto es solo un
      // punto de partida razonable (evita selects vacíos o en un estado
      // "sin selección"); el usuario debe revisar y ajustar manualmente
      // antes de ejecutar la auditoría.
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

  // Setter genérico de un campo del formulario por clave.
  const set = (key, val) => setForm((f) => ({ ...f, [key]: val }));

  // Valores únicos disponibles para "resultado favorable" (dependen de la
  // columna de outcome elegida) y para "grupo privilegiado/no privilegiado"
  // (dependen del atributo sensible elegido). Si la columna todavía no
  // tiene valores únicos conocidos (columnUniqueValues no la incluye), se
  // cae a un arreglo vacío en vez de fallar, dejando esos selects sin
  // opciones hasta que el usuario elija una columna válida.
  const sensitiveValues =
    (columnUniqueValues && columnUniqueValues[form.sensitive_attribute]) || [];
  const outcomeValues =
    (columnUniqueValues && columnUniqueValues[form.outcome_column]) || [];

  // Defensa contra defaults "huérfanos": si el valor actualmente guardado en
  // el formulario para un campo (p.ej. un default del backend, o un valor
  // de una sesión previa) ya no aparece entre las opciones reales
  // disponibles (columnas del dataset actual, o valores únicos de la
  // columna elegida), se usa la primera opción disponible como fallback en
  // vez de dejar el <select> apuntando a un <option> inexistente (lo que
  // React renderizaría como si nada estuviera seleccionado). Nótese que
  // esto es solo para lo que se MUESTRA en el <select>; no reescribe
  // `form` en sí, así que si el usuario nunca toca ese campo, el valor
  // "huérfano" original seguiría siendo el que se envía en el submit.
  const safeValue = (val, options) =>
    options.includes(val) ? val : options[0] || "";

  // Envía el formulario de configuración: previene el submit nativo del
  // <form> (que recargaría la página) y delega el objeto `form` completo a
  // App.handleAuditSubmit vía onSubmit.
  const handleSubmit = (e) => {
    e.preventDefault();
    onSubmit(form);
  };

  return (
    <div className="config-panel card">
      {/* type="button" es importante: sin esto, dentro de un <form> este
          botón de "acordeón" para expandir/colapsar el panel sería tratado
          como botón de submit por defecto y dispararía el envío del
          formulario al hacer clic solo para abrir/cerrar la sección. */}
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
