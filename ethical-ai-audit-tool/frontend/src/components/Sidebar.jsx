import RiskBadge from "./RiskBadge";

/**
 * Sidebar — panel lateral fijo de navegación de la app.
 *
 * Renderiza tres bloques:
 *   1. La marca/logo de la herramienta ("Verdata").
 *   2. El botón "+ Nueva auditoría", que reinicia el flujo chat-first desde
 *      cero (limpia dataset, mensajes y configuración en App.jsx) sin perder
 *      el historial de sesiones ya guardadas.
 *   3. La lista de "Auditorías recientes": snapshots de sesiones anteriores
 *      dentro de esta misma sesión de navegador (no persisten a backend/DB),
 *      que permiten volver a ver una auditoría ya corrida sin tener que
 *      resubir el dataset ni repetir la conversación.
 *   4. Una lista estática de "Fuentes conectadas" (PostgreSQL, Google
 *      Sheets, Snowflake) marcadas como "próximamente": es contenido
 *      puramente decorativo/roadmap, deshabilitado, para comunicar hacia
 *      dónde va el producto sin implementar la funcionalidad aún.
 *
 * Props:
 * - sessions: arreglo de snapshots de auditoría (ver App.saveSessionSnapshot)
 *   que ya contienen todo lo necesario para repintar la UI (dataset, informe
 *   final y mensajes de chat) sin volver a llamar al backend.
 * - activeSessionId: id de la sesión actualmente mostrada en pantalla, para
 *   resaltar visualmente cuál está seleccionada en la lista.
 * - onSelectSession: callback que recibe el id de la sesión clickeada y le
 *   pide a App.jsx que restaure ese snapshot como estado activo.
 * - onNewAudit: callback que le pide a App.jsx que vuelva al estado inicial
 *   vacío para empezar una auditoría distinta.
 */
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
                  {/* El badge de riesgo solo se muestra si la auditoría ya
                      terminó de correr (s.riskLevel no es null); una sesión
                      donde el usuario solo llegó a subir el dataset pero no
                      ejecutó la auditoría no tiene nivel de riesgo aún. */}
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
