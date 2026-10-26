import React, { useEffect, useState } from "react";
import { api } from "../servicios/api.js";
import { FIELD_LABELS, AGENT_TITLES } from "../etiquetas.js";

// Plan previo de la auditoría: qué se puede evaluar con lo declarado hasta ahora y qué declaración falta. Se recalcula al cambiar las declaraciones.
const STATUS = {
  lista: { label: "lista", tone: "solid" },
  limitada: { label: "limitada", tone: "dashed" },
  bloqueada: { label: "bloqueada", tone: "pending" },
  desconectada: { label: "desconectada", tone: "pending" },
  depende_del_modelo: { label: "depende del modelo", tone: "dashed" },
};

export default function PlanPanel({ session }) {
  const [plan, setPlan] = useState(null);
  const key = JSON.stringify([session.declarations, session.modules]);
  useEffect(() => {
    api.auditPlan(session.id).then(setPlan).catch(() => setPlan(null));
  }, [session.id, key]);
  if (!plan) return null;
  const label = (f) => FIELD_LABELS[f] || f;
  return (
    <section className="card">
      <h2 style={{ fontSize: 17, marginBottom: 4 }}>Qué se puede evaluar con lo declarado</h2>
      <p className="muted small" style={{ marginBottom: 12 }}>{plan.note}</p>
      <div className="stack" style={{ gap: 10 }}>
        {plan.steps.map((s) => {
          const st = STATUS[s.status] || { label: s.status, tone: "" };
          return (
            <div key={s.agent}>
              <div className="row between">
                <strong>{AGENT_TITLES[s.agent.toUpperCase()] || s.dimension}</strong>
                <span className={`chip ${st.tone}`}>{st.label}</span>
              </div>
              <div className="small muted">{s.does}</div>
              {s.missing_required.length > 0 && <div className="small"><strong>Falta declarar:</strong> {s.missing_required.map(label).join("; ")}. {s.why}</div>}
              {s.missing_required.length === 0 && s.why && <div className="small">{s.why}</div>}
            </div>
          );
        })}
      </div>
    </section>
  );
}
