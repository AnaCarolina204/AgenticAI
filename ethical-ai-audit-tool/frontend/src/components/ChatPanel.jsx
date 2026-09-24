import { useRef, useState } from "react";
import ConfigPanel from "./ConfigPanel";

// Mensaje de bienvenida "virtual": NO se agrega al arreglo `messages` de
// App.jsx (no pasa por pushMessage ni se persiste en sesiones), sino que se
// inyecta solo para el renderizado cuando la conversación está vacía (ver
// `allMessages` más abajo). Esto evita que quede grabado como parte del
// historial que se envía al backend en chatReport (el LLM no necesita ver
// este texto fijo cada vez) y evita duplicarlo si el usuario recarga o
// cambia de sesión.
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

/**
 * ChatPanel — panel central de la app: es la superficie principal del flujo
 * "chat-first" (subir dataset → diagnóstico de calidad → configurar mapeo de
 * columnas → ejecutar auditoría → resumen auto-posteado → preguntas libres).
 * Todo ese flujo vive visualmente como una conversación continua, en vez de
 * como pantallas/wizard separadas.
 *
 * Props (cada una corresponde a una pieza distinta del flujo en App.jsx):
 * - messages: historial de la conversación como `{ role, content }[]`
 *   (mismo formato que espera el backend en /api/chat/report), lo que
 *   permite renderizar cada turno directamente sin transformarlo.
 * - onSendMessage: callback invocado con el texto que el usuario escribió en
 *   el input libre; App.jsx decide ahí si enruta a chatReport o chatGeneral
 *   según si ya existe un informe final.
 * - onFileSelected / onUseDemo: disparan la carga de un dataset propio (CSV)
 *   o del dataset de ejemplo, respectivamente; son el punto de entrada del
 *   flujo completo.
 * - loadingDataset: booleano que deshabilita los controles de carga mientras
 *   se sube/analiza el dataset, para evitar que el usuario dispare cargas
 *   concurrentes.
 * - showConfigPanel: controla si se debe insertar el ConfigPanel dentro del
 *   hilo de chat — solo aplica una vez que ya hay un dataset cargado
 *   (dataset.datasetId truthy en App.jsx), ya que antes no hay columnas que
 *   mapear.
 * - configPanelProps: objeto que se hace spread directo sobre <ConfigPanel />;
 *   se arma en App.jsx para no tener que declarar aquí cada prop individual
 *   del formulario de configuración (columnas, valores por defecto, handler
 *   de submit, estado de envío, error, etc.).
 * - onExportReport: descarga el informe final como JSON; solo tiene sentido
 *   una vez completada la auditoría.
 * - hasFinalReport: controla la aparición de los botones de acciones
 *   posteriores a la auditoría (ver sugerencias de imputación/outliers,
 *   exportar informe).
 * - qualityColumns: el detalle de calidad por columna (del diagnóstico
 *   previo a la auditoría), usado únicamente para armar las sugerencias de
 *   imputación y de outliers que se muestran bajo demanda.
 */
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
  // Texto del input libre de chat (controlado); vive local a este
  // componente porque es un detalle de edición transitorio que App.jsx no
  // necesita conocer hasta que el usuario presiona "Enviar".
  const [input, setInput] = useState("");
  // Estado de expandido/colapsado de los bloques de "sugerencias" (por
  // clave: "imputation" | "outliers"), también puramente de UI local.
  const [expanded, setExpanded] = useState({});
  // Ref al <input type="file"> oculto: se usa para simular el click del
  // selector de archivos nativo desde el botón con el ícono de clip (📎),
  // en vez de exponer directamente el input feo del navegador.
  const fileInputRef = useRef(null);

  // Si todavía no hay ningún mensaje real (conversación recién iniciada),
  // se muestra el mensaje de bienvenida fijo; en cuanto exista al menos un
  // mensaje real, ya no se vuelve a mostrar (ver comentario junto a
  // WELCOME_MESSAGE sobre por qué este mensaje nunca entra al estado real).
  const allMessages = messages.length === 0 ? [WELCOME_MESSAGE] : messages;

  // Envía el contenido del input de chat libre. Ignora envíos vacíos o solo
  // con espacios (trim) para no generar mensajes de usuario en blanco en el
  // historial ni disparar una llamada de chat innecesaria al backend.
  const handleSend = () => {
    const trimmed = input.trim();
    if (!trimmed) return;
    onSendMessage(trimmed);
    setInput("");
  };

  // Alterna la visibilidad de un bloque de sugerencias expandible por clave.
  const toggleExpand = (key) => setExpanded((e) => ({ ...e, [key]: !e[key] }));

  // Arma, a partir del detalle de calidad por columna, un bloque de texto
  // con las sugerencias de imputación de nulos. Se filtran las columnas sin
  // sugerencia real ("N/A" o vacío) para no mostrar ruido; el resultado es
  // un string ya formateado en viñetas listo para mostrarse en un <pre>.
  const imputationSuggestions = (qualityColumns || [])
    .filter((c) => c.imputation_suggestion && c.imputation_suggestion !== "N/A")
    .map((c) => `• ${c.column}: ${c.imputation_suggestion}`)
    .join("\n");

  // Igual que arriba pero para sugerencias de tratamiento de outliers.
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

        {/* El panel de configuración se renderiza DENTRO del hilo de
            mensajes (no aparte, como un modal) para reforzar la metáfora de
            "chat-first": es un paso más de la conversación, no una pantalla
            separada del flujo. */}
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
        {/* Input de archivo real, oculto vía CSS: se dispara programáticamente
            desde el botón 📎 (fileInputRef.current.click()). Solo acepta
            .csv porque es el único formato que el backend de auditoría sabe
            parsear. Se resetea `e.target.value = ""` después de leer el
            archivo para que seleccionar el MISMO archivo dos veces seguidas
            vuelva a disparar el evento onChange (el navegador no dispara
            "change" si el valor del input no cambia). */}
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
