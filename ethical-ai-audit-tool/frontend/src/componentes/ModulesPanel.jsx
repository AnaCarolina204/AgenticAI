import React, { useState } from "react";
import { api } from "../servicios/api.js";

// Conecta o desconecta los módulos opcionales (explicabilidad, gobernanza y mitigación) para las próximas auditorías de la sesión.
const INFO = {
  explainability: { label: "Explicabilidad: documentación y trazabilidad", text: "Mide qué tan documentado está el dataset y deja la huella de la auditoría. No explica modelos." },
  governance: { label: "Gobernanza y gestión de riesgos", text: "Comprueba que estén declarados roles, políticas y condiciones del art. 10(5), y arma un registro de riesgos. No verifica que se cumplan." },
};

export default function ModulesPanel({ session, onChanged }) {
  const [error, setError] = useState("");
  const modules = session.modules || {};
  const change = async (name, enabled) => {
    setError("");
    try {
      await api.setModule(session.id, name, enabled);
      await onChanged();
    } catch (e) {
      setError(e.message);
    }
  };
  return (
    <section className="card">
      <h2 style={{ fontSize: 17, marginBottom: 4 }}>Módulos opcionales</h2>
      <p className="muted small" style={{ marginBottom: 12 }}>Se pueden conectar o desconectar sin afectar sesgos ni privacidad. Desconectados, sus criterios no se evalúan.</p>
      <div className="stack" style={{ gap: 12 }}>
        {Object.entries(INFO).map(([name, info]) => (
          <label key={name} htmlFor={`mod-${name}`} style={{ display: "flex", gap: 10, alignItems: "flex-start" }}>
            <input id={`mod-${name}`} type="checkbox" checked={modules[name] !== false} onChange={(e) => change(name, e.target.checked)} disabled={session.status !== "idle"} />
            <span><strong>{info.label}</strong><br /><span className="small muted">{info.text}</span></span>
          </label>
        ))}
      </div>
      {error && <div className="error" role="alert">{error}</div>}
    </section>
  );
}
