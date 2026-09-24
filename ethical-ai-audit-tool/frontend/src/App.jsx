import { useState } from "react";
import Sidebar from "./components/Sidebar";
import ChatPanel from "./components/ChatPanel";
import ResultsPanel from "./components/ResultsPanel";
import {
  demoDataset,
  uploadDataset,
  getQuality,
  getConfigDefaults,
  runAudit,
  chatSummary,
  chatGeneral,
  chatReport,
} from "./api/client";
import "./App.css";

function timeLabel(date) {
  const now = new Date();
  const isToday = date.toDateString() === now.toDateString();
  const hh = String(date.getHours()).padStart(2, "0");
  const mm = String(date.getMinutes()).padStart(2, "0");
  return isToday ? `hoy ${hh}:${mm}` : date.toLocaleDateString();
}

function emptyDatasetState() {
  return {
    datasetId: null,
    filename: null,
    isDemo: false,
    columns: [],
    columnUniqueValues: {},
    quality: null,
    finalReport: null,
    configDefaults: null,
  };
}

export default function App() {
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [dataset, setDataset] = useState(emptyDatasetState());
  const [loadingDataset, setLoadingDataset] = useState(false);
  const [configOpen, setConfigOpen] = useState(false);
  const [auditSubmitting, setAuditSubmitting] = useState(false);
  const [auditError, setAuditError] = useState(null);

  const pushMessage = (role, content) =>
    setMessages((m) => [...m, { role, content }]);

  const saveSessionSnapshot = (ds, finalReport, msgs) => {
    setSessions((prev) => {
      const existingIdx = prev.findIndex((s) => s.id === ds.datasetId);
      const snapshot = {
        id: ds.datasetId,
        filename: ds.filename,
        isDemo: ds.isDemo,
        timeLabel: timeLabel(new Date()),
        riskLevel: finalReport?.overall_risk_level || finalReport?.risk_level || null,
        state: { ...ds, finalReport },
        messages: msgs,
      };
      if (existingIdx >= 0) {
        const copy = [...prev];
        copy[existingIdx] = snapshot;
        return copy;
      }
      return [snapshot, ...prev];
    });
  };

  const handleDatasetLoaded = async (datasetId, filename, isDemo, datasetResp) => {
    setLoadingDataset(true);
    setAuditError(null);
    try {
      const qualityResp = await getQuality(datasetId);
      const columns =
        datasetResp?.columns ||
        qualityResp.columns?.map((c) => c.column) ||
        Object.keys(datasetResp?.column_unique_values || {});
      const columnUniqueValues = datasetResp?.column_unique_values || {};

      let configDefaults = null;
      try {
        configDefaults = await getConfigDefaults();
      } catch {
        configDefaults = null;
      }

      const nextDataset = {
        datasetId,
        filename,
        isDemo,
        columns,
        columnUniqueValues,
        quality: qualityResp,
        finalReport: null,
        configDefaults,
      };
      setDataset(nextDataset);

      const rowCount = qualityResp.row_count ?? qualityResp.n_rows ?? "?";
      const colCount = qualityResp.column_count ?? qualityResp.n_columns ?? "?";
      const nullyColumns = (qualityResp.columns || []).filter(
        (c) => (c.nulls_pct || 0) > 0
      );
      let summary = `Cargué tu dataset de ${rowCount} filas y ${colCount} columnas.`;
      if (nullyColumns.length > 0) {
        summary += ` Encontré ${nullyColumns.length} columna(s) con nulos relevantes: ${nullyColumns
          .map((c) => c.column)
          .join(", ")}.`;
      } else {
        summary += " No encontré nulos relevantes.";
      }
      summary += " Configura el mapeo de columnas abajo para ejecutar la auditoría ética.";
      pushMessage("assistant", summary);
      setConfigOpen(true);
      saveSessionSnapshot(nextDataset, null, [
        ...messages,
        { role: "assistant", content: summary },
      ]);
    } catch (err) {
      pushMessage(
        "assistant",
        `No pude analizar la calidad del dataset (${err.message || "error desconocido"}).`
      );
    } finally {
      setLoadingDataset(false);
    }
  };

  const handleFileSelected = async (file) => {
    setLoadingDataset(true);
    try {
      const resp = await uploadDataset(file);
      await handleDatasetLoaded(resp.dataset_id, resp.filename || file.name, !!resp.is_demo, resp);
    } catch (err) {
      pushMessage(
        "assistant",
        `No pude subir el archivo (${err.message || "error desconocido"}).`
      );
      setLoadingDataset(false);
    }
  };

  const handleUseDemo = async () => {
    setLoadingDataset(true);
    try {
      const resp = await demoDataset();
      await handleDatasetLoaded(
        resp.dataset_id,
        resp.filename || "demo_dataset.csv",
        true,
        resp
      );
    } catch (err) {
      pushMessage(
        "assistant",
        `No pude cargar el dataset de ejemplo (${err.message || "error desconocido"}).`
      );
      setLoadingDataset(false);
    }
  };

  const handleAuditSubmit = async (formValues) => {
    if (!dataset.datasetId) return;
    setAuditSubmitting(true);
    setAuditError(null);
    try {
      const payload = {
        ...formValues,
        proxy_feature_columns: Array.isArray(formValues.proxy_feature_columns)
          ? formValues.proxy_feature_columns.join(",")
          : formValues.proxy_feature_columns,
      };
      const resp = await runAudit(dataset.datasetId, payload);
      const finalReport = resp.final_report || resp;
      const nextDataset = { ...dataset, finalReport };
      setDataset(nextDataset);
      pushMessage("assistant", "Auditoría ética completada. Generando resumen…");

      try {
        const summaryResp = await chatSummary(finalReport);
        const summaryText =
          summaryResp.answer || summaryResp.summary || summaryResp.content || JSON.stringify(summaryResp);
        pushMessage("assistant", summaryText);
        saveSessionSnapshot(nextDataset, finalReport, [
          ...messages,
          { role: "assistant", content: "Auditoría ética completada. Generando resumen…" },
          { role: "assistant", content: summaryText },
        ]);
      } catch (err) {
        pushMessage(
          "assistant",
          `Auditoría completada, pero no pude generar el resumen automático (${
            err.message || "error"
          }).`
        );
        saveSessionSnapshot(nextDataset, finalReport, messages);
      }
      setConfigOpen(false);
    } catch (err) {
      setAuditError(
        err.body?.detail || err.message || "Ocurrió un error al ejecutar la auditoría."
      );
    } finally {
      setAuditSubmitting(false);
    }
  };

  const handleSendMessage = async (question) => {
    pushMessage("user", question);
    const history = [...messages, { role: "user", content: question }].map((m) => ({
      role: m.role,
      content: m.content,
    }));
    try {
      if (dataset.finalReport) {
        const resp = await chatReport(dataset.finalReport, question, history);
        pushMessage("assistant", resp.answer || resp.content || JSON.stringify(resp));
      } else {
        const resp = await chatGeneral(question);
        pushMessage("assistant", resp.answer || resp.content || JSON.stringify(resp));
      }
    } catch (err) {
      if (err.status === 409) {
        pushMessage(
          "assistant",
          "El chat con IA no está disponible porque no hay una clave de modelo configurada en el backend. El resto de la auditoría sigue funcionando con normalidad."
        );
      } else {
        pushMessage(
          "assistant",
          `No pude responder tu pregunta (${err.message || "error desconocido"}).`
        );
      }
    }
  };

  const handleExportReport = () => {
    if (!dataset.finalReport) return;
    const blob = new Blob([JSON.stringify(dataset.finalReport, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${dataset.filename || "informe"}_auditoria.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const handleNewAudit = () => {
    setDataset(emptyDatasetState());
    setMessages([]);
    setActiveSessionId(null);
    setConfigOpen(false);
    setAuditError(null);
  };

  const handleSelectSession = (sessionId) => {
    const session = sessions.find((s) => s.id === sessionId);
    if (!session) return;
    setDataset(session.state);
    setMessages(session.messages);
    setActiveSessionId(sessionId);
    setConfigOpen(false);
    setAuditError(null);
  };

  return (
    <div className="app-shell">
      <Sidebar
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSession={handleSelectSession}
        onNewAudit={handleNewAudit}
      />
      <main className="main-panel">
        <ChatPanel
          messages={messages}
          onSendMessage={handleSendMessage}
          onFileSelected={handleFileSelected}
          onUseDemo={handleUseDemo}
          loadingDataset={loadingDataset}
          showConfigPanel={!!dataset.datasetId}
          hasFinalReport={!!dataset.finalReport}
          qualityColumns={dataset.quality?.columns || dataset.quality?.column_quality || []}
          onExportReport={handleExportReport}
          configPanelProps={{
            columns: dataset.columns,
            columnUniqueValues: dataset.columnUniqueValues,
            defaultsFromConfig: dataset.configDefaults,
            isDemo: dataset.isDemo,
            onSubmit: handleAuditSubmit,
            submitting: auditSubmitting,
            error: auditError,
            open: configOpen,
            onToggleOpen: () => setConfigOpen((o) => !o),
          }}
        />
      </main>
      <ResultsPanel
        filename={dataset.filename}
        isDemo={dataset.isDemo}
        quality={dataset.quality}
        finalReport={dataset.finalReport}
      />
    </div>
  );
}
