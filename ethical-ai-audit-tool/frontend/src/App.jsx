import React, { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./servicios/api.js";
import { Logo } from "./componentes/ui.jsx";
import Start from "./paginas/Start.jsx";
import Conversation from "./paginas/Conversation.jsx";
import Report from "./paginas/Report.jsx";
import Detail from "./paginas/Detail.jsx";

const POLL_MS = 700;

export default function App() {
  const [session, setSession] = useState(null);
  const [overview, setOverview] = useState(null);
  const [profile, setProfile] = useState(null);
  const [view, setView] = useState("start");
  const [detail, setDetail] = useState(null);
  const auditRequested = useRef(false);

  const refresh = useCallback(async (id) => {
    const snapshot = await api.getSession(id);
    setSession(snapshot);
    return snapshot;
  }, []);

  // Mientras el asistente piensa, espera una confirmación o corre la auditoría, se consulta el estado.
  useEffect(() => {
    if (!session || session.status === "idle") return undefined;
    const timer = setInterval(() => refresh(session.id).catch(() => {}), POLL_MS);
    return () => clearInterval(timer);
  }, [session?.id, session?.status, refresh]);

  // Al terminar la auditoría que pidió la persona se pasa al informe, aunque haya terminado antes de la primera consulta.
  useEffect(() => {
    if (auditRequested.current && session?.status === "idle" && session.report) {
      auditRequested.current = false;
      setView("report");
    }
  }, [session?.status, session?.report]);

  const startAudit = async () => {
    auditRequested.current = true;
    try {
      await api.audit(session.id);
      await refresh(session.id);
    } catch (e) {
      auditRequested.current = false;
      throw e;
    }
  };

  const open = async (name) => {
    const created = await api.createSession(name);
    const { overview: ov, profile: pf, ...snapshot } = created;
    setOverview(ov);
    setProfile(pf);
    setSession(snapshot);
    setView("conversation");
  };

  const goHome = () => {
    setSession(null);
    setOverview(null);
    setView("start");
  };

  const steps = [
    { id: "conversation", n: 1, label: "Declarar", enabled: !!session },
    { id: "report", n: 2, label: "Informe", enabled: !!session?.report },
  ];
  const stepView = view === "detail" ? "report" : view;

  return (
    <>
      <header className="topbar">
        <button type="button" className="brand" onClick={goHome} aria-label="Volver al inicio">
          <Logo /> Auditoría ética de datos
        </button>
        <nav className="steps" aria-label="Pasos">
          {steps.map((step) => (
            <button
              key={step.id}
              type="button"
              className={`step ${stepView === step.id ? "active" : ""}`}
              disabled={!step.enabled}
              aria-current={stepView === step.id ? "step" : undefined}
              onClick={() => setView(step.id)}
            >
              <span>{step.n}</span> {step.label}
            </button>
          ))}
        </nav>
      </header>

      {view === "start" && <Start onOpen={open} />}
      {view === "conversation" && session && (
        <Conversation session={session} overview={overview} profile={profile} refresh={() => refresh(session.id)} onAudit={startAudit} />
      )}
      {view === "report" && session?.report && (
        <Report
          session={session}
          onDetail={(agent) => {
            setDetail(agent);
            setView("detail");
          }}
          onBack={() => setView("conversation")}
          onRerun={() => startAudit().catch(() => setView("conversation"))}
        />
      )}
      {view === "detail" && session?.report && <Detail report={session.report} agent={detail} onBack={() => setView("report")} />}
    </>
  );
}
