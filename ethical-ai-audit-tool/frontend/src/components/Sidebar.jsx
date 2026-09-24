import RiskBadge from "./RiskBadge";

export default function Sidebar({ sessions, activeSessionId, onSelectSession, onNewAudit }) {
  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <span className="sidebar-brand-icon">⚖️</span>
        <span className="sidebar-brand-name">Verdata</span>
      </div>

      <button className="btn-pill btn-new-audit" onClick={onNewAudit}>
        + Nueva auditoría
      </button>

      <div className="sidebar-section">
        <h3 className="sidebar-section-title">Auditorías recientes</h3>
        {sessions.length === 0 && (
          <p className="sidebar-empty">Aún no hay auditorías en esta sesión.</p>
        )}
        <ul className="session-list">
          {sessions.map((s) => (
            <li key={s.id}>
              <button
                className={
                  "session-item" + (s.id === activeSessionId ? " session-item--active" : "")
                }
                onClick={() => onSelectSession(s.id)}
              >
                <div className="session-item-top">
                  <span className="session-item-name">{s.filename}</span>
                  {s.riskLevel && <RiskBadge level={s.riskLevel} size="sm" />}
                </div>
                <span className="session-item-time">{s.timeLabel}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>

      <div className="sidebar-section">
        <h3 className="sidebar-section-title">Fuentes conectadas</h3>
        <ul className="source-list">
          {["PostgreSQL", "Google Sheets", "Snowflake"].map((name) => (
            <li key={name} className="source-item source-item--disabled">
              <span>{name}</span>
              <span className="source-tag">(próximamente)</span>
            </li>
          ))}
        </ul>
      </div>
    </aside>
  );
}
