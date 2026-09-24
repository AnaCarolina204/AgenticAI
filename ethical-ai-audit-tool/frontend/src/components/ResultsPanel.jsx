import { Fragment, useState } from "react";
import RiskBadge from "./RiskBadge";

/**
 * SummaryTab — pestaña "Resumen" del panel de resultados: muestra un
 * resumen ejecutivo del diagnóstico de calidad de datos (no de la auditoría
 * ética en sí) mediante un puntaje global y cuatro tarjetas (filas,
 * columnas, completitud, duplicados).
 *
 * Prop:
 * - quality: la respuesta cruda de GET/POST /api/quality/:datasetId (ver
 *   api/client.js -> getQuality). Se leen múltiples nombres de campo
 *   alternativos (`quality_score`/`score`, `row_count`/`n_rows`, etc.)
 *   porque el backend ha usado distintas convenciones de nombres entre
 *   versiones/endpoints; en vez de forzar una migración de datos, la UI
 *   tolera ambas formas con `??`.
 */
function SummaryTab({ quality }) {
  if (!quality) return <p className="empty-hint">Carga un dataset para ver el resumen.</p>;
  const score = quality.quality_score ?? quality.score ?? 0;
  const rowCount = quality.row_count ?? quality.n_rows ?? "—";
  const colCount = quality.column_count ?? quality.n_columns ?? "—";
  const completenessFraction = quality.completeness_global ?? quality.completeness ?? null;
  const completeness = completenessFraction !== null ? completenessFraction * 100 : null;
  const dupCount = quality.duplicate_rows ?? quality.duplicate_count ?? 0;
  const dupRate = quality.duplicate_rate ?? null;

  return (
    <div className="summary-tab">
      <div className="score-ring">
        <span className="score-value">{Math.round(score)}</span>
        <span className="score-label">/ 100</span>
      </div>
      <div className="tiles">
        <div className="tile">
          <span className="tile-value">{rowCount}</span>
          <span className="tile-label">Filas</span>
        </div>
        <div className="tile">
          <span className="tile-value">{colCount}</span>
          <span className="tile-label">Columnas</span>
        </div>
        <div className="tile">
          <span className="tile-value">
            {completeness !== null ? `${Math.round(completeness)}%` : "—"}
          </span>
          <span className="tile-label">Completitud</span>
        </div>
        <div className="tile">
          <span className="tile-value">
            {dupCount}
            {dupRate !== null ? ` (${(dupRate * 100).toFixed(1)}%)` : ""}
          </span>
          <span className="tile-label">Duplicados</span>
        </div>
      </div>
    </div>
  );
}

/**
 * ColumnsTab — pestaña "Columnas": tabla + gráfico de barras con el detalle
 * de calidad por columna (tipo de dato, porcentaje de nulos, completitud).
 * Es el nivel de detalle "por columna" que complementa el resumen agregado
 * de SummaryTab.
 *
 * Prop:
 * - columns: arreglo de objetos de diagnóstico por columna (uno por
 *   columna del dataset), tal como los entrega quality.columns /
 *   quality.column_quality desde el backend.
 */
function ColumnsTab({ columns }) {
  if (!columns || columns.length === 0)
    return <p className="empty-hint">Sin datos de columnas.</p>;
  return (
    <div className="columns-tab">
      <table className="data-table">
        <thead>
          <tr>
            <th>Columna</th>
            <th>Tipo</th>
            <th>Nulos</th>
            <th>Completitud</th>
          </tr>
        </thead>
        <tbody>
          {columns.map((c) => {
            const nullsPct = (c.nulls_pct ?? 0) * 100;
            const completenessPct = 100 - nullsPct;
            return (
              <tr key={c.column}>
                <td>{c.column}</td>
                <td>{c.dtype || "—"}</td>
                <td>{nullsPct.toFixed(1)}%</td>
                <td>{completenessPct.toFixed(1)}%</td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <div className="bar-chart">
        {columns.map((c) => {
          const pct = 100 - (c.nulls_pct ?? 0) * 100;
          return (
            <div className="bar-row" key={`bar-${c.column}`}>
              <span className="bar-label">{c.column}</span>
              <div className="bar-track">
                <div className="bar-fill" style={{ width: `${pct}%` }} />
              </div>
              <span className="bar-pct">{Math.round(pct)}%</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// Deriva una severidad de CALIDAD DE DATOS (LOW/MEDIUM/HIGH/CRITICAL) para
// una columna a partir de su porcentaje de nulos y su cantidad de outliers
// (sumando los detectados por IQR y por z-score). Esta es una clasificación
// puramente del lado del frontend, calculada solo para poder pintar un
// RiskBadge en la pestaña de Hallazgos de calidad de datos — es un concepto
// DISTINTO del "nivel de riesgo" que calcula el motor ético del backend
// (equidad/privacidad/accountability/transparencia) y que se muestra en
// AuditTab; ambos comparten la misma paleta de colores (vía RiskBadge) solo
// por consistencia visual, no porque sean la misma métrica.
// Los umbrales (30%/10% de nulos, 20/10 outliers) son heurísticos, elegidos
// para resaltar visualmente los problemas de calidad más severos primero.
function severityFromColumn(c) {
  const nullsPct = c.nulls_pct ?? 0;
  const outliers = (c.outliers_iqr_count ?? 0) + (c.outliers_zscore_count ?? 0);
  if (nullsPct > 0.3 || outliers > 20) return "CRITICAL";
  if (nullsPct > 0.1 || outliers > 10) return "HIGH";
  if (nullsPct > 0 || outliers > 0) return "MEDIUM";
  return "LOW";
}

/**
 * FindingsTab — pestaña "Hallazgos": lista solo las columnas cuyo
 * diagnóstico de calidad NO fue "OK", mostrando la justificación del
 * problema y una severidad calculada localmente (ver severityFromColumn).
 * Es un resumen "solo lo que importa" derivado del mismo detalle de columnas
 * que usa ColumnsTab, filtrado a lo accionable.
 *
 * Prop:
 * - columns: mismo arreglo de diagnóstico por columna que ColumnsTab.
 */
function FindingsTab({ columns }) {
  const rows = (columns || [])
    .filter((c) => c.diagnosis && c.diagnosis !== "OK")
    .map((c) => ({
      key: c.column,
      column: c.column,
      problem: c.justification || c.diagnosis,
      severity: severityFromColumn(c),
    }));
  if (rows.length === 0)
    return <p className="empty-hint">No se detectaron hallazgos de calidad relevantes.</p>;
  return (
    <table className="data-table">
      <thead>
        <tr>
          <th>Columna</th>
          <th>Problema</th>
          <th>Severidad</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.key}>
            <td>{r.column}</td>
            <td>{r.problem}</td>
            <td>
              <RiskBadge level={r.severity} size="sm" />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/**
 * AuditTab — pestaña "Auditoría ética": es la vista principal del INFORME
 * final que produce el motor de auditoría del backend (distinto del
 * diagnóstico de calidad de datos que muestran las otras tres pestañas).
 * Muestra el riesgo general, el riesgo desglosado por cada dimensión ética
 * (equidad, privacidad, accountability, transparencia) y la tabla de
 * hallazgos individuales, cada uno expandible para ver su descripción,
 * cadena de razonamiento y receta de remediación sugerida.
 *
 * Prop:
 * - finalReport: el objeto devuelto por runAudit (ver api/client.js), o
 *   null si la auditoría todavía no se ha ejecutado — en ese caso se
 *   muestra un mensaje de espera en vez de una tabla vacía.
 */
function AuditTab({ finalReport }) {
  // Índice del hallazgo actualmente expandido (o null si ninguno). Es
  // estado puramente de presentación: se resetea implícitamente cada vez
  // que este componente se desmonta/remonta (p.ej. al cambiar de sesión en
  // el sidebar), lo cual es el comportamiento deseado — no tendría sentido
  // recordar qué fila estaba expandida en un informe distinto.
  const [expandedFinding, setExpandedFinding] = useState(null);
  if (!finalReport)
    return <p className="empty-hint">Ejecuta una auditoría ética para ver resultados aquí.</p>;

  // El backend ha usado nombres de campo distintos entre versiones para el
  // riesgo general y el desglose por dimensión; se toleran ambas formas
  // (`overall_risk_level`/`risk_level`, `risk_by_dimension`/`dimensions`)
  // para no acoplar la UI a un único contrato exacto.
  const overallRisk = finalReport.overall_risk_level || finalReport.risk_level;
  const dimensionsRaw = finalReport.risk_by_dimension || finalReport.dimensions || {};
  // El desglose por dimensión puede venir como arreglo de objetos o como un
  // objeto plano { nombreDimension: nivel }; se normalizan ambas formas a
  // un mismo arreglo [{ name, level }] para poder mapearlo de forma uniforme
  // al renderizar.
  const dimensions = Array.isArray(dimensionsRaw)
    ? dimensionsRaw.map((d) => ({ name: d.name || d.dimension, level: d.risk_level || d.level }))
    : Object.entries(dimensionsRaw).map(([name, level]) => ({ name, level }));
  const findings = finalReport.findings || [];

  return (
    <div className="audit-tab">
      <div className="audit-overall">
        <span>Riesgo general</span>
        <RiskBadge level={overallRisk} />
      </div>

      {dimensions.length > 0 && (
        <div className="dimension-list">
          {dimensions.map((d) => (
            <div className="dimension-row" key={d.name}>
              <span className="dimension-name">{d.name}</span>
              <RiskBadge level={d.level} size="sm" />
            </div>
          ))}
        </div>
      )}

      <div className="table-scroll">
      <table className="data-table">
        <thead>
          <tr>
            <th>Hallazgo</th>
            <th>Dimensión</th>
            <th>Riesgo</th>
          </tr>
        </thead>
        <tbody>
          {findings.map((f, i) => (
            <Fragment key={i}>
              {/* Clic en la fila alterna su detalle expandido; usar el
                  índice `i` como toggle (en vez de un id estable del
                  hallazgo) es suficiente aquí porque `findings` no se
                  reordena ni filtra dinámicamente dentro de esta vista. */}
              <tr
                className="finding-row"
                onClick={() => setExpandedFinding(expandedFinding === i ? null : i)}
              >
                <td>{f.metric_name || f.title || f.description || `Hallazgo ${i + 1}`}</td>
                <td>{f.ethical_dimension || f.dimension || "—"}</td>
                <td>
                  <RiskBadge level={f.risk_level || f.severity} size="sm" />
                </td>
              </tr>
              {expandedFinding === i && (
                <tr key={`detail-${i}`} className="finding-detail-row">
                  <td colSpan={3}>
                    {f.description && (
                      <div className="finding-detail-block">
                        <h4>Descripción</h4>
                        <p>{f.description}</p>
                      </div>
                    )}
                    {f.reasoning_chain && (
                      <div className="finding-detail-block">
                        <h4>Cadena de razonamiento</h4>
                        <pre>
                          {Array.isArray(f.reasoning_chain)
                            ? f.reasoning_chain.join("\n")
                            : JSON.stringify(f.reasoning_chain, null, 2)}
                        </pre>
                      </div>
                    )}
                    {f.remediation_recipe && (
                      <div className="finding-detail-block">
                        <h4>Receta de remediación</h4>
                        <pre>{JSON.stringify(f.remediation_recipe, null, 2)}</pre>
                      </div>
                    )}
                  </td>
                </tr>
              )}
            </Fragment>
          ))}
        </tbody>
      </table>
      </div>
    </div>
  );
}

const TABS = ["Resumen", "Columnas", "Hallazgos", "Auditoría ética"];

/**
 * ResultsPanel — panel lateral derecho, persistente durante toda la sesión,
 * que muestra en detalle lo que el chat central solo resume en lenguaje
 * natural. Mientras ChatPanel narra la conversación (subida, diagnóstico,
 * configuración, resumen, preguntas), ResultsPanel ofrece la vista de datos
 * "cruda" en pestañas para quien quiera profundizar: calidad de datos
 * (Resumen, Columnas, Hallazgos) y el informe de auditoría ética en sí
 * (Auditoría ética).
 *
 * Props:
 * - filename / isDemo: identifican el dataset activo en el encabezado del
 *   panel (y si es el dataset de ejemplo, para mostrar una etiqueta).
 * - quality: resultado del diagnóstico de calidad (getQuality), consumido
 *   por las tres primeras pestañas.
 * - finalReport: resultado de la auditoría ética (runAudit), consumido por
 *   la pestaña "Auditoría ética"; puede ser null si aún no se ha ejecutado.
 */
export default function ResultsPanel({ filename, isDemo, quality, finalReport }) {
  const [activeTab, setActiveTab] = useState("Resumen");
  // Tolerancia al mismo tipo de variación de nombres de campo que en las
  // subfunciones de arriba: distintas versiones/endpoints del backend han
  // usado `columns` o `column_quality` para el mismo arreglo de diagnóstico
  // por columna.
  const columns = quality?.columns || quality?.column_quality || [];

  return (
    <aside className="results-panel">
      <div className="results-header">
        <h3>Resultado de auditoría</h3>
        {filename ? (
          <div className="results-filename">
            <span>{filename}</span>
            {isDemo && <span className="demo-tag">Datos de ejemplo</span>}
          </div>
        ) : (
          <p className="empty-hint">Ningún dataset cargado.</p>
        )}
      </div>

      <div className="tabs">
        {TABS.map((tab) => (
          <button
            key={tab}
            className={"tab" + (activeTab === tab ? " tab--active" : "")}
            onClick={() => setActiveTab(tab)}
          >
            {tab}
          </button>
        ))}
      </div>

      <div className="tab-content card">
        {activeTab === "Resumen" && <SummaryTab quality={quality} />}
        {activeTab === "Columnas" && <ColumnsTab columns={columns} />}
        {activeTab === "Hallazgos" && <FindingsTab columns={columns} />}
        {activeTab === "Auditoría ética" && <AuditTab finalReport={finalReport} />}
      </div>
    </aside>
  );
}
