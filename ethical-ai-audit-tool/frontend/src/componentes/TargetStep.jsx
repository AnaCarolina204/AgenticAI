import React, { useState } from "react";
import { api } from "../servicios/api.js";
import { PROVENANCE_LABELS } from "../etiquetas.js";

const FIT = { directa: { label: "Registra lo mismo", cls: "solid" }, aproximada: { label: "Es un sustituto", cls: "dashed" } };

// Paso 1: la persona dice QUÉ quiere predecir (un concepto) y el sistema propone qué columnas podrían registrarlo.
export default function TargetStep({ session, overview, onChosen }) {
  const [objective, setObjective] = useState(session.declarations.intended_objective || "");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [manual, setManual] = useState("");
  const chosen = session.declarations.target_column;
  const columns = overview?.columns?.map((c) => c.name) || [];

  const search = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      setResult(await api.proposeTargets(session.id, objective));
    } catch (e) {
      setError(e.message);
    }
    setBusy(false);
  };

  const choose = async (column) => {
    setError("");
    try {
      await api.declare(session.id, "target_column", column);
      await api.declare(session.id, "intended_objective", objective);
      await onChosen();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <section className="card stack">
      <div>
        <h2 style={{ fontSize: 17 }}>1. ¿Qué quieres predecir?</h2>
        <p className="muted small">Dilo con tus palabras, sin nombrar columnas. El sistema propone cuáles podrían registrarlo; tú decides.</p>
      </div>

      <form className="stack" onSubmit={search} style={{ gap: 10 }}>
        <label htmlFor="objective" style={{ position: "absolute", left: -9999 }}>Lo que quieres predecir o decidir</label>
        <textarea id="objective" className="input" value={objective} onChange={(e) => setObjective(e.target.value)} placeholder="Ej.: saber si un cliente va a pagar su préstamo" />
        <button type="submit" className="btn primary" disabled={busy || objective.trim().length < 6}>{busy ? "Buscando…" : "Buscar columnas candidatas"}</button>
      </form>

      {chosen && <div className="notice" style={{ background: "var(--green-soft)", borderColor: "#6f8f6a", color: "var(--green-dark)" }}>Y declarada: <strong>{chosen}</strong></div>}
      {error && <div className="error" role="alert">{error}</div>}

      {result && (
        <div className="stack">
          {result.note && <div className="notice">{result.note}</div>}

          {result.none_fits && result.status === "modelo" && (
            <div className="notice">
              <strong>Ninguna columna parece registrar tu objetivo directamente.</strong> {result.none_fits_reason}
              <div className="small" style={{ marginTop: 4 }}>Si usas una de todos modos, estarás trabajando con un sustituto de lo que quieres predecir.</div>
            </div>
          )}

          {result.candidates.map((c) => (
            <article key={c.column} className="card stack" style={{ background: "var(--ground)", padding: "14px 16px", gap: 8 }}>
              <div className="row between">
                <span className="mono">{c.column}</span>
                {c.fit && <span className={`chip ${FIT[c.fit].cls}`}>{FIT[c.fit].label}</span>}
              </div>
              <p className="small">{c.reason}</p>
              {c.objective_quote && <p className="small muted">Tu frase: «{c.objective_quote}»</p>}
              {c.gap_note && <p className="small"><strong>Brecha (razonamiento del modelo):</strong> {c.gap_note}</p>}
              {c.facts_used?.length > 0 && <p className="small muted">Datos de la columna: {c.facts_used.join(" · ")}</p>}
              {c.unverified_numbers?.length > 0 && <p className="small" style={{ color: "#6a2a1c" }}>Cifras sin verificar en el razonamiento: {c.unverified_numbers.join(", ")}</p>}
              <button type="button" className="btn ghost" onClick={() => choose(c.column)}>Usar «{c.column}» como Y</button>
            </article>
          ))}

          <div className="field">
            <label htmlFor="manual-target">¿Ninguna sirve? Elige otra columna</label>
            <div className="row" style={{ flexWrap: "nowrap" }}>
              <select id="manual-target" className="input" value={manual} onChange={(e) => setManual(e.target.value)}>
                <option value="">— elegir —</option>
                {columns.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
              <button type="button" className="btn quiet" disabled={!manual} onClick={() => choose(manual)}>Usar</button>
            </div>
          </div>

          {result.citations?.length > 0 && (
            <div className="stack" style={{ gap: 8 }}>
              <div className="eyebrow">Marco que respalda mirar esta brecha</div>
              {result.citations.map((c) => (
                <div key={c.chunk_id} className="small">
                  <strong>{c.standard}</strong> · {c.clause} <span className="tag ochre">{c.is_norm_text ? "texto de norma" : "no es norma"}</span>
                  <div className="muted">{c.supports}</div>
                  <div className="muted" style={{ fontStyle: "italic" }}>«{c.excerpt}»</div>
                </div>
              ))}
            </div>
          )}
          {result.status === "modelo" && result.citations?.length === 0 && <p className="small muted">Esta propuesta no trae cita normativa válida: es una sugerencia del modelo verificada solo contra tu frase y los datos.</p>}

          {result.dropped?.length > 0 && (
            <details>
              <summary className="small muted">Descartadas por la verificación ({result.dropped.length})</summary>
              <ul className="small muted">{result.dropped.map((d, i) => <li key={i}><span className="mono">{d.column}</span>: {d.why}</li>)}</ul>
            </details>
          )}

          <details>
            <summary className="small muted">¿De dónde sale esto?</summary>
            <ul className="small" style={{ paddingLeft: 18 }}>
              {result.provenance.map((p) => (
                <li key={p.element}>{p.element}: {p.source} <span className={`tag ${PROVENANCE_LABELS[p.status]?.tone || "dashed"}`}>{PROVENANCE_LABELS[p.status]?.label || p.status}</span></li>
              ))}
            </ul>
          </details>
        </div>
      )}
    </section>
  );
}
