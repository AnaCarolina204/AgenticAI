import React from "react";
import { AGENT_TITLES, BIAS_CHECKS, BIAS_LABELS, DICTAMEN, DIM_GOV, DIM_PRIVACY, DIM_XAI, MODULE_STATUS, PRIVACY_MODULE_AGENTS, RISK_LABELS, SCOPE_LABELS } from "../etiquetas.js";
import { StatusChip, num, pct } from "../componentes/ui.jsx";
import ProfileCard from "../componentes/ProfileCard.jsx";

const BIAS_ORDER = ["HISTORICAL", "SELECTION", "FRAMING"];

function Comparisons({ data, title }) {
  const rows = data?.comparisons || [];
  if (!data) return null;
  if (!rows.length) return data.note ? <p className="small muted">{data.note}</p> : null;
  const declared = data.reference_origin === "declarado";
  return (
    <details className="small">
      <summary>{title}: cada grupo frente a «{data.reference_group}» ({declared ? "grupo de referencia declarado" : "grupo de mayor tasa"})</summary>
      <div className="table-wrap"><table style={{ marginTop: 8 }}>
        <thead><tr><th>Grupo</th><th>Casos</th><th>Tasa</th><th>Razón frente a la referencia</th><th>p (sin corregir)</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.group}>
              <td>{r.group}</td><td>{r.n.toLocaleString("es-CO")}</td><td>{pct(r.rate)}</td>
              <td>{r.ratio_vs_reference == null ? "—" : num(r.ratio_vs_reference)}{r.flagged ? " ▼" : ""}</td>
              <td>{r.p_value == null ? "—" : r.p_value < 0.0001 ? "< 0,0001" : num(r.p_value, 4)}</td>
            </tr>
          ))}
        </tbody>
      </table></div>
      <div className="muted">▼ razón menor que 0,8 (convención) y p menor que α corregido por Bonferroni (α = 0,05 dividido por el número de pares). El p que se muestra no está corregido. No hay un grupo «correcto» de referencia: es una elección de quien audita.</div>
    </details>
  );
}

function GroupBars({ finding }) {
  const groups = (finding?.measurements?.groups || []).filter((g) => g.usable).sort((a, b) => b.rate - a.rate).slice(0, 6);
  if (groups.length < 2) return null;
  const max = Math.max(...groups.map((g) => g.rate)) || 1;
  const m = finding.measurements;
  return (
    <div className="row" style={{ gap: 28, alignItems: "center" }}>
      <div className="stack" style={{ flex: "1 1 360px", gap: 12 }}>
        {groups.map((g) => (
          <div key={g.group} className="bar-row">
            <div className="bar-name" title={g.group}>{g.group}</div>
            <div className="bar-track"><div className="bar-fill" style={{ width: `${(g.rate / max) * 100}%` }} /></div>
            <div className="bar-val">{pct(g.rate)}</div>
          </div>
        ))}
        <div className="small muted">Tasa de resultado favorable por grupo. Barras a escala entre sí.</div>
        <Comparisons data={m} title="Comparaciones" />
      </div>
      <div className="row">
        <div className="metric"><b>{num(m.ratio_lowest_over_highest)}</b><span className="small muted">razón de tasas</span></div>
        <div className="metric"><b>{num(finding.thresholds.ratio, 1)}</b><span className="small muted">umbral (convención)</span></div>
      </div>
    </div>
  );
}

function ErrorBars({ finding }) {
  const m = finding?.measurements;
  const groups = (m?.groups || []).filter((g) => g.real_positives >= (finding.thresholds.min_group_size || 30) || g.real_negatives >= (finding.thresholds.min_group_size || 30));
  if (!m || groups.length < 2) return null;
  const Block = ({ title, side, field, count }) => {
    if (!side?.measurable) return null;
    const rows = groups.filter((g) => g[count] >= finding.thresholds.min_group_size).sort((a, b) => b[field] - a[field]).slice(0, 6);
    const max = Math.max(...rows.map((g) => g[field])) || 1;
    return (
      <div className="stack" style={{ flex: "1 1 320px", gap: 10 }}>
        <div className="eyebrow">{title}</div>
        {rows.map((g) => (
          <div key={g.group} className="bar-row">
            <div className="bar-name" title={g.group}>{g.group}</div>
            <div className="bar-track"><div className="bar-fill" style={{ width: `${(g[field] / max) * 100}%` }} /></div>
            <div className="bar-val">{pct(g[field])}</div>
          </div>
        ))}
        <div className="small muted">razón {num(side.ratio_lowest_over_highest)} (umbral {num(finding.thresholds.ratio, 1)}, convención del autor)</div>
        <Comparisons data={side} title="Comparaciones" />
      </div>
    );
  };
  return (
    <div className="row" style={{ gap: 28, alignItems: "flex-start" }}>
      <Block title="Decisión favorable entre quienes sí tenían el resultado real positivo" side={m.equal_opportunity} field="tpr" count="real_positives" />
      <Block title="Decisión favorable entre quienes no lo tenían" side={m.false_positive_comparison} field="fpr" count="real_negatives" />
    </div>
  );
}

function BiasCard({ row, findings, onDetail }) {
  const check = BIAS_CHECKS[row.bias_type];
  const finding = findings.find((f) => f.agent === check.agent);
  const suspected = row.context_suspected === null ? "sin ficha de contexto" : row.context_suspected ? "sí" : "no";
  const pending = row.verdict === "pending_verifier";
  return (
    <article className="card stack">
      <div className="row between">
        <h3>{BIAS_LABELS[row.bias_type]} · {check.title}</h3>
        {pending ? (
          <StatusChip label="Pendiente de verificación" />
        ) : row.verdict === "verification_failed" ? (
          <StatusChip label="El verificador falló" />
        ) : row.verdict === "explained_by_factors" ? (
          <StatusChip label="Brecha explicada por factores declarados" />
        ) : (
          <StatusChip status={row.verifier_status} />
        )}
      </div>
      <p className="muted small">La Capa 1 sospechaba este sesgo: <strong>{suspected}</strong>. {row.reading}</p>
      {row.finding_summary && <p style={{ maxWidth: 820 }}>{row.finding_summary}</p>}
      {row.detail && <p className="small muted">Motivo: {row.detail}</p>}
      {pending && <p className="small muted">{row.reading}</p>}
      {row.bias_type === "HISTORICAL" && <GroupBars finding={finding} />}
      {row.bias_type === "FRAMING" && <ErrorBars finding={finding} />}
      {row.refinements.map((r) => (
        <div key={r.agent} className="card" style={{ background: "var(--ground)", padding: "14px 18px" }}>
          <div className="row between" style={{ marginBottom: 6 }}>
            <strong>{AGENT_TITLES[r.agent]}</strong>
            <StatusChip status={r.status} />
          </div>
          <p className="small">{r.summary}</p>
          <button type="button" className="link small" style={{ marginTop: 8 }} onClick={() => onDetail(r.agent)}>Ver detalle y fuentes →</button>
        </div>
      ))}
      {finding && (
        <div className="row between foot-row">
          <span className="small muted">
            {finding.measurements.computed_with ? `Calculado con ${finding.measurements.computed_with} · ` : ""}
            límites declarados: {finding.limits.length}
          </span>
          <button type="button" className="link" onClick={() => onDetail(finding.agent)}>Ver detalle y fuentes →</button>
        </div>
      )}
    </article>
  );
}

function MinimizationCard({ finding, onDetail }) {
  const m = finding.measurements;
  const all = m.without_declared_need || [];
  const rows = all.filter((r) => r.level !== "no_reconocido" || r.redundancy);
  const unrecognized = all.filter((r) => r.level === "no_reconocido" && !r.redundancy);
  const LEVEL = { identificador_directo: "identificador directo", cuasi_identificador: "cuasi-identificador declarado", cuasi_identificador_probable: "cuasi-identificador probable (por su nombre)", no_reconocido: "no reconocido como dato personal: revísalo" };
  return (
    <article className="card stack">
      <div className="row between">
        <h3>{AGENT_TITLES[finding.agent]}</h3>
        <StatusChip status={finding.status} label={finding.status === "SUPPORTED" ? "Columnas sin necesidad declarada" : finding.status === "NOT_SUPPORTED" ? "Sin exceso frente a lo declarado" : undefined} />
      </div>
      <p style={{ maxWidth: 820 }}>{finding.summary}</p>
      {rows.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Columna</th><th>Qué se ve</th><th>Redundancia</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.column}><td className="mono">{r.column}</td><td>{LEVEL[r.level]}</td><td>{r.redundancy || "—"}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {unrecognized.length > 0 && (
        <details className="small">
          <summary>{unrecognized.length} columnas más sin necesidad declarada, no reconocidas como dato personal por su nombre (revísalas)</summary>
          <p className="mono" style={{ marginTop: 8, overflowWrap: "anywhere" }}>{unrecognized.map((r) => r.column).join(", ")}</p>
        </details>
      )}
      <div className="row between foot-row">
        <span className="small muted">Criterio de Hoyos (2025) y considerando 69 del Reglamento. Qué columnas necesita el modelo lo declaras tú.</span>
        <button type="button" className="link" onClick={() => onDetail(finding.agent)}>Ver detalle y fuentes →</button>
      </div>
    </article>
  );
}

function PrivacyCard({ finding, onDetail }) {
  const m = finding.measurements;
  return (
    <article className="card stack">
      <div className="row between">
        <h3>{AGENT_TITLES[finding.agent] || finding.agent}</h3>
        <StatusChip status={finding.status} label={finding.status === "SUPPORTED" ? "Riesgo respaldado" : undefined} />
      </div>
      <p style={{ maxWidth: 820 }}>{finding.summary}</p>
      {m.direct_identifier_columns?.length > 0 && (
        <div className="row" style={{ gap: 8 }}>
          <span className="small muted">Identificadores directos:</span>
          {m.direct_identifier_columns.map((c) => <span key={c.column} className="mono">{c.column}</span>)}
        </div>
      )}
      {m.k_min !== undefined && (
        <div className="row">
          <div className="metric"><b>k = {m.k_min}</b><span className="small muted">k-anonimato (convención: k ≥ {finding.thresholds.k ?? 5})</span></div>
          <div className="metric"><b>{pct(m.share_unique)}</b><span className="small muted">filas únicas</span></div>
        </div>
      )}
      <div className="row between foot-row">
        <span className="small muted">Solo se muestran columnas y conteos, nunca valores de personas.</span>
        <button type="button" className="link" onClick={() => onDetail(finding.agent)}>Ver detalle y fuentes →</button>
      </div>
    </article>
  );
}

const PRIVACY_MODULE_LABELS = {
  QI_SENSITIVITY_AGENT: { SUPPORTED: "Riesgo concentrado", NOT_SUPPORTED: "Sin columna dominante" },
  L_DIVERSITY_AGENT: { SUPPORTED: "Riesgo respaldado", NOT_SUPPORTED: "Sin grupos homogéneos" },
  ANONYMIZATION_SIMULATION_AGENT: { SUPPORTED: "Simulación disponible", NOT_SUPPORTED: "No hace falta" },
};
const SCENARIO_NAMES = { baseline: "Sin cambios", suppression_only: "Suprimir clases pequeñas", generalization_only: "Generalizar en rangos", generalization_and_suppression: "Generalizar y suprimir" };

function PrivacyModuleCard({ finding, onDetail }) {
  const m = finding.measurements || {};
  const sc = m.scenarios;
  const k = (x) => (x == null ? "—" : x.toLocaleString("es-CO"));
  const rows = sc && [
    ["baseline", sc.baseline.k, "0 %"],
    ["suppression_only", sc.suppression_only.k_after, pct(sc.suppression_only.share_suppressed)],
    ...(sc.generalization_only.applicable ? [
      ["generalization_only", sc.generalization_only.k, `${pct(sc.generalization_only.share_in_small_classes)} en clases pequeñas`],
      ["generalization_and_suppression", sc.generalization_and_suppression.k_after, pct(sc.generalization_and_suppression.share_suppressed)],
    ] : []),
  ];
  return (
    <article className="card stack">
      <div className="row between">
        <h3>{AGENT_TITLES[finding.agent] || finding.agent}</h3>
        <StatusChip status={finding.status} label={(PRIVACY_MODULE_LABELS[finding.agent] || {})[finding.status]} />
      </div>
      <p style={{ maxWidth: 820 }}>{finding.summary}</p>
      {finding.agent === "QI_SENSITIVITY_AGENT" && m.leave_one_out && (
        <div className="table-wrap"><table>
          <thead><tr><th>Cuasi-identificador que se quita</th><th>k que queda</th><th>Registros únicos</th><th>¿Cumple el umbral?</th></tr></thead>
          <tbody>
            {m.leave_one_out.map((r) => <tr key={r.removed}><td><span className="mono">{r.removed}</span></td><td>{k(r.k)}</td><td>{pct(r.share_unique)}</td><td>{r.reaches_threshold ? "sí" : "no"}</td></tr>)}
          </tbody>
        </table></div>
      )}
      {finding.agent === "L_DIVERSITY_AGENT" && m.equivalence_classes !== undefined && (
        <div className="row">
          <div className="metric"><b>{pct(m.share_in_homogeneous_classes)}</b><span className="small muted">registros en grupos homogéneos</span></div>
          <div className="metric"><b>{k(m.min_distinct_values_in_classes_with_two_or_more ?? m.min_distinct_values)}</b><span className="small muted">valores distintos mínimos por grupo (de 2 o más registros)</span></div>
          <div className="metric"><b>{m.min_entropy_l_in_classes_meeting_distinct_l == null ? "—" : num(m.min_entropy_l_in_classes_meeting_distinct_l)}</b><span className="small muted">ℓ efectiva mínima por entropía, entre los grupos que cumplen</span></div>
          <div className="metric"><b>{pct(m.share_in_single_record_classes)}</b><span className="small muted">registros solos en su grupo (lo mide k)</span></div>
        </div>
      )}
      {rows && (
        <div className="table-wrap"><table>
          <thead><tr><th>Escenario</th><th>k</th><th>Registros suprimidos</th></tr></thead>
          <tbody>{rows.map(([key, kk, cost]) => <tr key={key}><td>{SCENARIO_NAMES[key]}</td><td>{k(kk)}</td><td>{cost}</td></tr>)}</tbody>
        </table></div>
      )}
      {sc && (
        <p className="small muted">
          Es una simulación: no se aplicó a los datos. Los rangos son de igual ancho ({m.bins}), criterio de la autora.
          {Object.entries(m.generalized_columns || {}).filter(([, v]) => v.generalized).map(([c, v]) => ` ${c}: ${v.distinct_before} valores → ${v.distinct_after} rangos.`).join("")}
        </p>
      )}
      {(finding.limits || []).length > 0 && (
        <details className="small">
          <summary>Lo que este módulo no hace</summary>
          <ul>{finding.limits.map((l, i) => <li key={i}>{l}</li>)}</ul>
        </details>
      )}
      <div className="row between foot-row">
        <span className="small muted">Solo se muestran columnas y conteos, nunca valores de personas.</span>
        <button type="button" className="link" onClick={() => onDetail(finding.agent)}>Ver detalle y fuentes →</button>
      </div>
    </article>
  );
}

const LEVEL = { completo: "Completo", parcial: "Parcial", "diseñado": "Diseñado", no_cubierto: "No cubierto" };

function Cobertura({ coverage }) {
  if (!coverage) return null;
  return (
    <details className="small">
      <summary>Cobertura de la taxonomía de Hoyos por criterio: {coverage.evaluated} de {coverage.total} evaluados en esta corrida ({coverage.evaluated_complete} con cobertura completa)</summary>
      <div className="table-wrap"><table style={{ marginTop: 8 }}>
        <thead><tr><th>Dimensión</th><th>Criterio</th><th>Nivel del verificador</th><th>¿Evaluado ahora?</th></tr></thead>
        <tbody>
          {coverage.criteria.map((c) => (
            <tr key={c.criterion}><td>{c.dimension}</td><td>{c.criterion}</td><td>{LEVEL[c.level] || c.level}</td><td>{c.evaluated ? "sí" : "no"}</td></tr>
          ))}
        </tbody>
      </table></div>
      <p className="muted">{coverage.note}</p>
    </details>
  );
}

function Tiempos({ timings }) {
  if (!timings || !Object.keys(timings.per_node || {}).length) return null;
  const rows = Object.entries(timings.per_node);
  return (
    <section className="card stack">
      <div className="eyebrow">Tiempos de ejecución por nodo</div>
      <div className="row" style={{ gap: 24 }}>
        <div className="metric"><b>{timings.model_seconds.toLocaleString("es-CO", { maximumFractionDigits: 1 })} s</b><span className="small muted">Capa 1 (usa el modelo de lenguaje)</span></div>
        <div className="metric"><b>{timings.deterministic_seconds.toLocaleString("es-CO", { maximumFractionDigits: 2 })} s</b><span className="small muted">verificadores y capas deterministas (suma)</span></div>
      </div>
      <p className="small muted">{timings.note}</p>
      <details className="small">
        <summary>Tiempo de cada nodo</summary>
        <ul>{rows.map(([node, seconds]) => <li key={node}><code>{node}</code>: {seconds.toLocaleString("es-CO", { maximumFractionDigits: 3 })} s</li>)}</ul>
      </details>
    </section>
  );
}

function Coordinacion({ coordination }) {
  if (!coordination) return null;
  const off = (coordination.modules || []).filter((m) => !m.enabled);
  return (
    <section className="card stack">
      <div className="eyebrow">Coordinación entre dimensiones (orquestador raíz)</div>
      {coordination.decisions.map((d) => (
        <div key={d.attribute}>
          <p>{d.summary}</p>
          <details className="small">
            <summary>Condiciones del art. 10(5) que debe cumplir quien audita (el sistema no las verifica)</summary>
            <ul>{d.conditions_for_the_auditor.map((c) => <li key={c}>{c}</li>)}</ul>
          </details>
        </div>
      ))}
      {coordination.tensions.map((x) => <div key={x.attribute} className="notice"><strong>Tensión:</strong> {x.summary}</div>)}
      {off.length > 0 && <div className="notice"><strong>Módulos desconectados:</strong> {off.map((m) => m.label).join("; ")}. Sus criterios no se evaluaron en esta corrida.</div>}
      <Cobertura coverage={coordination.coverage} />
      <details className="small">
        <summary>Fuente y límites</summary>
        <p>{coordination.source}</p>
        <ul>{coordination.limits.map((l) => <li key={l}>{l}</li>)}</ul>
      </details>
    </section>
  );
}

function ModuleCard({ finding, onDetail }) {
  const m = finding.measurements || {};
  const record = m.audit_record;
  const register = m.risk_register || [];
  return (
    <article className="card stack">
      <div className="row between">
        <h3>{AGENT_TITLES[finding.agent] || finding.agent}</h3>
        <StatusChip status={finding.status} label={finding.status === "SUPPORTED" ? "Brecha observada" : finding.status === "NOT_SUPPORTED" ? "Sin brecha" : undefined} />
      </div>
      <p style={{ maxWidth: 820 }}>{finding.summary}</p>
      {(m.criteria || []).length > 0 && (
        <div className="table-wrap"><table>
          <thead><tr><th>Criterio de Hoyos</th><th>Estado</th><th>Detalle</th></tr></thead>
          <tbody>
            {m.criteria.map((c) => (
              <tr key={c.key}><td>{c.criterion}</td><td>{MODULE_STATUS[c.status] || c.status}</td><td className="small">{c.detail}</td></tr>
            ))}
          </tbody>
        </table></div>
      )}
      {register.length > 0 && (
        <details className="small">
          <summary>Registro de riesgos: {register.length} hallazgo(s) con brecha (qué hacer lo decide una persona)</summary>
          <ul>{register.map((r) => <li key={r.agent}><strong>{AGENT_TITLES[r.agent] || r.agent}:</strong> {r.summary}</li>)}</ul>
        </details>
      )}
      {record && (
        <details className="small">
          <summary>Huella de la auditoría</summary>
          <ul>
            <li>Archivo: <span className="mono">{record.dataset}</span> · SHA-256 <span className="mono">{record.sha256}</span></li>
            <li>{record.rows.toLocaleString("es-CO")} filas · {record.columns} columnas · código {record.code_version}</li>
            <li>Umbrales usados: {Object.entries(record.thresholds.values).map(([k, v]) => `${k} = ${v}`).join(" · ")}</li>
          </ul>
        </details>
      )}
      <div className="row between foot-row">
        <span className="small muted">Comprueba que las declaraciones existan; no que sean ciertas ni que se cumplan.</span>
        <button type="button" className="btn ghost" onClick={() => onDetail(finding.agent)}>Ver detalle técnico</button>
      </div>
    </article>
  );
}

function Dictamen({ governance, tension, dataset }) {
  if (!governance) return null;
  if (!governance.available) {
    return (
      <section className="notice">
        <strong>No hay dictamen ni métricas de la Capa 3.</strong> {governance.reason}
      </section>
    );
  }
  const { state, summary, metrics, layer2 } = governance;
  const resolved = governance.conditional_resolution || [];
  const info = DICTAMEN[state] || { label: state, tone: "pending" };
  const download = () => {
    const blob = new Blob([governance.datasheet_markdown || ""], { type: "text/markdown" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `datasheet-${dataset.replace(/\.csv$/i, "")}.md`;
    link.click();
    URL.revokeObjectURL(link.href);
  };
  return (
    <section className="card stack">
      <div className="row between">
        <h2 style={{ fontSize: 22 }}>Dictamen y métricas</h2>
        <span className={`chip ${info.tone}`}>{info.label}</span>
      </div>
      <p style={{ maxWidth: 860 }}>{summary}</p>
      {tension && (
        <div className="notice">
          <strong>Este dictamen puede ser más estricto que la verificación de sesgos de abajo.</strong> Las pruebas cuantitativas de la Capa 2 (razón de impacto dispar, proxies) no controlan por los factores legítimos que declaraste, mientras que la verificación condicionada sí lo hace y en al menos un sesgo la brecha desaparece. Lee ambos.
        </div>
      )}
      {resolved.length > 0 && (
        <div className="card" style={{ background: "var(--ground)", padding: "14px 18px" }}>
          <div className="eyebrow">Prueba pedida por la Capa 1 que la Capa 2 no implementa</div>
          {resolved.map((r) => (
            <div key={r.requested_test} style={{ marginTop: 6 }}>
              <div className="row between"><strong>{r.requested_test}</strong><StatusChip status={r.status} /></div>
              <p className="small" style={{ marginTop: 6 }}>La verificación de sesgos sí la ejecutó (disparidad condicionada por los factores que declaraste): {r.summary}</p>
            </div>
          ))}
          <p className="small muted" style={{ marginTop: 6 }}>El dictamen cuenta esa prueba como «no soportada»; el resultado de arriba es el que la resuelve.</p>
        </div>
      )}
      <div className="row">
        <div className="metric"><b>{layer2 ? `${layer2.aprobadas} de ${layer2.total_pruebas}` : "—"}</b><span className="small muted">pruebas de la Capa 2 que cumplen</span></div>
        <div className="metric"><b>{num(metrics.indice_coincidencia_auditoria_ica, 0)} %</b><span className="small muted">ICA · provisional</span></div>
        <div className="metric"><b>{num(metrics.tasa_cobertura_dimensiones_tcd, 0)} %</b><span className="small muted">TCD · {metrics.dimensiones_evaluadas.length} de {metrics.dimensiones_evaluadas.length + metrics.dimensiones_fuera_de_alcance.length} dimensiones</span></div>
        <div className="metric"><b>{num(metrics.latencia_total_segundos, 1)} s</b><span className="small muted">latencia total</span></div>
      </div>
      <p className="small muted">{metrics.nota_ica} Dimensiones evaluadas: {metrics.dimensiones_evaluadas.join(" y ")}. Fuera del alcance de este proyecto: {metrics.dimensiones_fuera_de_alcance.join(" y ")}, por lo que el TCD por dimensiones no puede superar el {num(100 * (4 - metrics.dimensiones_fuera_de_alcance.length) / 4, 0)} %.</p>
      {metrics.tcd_por_criterios && (
        <p className="small muted"><strong>Segunda lectura del TCD, por criterios de Hoyos:</strong> {metrics.tcd_por_criterios.evaluados} de {metrics.tcd_por_criterios.criterios_total} criterios evaluados ({num(metrics.tcd_por_criterios.porcentaje_con_parciales, 0)} % contando los parciales; {num(metrics.tcd_por_criterios.porcentaje_solo_completos, 0)} % solo los cubiertos por completo). {metrics.tcd_por_criterios.nota}</p>
      )}
      {governance.consistency && governance.consistency.alertas.map((a) => <div key={a} className="notice"><strong>Contraste con los verificadores:</strong> {a}</div>)}
      {governance.consistency && (
        <details className="small">
          <summary>Qué observaron los verificadores frente a este dictamen</summary>
          <p>Con brecha o riesgo: {governance.consistency.con_brecha.join(", ") || "ninguno"}. Sin brecha: {governance.consistency.sin_brecha.join(", ") || "ninguno"}. No concluyentes: {governance.consistency.no_concluyentes.join(", ") || "ninguno"}.</p>
          <p className="muted">{governance.consistency.nota}</p>
        </details>
      )}
      <div className="row between foot-row">
        <span className="small muted">Los umbrales son convenciones: una alerta es una señal que investigar, no un veredicto de discriminación.</span>
        <button type="button" className="link" onClick={download}>Descargar datasheet (Markdown) →</button>
      </div>
    </section>
  );
}

function MitigationCard({ finding }) {
  const m = finding.measurements || {};
  const plan = m.reweighing;
  const n2 = (x) => (x == null ? "—" : x.toLocaleString("es-CO", { maximumFractionDigits: 2 }));
  const pct = (x) => (x == null ? "—" : `${(x * 100).toLocaleString("es-CO", { maximumFractionDigits: 1 })} %`);
  const label = finding.status === "SUPPORTED" ? "Propuesta disponible" : finding.status === "NOT_SUPPORTED" ? "No hace falta" : undefined;
  return (
    <article className="card stack">
      <div className="row between">
        <h3>Mitigación sugerida: reponderar los registros</h3>
        <StatusChip status={finding.status} label={label} />
      </div>
      <p style={{ maxWidth: 820 }}>{finding.summary}</p>
      {plan && (
        <div className="table-wrap"><table>
          <thead><tr><th>Grupo</th><th>Registros</th><th>Tasa favorable observada</th><th>Peso si fue favorable</th><th>Peso si no lo fue</th><th>Tasa ponderada</th></tr></thead>
          <tbody>
            {plan.groups.map((g) => (
              <tr key={g.group}><td>{g.group}</td><td>{g.n.toLocaleString("es-CO")}</td><td>{pct(g.rate)}</td><td>{n2(g.weight_favorable)}</td><td>{n2(g.weight_unfavorable)}</td><td>{pct(g.weighted_rate)}</td></tr>
            ))}
          </tbody>
        </table></div>
      )}
      {plan && <p className="small muted">Pesos de {n2(plan.min_weight)} a {n2(plan.max_weight)} · tamaño efectivo de la muestra: {pct(plan.effective_n_share)} del original. Es una propuesta: no se aplicó a tus datos ni se midió su efecto en un modelo.</p>}
      {(finding.limits || []).length > 0 && (
        <details className="small">
          <summary>Lo que esta propuesta no hace</summary>
          <ul>{finding.limits.map((l, i) => <li key={i}>{l}</li>)}</ul>
        </details>
      )}
    </article>
  );
}

export default function Report({ session, onDetail, onBack, onRerun }) {
  const { report } = session;
  const { context, bias_report: biasReport, findings } = report;
  const rows = BIAS_ORDER.map((b) => biasReport.rows.find((r) => r.bias_type === b)).filter(Boolean);
  const supported = rows.filter((r) => r.verifier_status === "SUPPORTED" && r.verdict !== "explained_by_factors").length;
  const explained = rows.filter((r) => r.verdict === "explained_by_factors").length;
  const privacy = findings.filter((f) => f.dimension === DIM_PRIVACY && !PRIVACY_MODULE_AGENTS.includes(f.agent));
  const privacyModules = PRIVACY_MODULE_AGENTS.map((a) => findings.find((f) => f.agent === a)).filter(Boolean);
  const moduleFindings = findings.filter((f) => f.dimension === DIM_XAI || f.dimension === DIM_GOV);
  const mitigation = findings.find((f) => f.agent === "MITIGATION_AGENT");

  const download = () => {
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `informe-${session.dataset.replace(/\.csv$/i, "")}.json`;
    link.click();
    URL.revokeObjectURL(link.href);
  };

  const downloadMarkdown = async () => {
    const response = await fetch(`/api/sessions/${session.id}/report.md`);
    const blob = new Blob([await response.text()], { type: "text/markdown" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `informe-${session.dataset.replace(/\.csv$/i, "")}.md`;
    link.click();
    URL.revokeObjectURL(link.href);
  };

  return (
    <main className="page">
      <section className="row between" style={{ alignItems: "flex-end" }}>
        <div>
          <h1 style={{ fontSize: 34, marginBottom: 6 }}>Informe de auditoría</h1>
          <div className="muted">{session.dataset}{report.declarations.application_domain ? ` · uso declarado: ${report.declarations.application_domain}` : ""}</div>
        </div>
        <div className="row">
          <button type="button" className="btn ghost" onClick={onBack}>Ver declaraciones</button>
          <button type="button" className="btn ghost" onClick={download}>Informe (JSON)</button>
          <button type="button" className="btn primary" onClick={downloadMarkdown}>Descargar informe completo (Markdown)</button>
        </div>
      </section>

      {report.errors.length > 0 && (
        <div className="error" role="alert">
          <strong>Errores durante la auditoría:</strong>
          <ul style={{ margin: "6px 0 0", paddingLeft: 20 }}>{report.errors.map((e, i) => <li key={i}>{e}</li>)}</ul>
        </div>
      )}
      {context.llm_error && (
        <div className="notice">
          <strong>El modelo de lenguaje de la Capa 1 no respondió:</strong> {context.llm_error}. La ficha de contexto usa solo las reglas y puede pasar por alto sesgos que requieren juicio semántico; los hallazgos con datos de la Capa 2 no dependen de él.
          {context.llm_error_detail && <div className="small" style={{ marginTop: 6 }}>Detalle técnico: {context.llm_error_detail}</div>}
          <div style={{ marginTop: 10 }}><button type="button" className="btn ghost" onClick={onRerun}>Reintentar la auditoría</button></div>
        </div>
      )}

      <section className="grid3">
        <div className="card">
          <div className="eyebrow">Categoría de riesgo del uso</div>
          <div className="stat">{context.available ? RISK_LABELS[context.normative_risk_category] || context.normative_risk_category || "—" : "Sin ficha"}</div>
          <div className="small muted">{context.available ? SCOPE_LABELS[context.scope_status] || context.scope_status : "La Capa 1 no entregó ficha de contexto."}</div>
        </div>
        <div className="card">
          <div className="eyebrow">Sesgos con hallazgo respaldado</div>
          <div className="stat">{supported} de {rows.length}</div>
          <div className="small muted">Cada uno se verifica con los datos; los no verificables se explican abajo.{explained > 0 ? ` ${explained} con brecha que desaparece al controlar por los factores declarados.` : ""}</div>
        </div>
        <div className="card">
          <div className="eyebrow">Cómo leer este informe</div>
          <p className="small" style={{ marginTop: 4 }}>Son <strong>indicios</strong>, no pruebas de discriminación. Cada umbral es una convención y se muestra con su fuente.</p>
        </div>
      </section>

      <Dictamen governance={report.governance} tension={rows.some((r) => r.verdict === "explained_by_factors")} dataset={session.dataset} />

      <Coordinacion coordination={report.coordination} />

      <Tiempos timings={report.timings} />

      <ProfileCard profile={report.profile} />

      <section className="stack">
        <div className="row" style={{ alignItems: "baseline" }}>
          <h2 style={{ fontSize: 24 }}>Detección y mitigación de sesgos</h2>
          <span className="small muted">La Capa 1 sospecha, la Capa 2 verifica con los datos</span>
        </div>
        {rows.map((row) => <BiasCard key={row.bias_type} row={row} findings={findings} onDetail={onDetail} />)}
        {mitigation ? <MitigationCard finding={mitigation} /> : (
          <article className="todo stack" style={{ gap: 8 }}>
            <div className="row between">
              <h3 style={{ color: "var(--green-dark)" }}>Mitigación sugerida</h3>
              <span className="tag green">Módulo desconectado</span>
            </div>
            <p className="small">El módulo de mitigación está desconectado en esta corrida; se conecta en el panel «Módulos opcionales».</p>
          </article>
        )}
      </section>

      <section className="stack">
        <h2 style={{ fontSize: 24 }}>Privacidad y anonimización</h2>
        {privacy.length === 0 && <p className="muted">No se ejecutó la verificación de privacidad.</p>}
        {privacy.map((f) => f.agent === "MINIMIZATION_AGENT" ? <MinimizationCard key={f.agent} finding={f} onDetail={onDetail} /> : <PrivacyCard key={f.agent} finding={f} onDetail={onDetail} />)}
        <p className="small muted">Fuera del alcance: verificar técnicas de anonimización aplicadas y privacidad diferencial (son propiedades del procedimiento de publicación, no de un archivo).</p>
      </section>

      <section className="stack">
        <h2 style={{ fontSize: 24 }}>Módulos opcionales de privacidad</h2>
        <p className="small muted">Sensibilidad a los cuasi-identificadores, diversidad-l y simulación de anonimización. Alcance limitado y sin validación publicada; no entran al dictamen, al ICA ni al TCD.</p>
        {privacyModules.length === 0 && <p className="muted">Los módulos opcionales de privacidad están desconectados en esta corrida; se conectan en el panel «Módulos opcionales».</p>}
        {privacyModules.map((f) => <PrivacyModuleCard key={f.agent} finding={f} onDetail={onDetail} />)}
      </section>

      <section className="stack">
        <h2 style={{ fontSize: 24 }}>Explicabilidad y gobernanza</h2>
        <p className="small muted">Módulos opcionales de alcance limitado: documentación y trazabilidad del dataset, y comprobación de declaraciones. No explican modelos ni verifican cumplimiento.</p>
        {moduleFindings.length === 0 && <p className="muted">Los módulos opcionales están desconectados en esta corrida; se conectan en el panel «Módulos opcionales».</p>}
        {moduleFindings.map((f) => <ModuleCard key={f.agent} finding={f} onDetail={onDetail} />)}
      </section>
    </main>
  );
}
