import React from "react";
import { pct } from "../ui.jsx";

const KIND_ORDER = ["numérica", "categórica", "binaria", "texto", "identificador"];

// Análisis rápido y descriptivo del archivo cargado. No evalúa sesgo ni privacidad.
export default function ProfileCard({ profile, title = "Resumen del dataset" }) {
  if (!profile) return null;
  const kinds = KIND_ORDER.filter((k) => profile.column_kinds[k]);
  const withMissing = profile.columns.filter((c) => c.missing > 0).sort((a, b) => b.missing_share - a.missing_share).slice(0, 5);
  return (
    <section className="card stack">
      <div>
        <h2 style={{ fontSize: 17 }}>{title}</h2>
        <p className="muted small">{profile.note}</p>
      </div>

      <div className="row" style={{ gap: 8 }}>
        <span className="mono">{profile.rows.toLocaleString("es-CO")} filas</span>
        <span className="mono">{profile.n_columns} columnas</span>
        <span className="mono" title={profile.duplicate_rows_unavoidable ? "Con estas columnas hay menos combinaciones posibles que filas: repetirse es inevitable." : undefined}>{profile.duplicate_rows} {profile.duplicate_rows_unavoidable ? "repetidas (inevitables)" : "duplicadas"}</span>
      </div>

      <div>
        <div className="eyebrow" style={{ marginBottom: 6 }}>Tipos de columna</div>
        <div className="row" style={{ gap: 8 }}>
          {kinds.map((k) => <span key={k} className="tag green">{profile.column_kinds[k]} {k}{profile.column_kinds[k] > 1 && k !== "binaria" ? "s" : ""}</span>)}
        </div>
      </div>

      <div>
        <div className="eyebrow" style={{ marginBottom: 6 }}>Observaciones</div>
        <ul style={{ margin: 0, paddingLeft: 18, display: "flex", flexDirection: "column", gap: 6 }}>
          {profile.observations.map((o, i) => <li key={i} className="small">{o}</li>)}
        </ul>
      </div>

      {withMissing.length > 0 && (
        <div>
          <div className="eyebrow" style={{ marginBottom: 6 }}>Valores ausentes</div>
          {withMissing.map((c) => (
            <div key={c.name} className="bar-row" style={{ marginBottom: 6 }}>
              <div className="bar-name" title={c.name} style={{ width: 120 }}>{c.name}</div>
              <div className="bar-track" style={{ height: 14 }}><div className="bar-fill" style={{ width: `${c.missing_share * 100}%` }} /></div>
              <div className="bar-val small" style={{ width: 56 }}>{pct(c.missing_share)}</div>
            </div>
          ))}
        </div>
      )}

      {profile.protected_by_name.length > 0 && (
        <div>
          <div className="eyebrow" style={{ marginBottom: 6 }}>Columnas que parecen atributos protegidos (por su nombre)</div>
          {profile.protected_by_name.map((h) => (
            <div key={h.column} className="small" style={{ marginBottom: 6 }}>
              <strong>{h.column}</strong>: {h.groups.slice(0, 6).map((g) => `${g.group} (${g.n.toLocaleString("es-CO")})`).join(", ")}
            </div>
          ))}
          <p className="muted small">Es solo una pista por el nombre; tú decides cuál es el atributo protegido.</p>
        </div>
      )}

      {profile.candidate_outcomes.length > 0 && (
        <div>
          <div className="eyebrow" style={{ marginBottom: 6 }}>Columnas con dos valores (posibles resultados)</div>
          {profile.candidate_outcomes.map((o) => (
            <div key={o.column} className="small" style={{ marginBottom: 4 }}>
              <strong>{o.column}</strong>: {o.values.map((v) => `${v.value} ${pct(v.share)}`).join(" · ")}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
