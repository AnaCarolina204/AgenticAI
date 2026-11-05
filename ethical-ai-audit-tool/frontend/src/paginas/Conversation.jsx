import React, { useEffect, useRef, useState } from "react";
import { api } from "../servicios/api.js";
import { FIELD_LABELS, REQUIRED } from "../etiquetas.js";
import { DeclDot, show } from "../componentes/ui.jsx";
import DeclarationForm from "../componentes/DeclarationForm.jsx";
import FaqPanel from "../componentes/FaqPanel.jsx";
import PlanPanel from "../componentes/PlanPanel.jsx";
import ModulesPanel from "../componentes/ModulesPanel.jsx";
import ReceptionPanel from "../componentes/ReceptionPanel.jsx";
import ProfileCard from "../componentes/ProfileCard.jsx";
import TargetStep from "../componentes/TargetStep.jsx";

const SHOWN_FIELDS = [...REQUIRED, "sensitive_attribute", "reference_group", "favorable_outcome", "ground_truth_column", "ground_truth_positive", "legitimate_factors", "quasi_identifiers", "privacy_sensitive_attribute", "necessary_columns"];

export default function Conversation({ session, overview, profile, refresh, onAudit }) {
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [tab, setTab] = useState(session.chat_enabled ? "decl" : "config");
  const logRef = useRef(null);
  const busy = session.status !== "idle";
  const missing = session.missing_required;
  const fichaPendiente = session.ficha_pendiente || [];
  const doneRequired = REQUIRED.filter((f) => session.declarations[f] !== undefined).length;
  const TABS = [
    ["decl", `Declaraciones ${doneRequired}/${REQUIRED.length}`],
    ["data", fichaPendiente.length ? "Dataset ●" : "Dataset"],
    ["plan", "Plan"],
    ["mods", "Módulos"],
    ["help", "Ayuda"],
    ["config", "Configuración"],
  ];

  useEffect(() => {
    const el = logRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [session.messages.length, session.pending, session.status]);

  const guard = async (action) => {
    setError("");
    try {
      await action();
      await refresh();
    } catch (e) {
      setError(e.message);
    }
  };

  const send = (event) => {
    event.preventDefault();
    const text = draft.trim();
    if (!text || busy) return;
    setDraft("");
    guard(() => api.send(session.id, text));
  };

  return (
    <main className="page conv">
      <div className="layout">
        <aside className="side">
          <div className="tabs" role="tablist" aria-label="Paneles de apoyo">
            {TABS.map(([id, label]) => (
              <button key={id} type="button" role="tab" aria-selected={tab === id} className={`tab ${tab === id ? "active" : ""}`} onClick={() => setTab(id)}>
                {label}
              </button>
            ))}
          </div>

          <div className="tabpane" role="tabpanel">
            {tab === "decl" && (
              <div className="stack">
                {!session.chat_enabled && <TargetStep session={session} overview={overview} onChosen={refresh} />}
                <p className="muted small">Solo cuentan las que tú confirmas o escribes.</p>
                <ul className="decl-list">
                  {SHOWN_FIELDS.map((field) => {
                    const value = session.declarations[field];
                    const required = REQUIRED.includes(field);
                    const state = value !== undefined ? "done" : required ? "missing" : "optional";
                    return (
                      <li key={field} className="decl">
                        <DeclDot state={state} />
                        <div style={{ minWidth: 0 }}>
                          <div className="eyebrow">{FIELD_LABELS[field]}</div>
                          <div style={{ overflowWrap: "anywhere", color: state === "missing" ? "#6b5518" : undefined }}>
                            {value !== undefined ? show(value) : required ? "Falta" : "Opcional: sin declarar"}
                          </div>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}

            {tab === "data" && (
              <div className="stack">
                <div>
                  <strong>{session.dataset}</strong>
                  <div className="muted small">{overview ? `${overview.rows.toLocaleString("es-CO")} filas · ${overview.n_columns} columnas` : ""}</div>
                </div>
                <p className="muted small">El archivo se lee en tu equipo; el modelo de lenguaje no recibe las filas.</p>
                <ReceptionPanel session={session} onLoaded={refresh} />
                <ProfileCard profile={profile} />
              </div>
            )}

            {tab === "plan" && <PlanPanel session={session} />}
            {tab === "mods" && <ModulesPanel session={session} onChanged={refresh} />}
            {tab === "help" && <FaqPanel />}
            {tab === "config" && (
              <div className="stack">
                <div>
                  <strong>Auditoría manual</strong>
                  <p className="muted small">Declara con un formulario en lugar del chat. Úsalo si prefieres escribir tú las respuestas o si el asistente no está disponible.</p>
                </div>
                <DeclarationForm session={session} overview={overview} onSaved={refresh} />
              </div>
            )}
          </div>
        </aside>

        <section className="chat" aria-label="Conversación con el asistente">
          <div className="chat-head">
            <h1 style={{ fontSize: 22 }}>Cuéntame de tu proyecto</h1>
            <p className="muted small">{session.dataset} · Pregunto lo mínimo; nada se declara sin tu confirmación.</p>
          </div>

          <div className="chat-log" aria-live="polite" ref={logRef}>
            {session.messages.map((m, i) => (
              <div key={i} className={`msg ${m.role === "user" ? "user" : ""}`}>
                {m.role !== "user" && <div className="avatar" aria-hidden="true">IA</div>}
                <div className="bubble">{m.text}</div>
              </div>
            ))}

            {session.pending && (
              <div className="msg">
                <div className="avatar" aria-hidden="true">IA</div>
                <div className="proposal" role="group" aria-label="Propuesta de declaración">
                  <div className="eyebrow" style={{ color: "var(--green)", fontWeight: 600 }}>Propuesta de declaración</div>
                  <div style={{ margin: "6px 0 14px", fontWeight: 600, overflowWrap: "anywhere" }}>
                    {FIELD_LABELS[session.pending.field] || session.pending.field}: {show(session.pending.value)}
                  </div>
                  <div className="row">
                    <button type="button" className="btn primary" onClick={() => guard(() => api.confirm(session.id, true))}>Confirmar</button>
                    <button type="button" className="btn ghost" onClick={() => guard(() => api.confirm(session.id, false))}>Corregir</button>
                  </div>
                </div>
              </div>
            )}

            {session.status === "thinking" && !session.pending && <div className="typing">El asistente está pensando…</div>}
            {session.status === "auditing" && <div className="typing">Ejecutando la auditoría… puede tardar unos segundos.</div>}
          </div>

          <div className="chat-foot">
            {error && <div className="error" role="alert">{error}</div>}
            {session.audit_error && <div className="error" role="alert">La auditoría no pudo ejecutarse: {session.audit_error}</div>}
            {session.chat_enabled ? (
              <form className="row" onSubmit={send} style={{ flexWrap: "nowrap" }}>
                <label htmlFor="msg" style={{ position: "absolute", left: -9999 }}>Escribe tu respuesta</label>
                <input id="msg" className="input" value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Escribe tu respuesta…" disabled={busy} autoComplete="off" />
                <button type="submit" className="btn primary" disabled={busy || !draft.trim()}>Enviar</button>
              </form>
            ) : (
              <div className="notice">
                El chat no está disponible porque no hay clave del modelo de lenguaje. Usa Configuración → Auditoría manual en el panel de la izquierda.
              </div>
            )}
            <div className="row between">
              <span className="small" style={{ color: "#6b5518" }}>
                {fichaPendiente.length
                  ? `Sin la ficha completa no se analiza el contexto. Falta (pestaña Dataset): ${fichaPendiente.slice(0, 2).join("; ")}${fichaPendiente.length > 2 ? ` y ${fichaPendiente.length - 2} más` : ""}.`
                  : missing.length ? `Para ejecutar faltan: ${missing.map((f) => FIELD_LABELS[f]).join("; ")}.` : "Ya puedes ejecutar la auditoría."}
              </span>
              <button type="button" className="btn primary" disabled={missing.length > 0 || fichaPendiente.length > 0 || busy} onClick={() => guard(onAudit)}>
                Ejecutar auditoría
              </button>
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}
