import { useRef, useState } from "react";
import ConfigPanel from "./ConfigPanel";

const WELCOME_MESSAGE = {
  role: "assistant",
  content:
    "Hola, soy el asistente de Verdata. Soy un auditor, no un corrector: " +
    "reviso tu dataset y tus decisiones de modelado en 4 pilares éticos " +
    "(equidad, privacidad, accountability y transparencia) de forma " +
    "determinística y reproducible. Nunca modifico tus datos automáticamente " +
    "— las decisiones siempre las toma una persona. Para empezar, adjunta un " +
    "CSV o usa el dataset de ejemplo.",
};

export default function ChatPanel({
  messages,
  onSendMessage,
  onFileSelected,
  onUseDemo,
  loadingDataset,
  showConfigPanel,
  configPanelProps,
  onExportReport,
  hasFinalReport,
  qualityColumns,
}) {
  const [input, setInput] = useState("");
  const [expanded, setExpanded] = useState({});
  const fileInputRef = useRef(null);

  const allMessages = messages.length === 0 ? [WELCOME_MESSAGE] : messages;

  const handleSend = () => {
    const trimmed = input.trim();
    if (!trimmed) return;
    onSendMessage(trimmed);
    setInput("");
  };

  const toggleExpand = (key) => setExpanded((e) => ({ ...e, [key]: !e[key] }));

  const imputationSuggestions = (qualityColumns || [])
    .filter((c) => c.imputation_suggestion && c.imputation_suggestion !== "N/A")
    .map((c) => `• ${c.column}: ${c.imputation_suggestion}`)
    .join("\n");

  const outlierSuggestions = (qualityColumns || [])
    .filter((c) => c.outlier_suggestion && c.outlier_suggestion !== "N/A")
    .map((c) => `• ${c.column}: ${c.outlier_suggestion}`)
    .join("\n");

  return (
    <div className="chat-panel">
      <div className="chat-messages">
        {allMessages.map((m, idx) => (
          <div key={idx} className={`chat-bubble chat-bubble--${m.role}`}>
            <div className="chat-bubble-content">{m.content}</div>
          </div>
        ))}

        {hasFinalReport && (
          <div className="chat-actions">
            <button
              className="btn-outline"
              onClick={() => toggleExpand("imputation")}
            >
              Ver sugerencias de imputación
            </button>
            <button
              className="btn-outline"
              onClick={() => toggleExpand("outliers")}
            >
              Ver sugerencias de outliers
            </button>
            <button className="btn-outline" onClick={onExportReport}>
              Exportar informe (JSON)
            </button>
          </div>
        )}
        {expanded.imputation && (
          <div className="chat-bubble chat-bubble--assistant">
            <pre className="chat-bubble-content">
              {imputationSuggestions || "No se detectaron nulos relevantes."}
            </pre>
          </div>
        )}
        {expanded.outliers && (
          <div className="chat-bubble chat-bubble--assistant">
            <pre className="chat-bubble-content">
              {outlierSuggestions || "No se detectaron outliers relevantes."}
            </pre>
          </div>
        )}

        {showConfigPanel && <ConfigPanel {...configPanelProps} />}
      </div>

      <div className="chat-input-bar">
        <button
          className="btn-icon"
          title="Adjuntar CSV"
          onClick={() => fileInputRef.current?.click()}
          disabled={loadingDataset}
        >
          📎
        </button>
        <input
          ref={fileInputRef}
          type="file"
          accept=".csv"
          style={{ display: "none" }}
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) onFileSelected(file);
            e.target.value = "";
          }}
        />
        <button
          className="btn-outline btn-demo"
          onClick={onUseDemo}
          disabled={loadingDataset}
        >
          {loadingDataset ? "Cargando…" : "Usar dataset de ejemplo"}
        </button>
        <input
          type="text"
          className="chat-input"
          placeholder="Escribe tu pregunta…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") handleSend();
          }}
        />
        <button className="btn-pill" onClick={handleSend}>
          Enviar
        </button>
      </div>
    </div>
  );
}
