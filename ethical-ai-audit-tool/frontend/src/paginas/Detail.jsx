import React, { useState } from "react";
import { AGENT_TITLES, BIAS_LABELS, PROVENANCE_LABELS } from "../etiquetas.js";
import { StatusChip } from "../componentes/ui.jsx";

const compact = (value) => (value !== null && typeof value === "object" ? JSON.stringify(value) : String(value));

export default function Detail({ report, agent, onBack }) {
  const [copied, setCopied] = useState(false);
  const finding = report.findings.find((f) => f.agent === agent);
  if (!finding) {
    return (
      <main className="page" style={{ maxWidth: 1100 }}>
        <button type="button" className="link" onClick={onBack}>← Volver al informe</button>
        <p>No hay hallazgo de ese agente.</p>
      </main>
    );
  }

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(finding, null, 2));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };
  const scalars = Object.entries(finding.measurements).filter(([, v]) => v !== null);

  return (
    <main className="page" style={{ maxWidth: 1100 }}>
      <button type="button" className="link" onClick={onBack}>← Volver al informe</button>

      <section className="row between">
        <div>
          <div className="eyebrow">{finding.agent}{finding.bias_type ? ` · ${BIAS_LABELS[finding.bias_type] || finding.bias_type}` : ""}</div>
          <h1 style={{ fontSize: 32, marginTop: 4 }}>{AGENT_TITLES[finding.agent] || finding.agent}</h1>
        </div>
        <StatusChip status={finding.status} />
      </section>

      <section className="card stack">
        <h2 style={{ fontSize: 20 }}>Lectura</h2>
        <p>{finding.summary}</p>
        {finding.reason && <p className="small muted">Motivo: {finding.reason}</p>}
        {finding.context_suspected !== null && finding.context_suspected !== undefined && (
          <p className="small muted">La Capa 1 {finding.context_suspected ? "sí" : "no"} sospechaba este sesgo.</p>
        )}
      </section>

      <section className="card stack">
        <h2 style={{ fontSize: 20 }}>Qué se midió</h2>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Medición</th><th>Valor</th></tr></thead>
            <tbody>
              {scalars.map(([key, value]) => (
                <tr key={key}><td className="mono" style={{ background: "none" }}>{key}</td><td style={{ overflowWrap: "anywhere" }}>{compact(value)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        {Object.keys(finding.thresholds).length > 0 && (
          <>
            <h3 style={{ fontSize: 16 }}>Umbrales usados</h3>
            <div className="row" style={{ gap: 8 }}>
              {Object.entries(finding.thresholds).map(([k, v]) => <span key={k} className="mono">{k}: {compact(v)}</span>)}
            </div>
          </>
        )}
      </section>

      <section className="card stack">
        <h2 style={{ fontSize: 20 }}>De dónde sale cada elemento</h2>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Elemento</th><th>Fuente</th><th>Qué respalda</th></tr></thead>
            <tbody>
              {finding.provenance.map((p) => {
                const label = PROVENANCE_LABELS[p.status] || { label: p.status, tone: "dashed" };
                return (
                  <tr key={p.element}>
                    <td>{p.element}</td>
                    <td>{p.source}</td>
                    <td><span className={`tag ${label.tone}`}>{label.label}</span></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="small muted">«Referencia sin leer» significa que la fuente se usó sin haber leído su texto original: debe verificarse antes de citarla como respaldo.</p>
      </section>

      <section className="card stack">
        <h2 style={{ fontSize: 20 }}>Qué NO demuestra</h2>
        <ul style={{ margin: 0, paddingLeft: 20, display: "flex", flexDirection: "column", gap: 6 }}>
          {finding.limits.map((limit, i) => <li key={i}>{limit}</li>)}
        </ul>
      </section>

      <section className="todo row between" style={{ background: "var(--green-soft)", borderStyle: "solid", borderColor: "#c5d6b9" }}>
        <div className="small"><strong>Reproducible:</strong> cálculo determinista, sin modelo de lenguaje.{finding.measurements.computed_with ? ` Métricas con ${finding.measurements.computed_with}.` : ""}</div>
        <button type="button" className="btn ghost" onClick={copy}>{copied ? "Copiado" : "Copiar datos del hallazgo (JSON)"}</button>
      </section>
    </main>
  );
}
