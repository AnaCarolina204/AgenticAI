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

// Formatea la marca de tiempo que se muestra junto a cada auditoría en la
// lista de "Auditorías recientes" del Sidebar. Si la fecha es de hoy se
// muestra la hora (más útil para distinguir sesiones recientes de la misma
// jornada); si es de otro día, se usa la fecha completa localizada, ya que
// a esa distancia la hora exacta deja de ser lo relevante.
function timeLabel(date) {
  const now = new Date();
  const isToday = date.toDateString() === now.toDateString();
  const hh = String(date.getHours()).padStart(2, "0");
  const mm = String(date.getMinutes()).padStart(2, "0");
  return isToday ? `hoy ${hh}:${mm}` : date.toLocaleDateString();
}

// Estado inicial/neutro de "dataset activo". Se usa tanto al montar la app
// como al iniciar una auditoría nueva (handleNewAudit), para asegurar que
// todas las claves relacionadas con un dataset (id, columnas, calidad,
// informe final, defaults de config) se reseteen juntas y de forma
// consistente, evitando dejar residuos de un dataset anterior a medio
// resetear.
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

/**
 * App — componente raíz que orquesta todo el flujo chat-first de la
 * herramienta de auditoría ética:
 *   subir dataset (o usar el de ejemplo)
 *     -> diagnóstico automático de calidad de datos
 *       -> el asistente resume el diagnóstico como mensaje de chat
 *         -> el usuario configura el mapeo de columnas (ConfigPanel)
 *           -> se ejecuta la auditoría ética determinística (runAudit)
 *             -> el asistente auto-postea un resumen del informe (LLM)
 *               -> el usuario puede seguir preguntando libremente (chat)
 *
 * App.jsx no renderiza casi ninguna UI propia: es el "cerebro" que mantiene
 * todo el estado compartido entre los tres paneles (Sidebar, ChatPanel,
 * ResultsPanel) y coordina las llamadas a la API del backend (api/client.js)
 * según en qué paso del flujo se encuentre el usuario.
 */
export default function App() {
  // `sessions`: historial de auditorías realizadas en esta sesión de
  // navegador (no persiste a un backend/DB — vive solo en memoria del
  // cliente), consumido por Sidebar para permitir volver a una auditoría
  // anterior sin repetir todo el flujo.
  const [sessions, setSessions] = useState([]);
  // id del dataset cuya sesión está actualmente resaltada como "activa" en
  // el Sidebar (no necesariamente el dataset en pantalla si el usuario
  // acaba de empezar una auditoría nueva que aún no se ha guardado).
  const [activeSessionId, setActiveSessionId] = useState(null);
  // Historial de la conversación actual, como `{ role, content }[]`. Se usa
  // exactamente esa forma (en vez de, por ejemplo, un arreglo de strings)
  // porque es el formato que espera el backend en POST /api/chat/report
  // (ver api/client.js -> chatReport): así el historial se puede reenviar
  // tal cual al backend sin tener que reconstruirlo en cada llamada.
  const [messages, setMessages] = useState([]);
  // Estado completo del dataset actualmente cargado: id, nombre, si es el
  // dataset demo, columnas y sus valores únicos, resultado del diagnóstico
  // de calidad, informe final de auditoría (si ya se ejecutó) y los
  // defaults de configuración sugeridos por el backend.
  const [dataset, setDataset] = useState(emptyDatasetState());
  // true mientras se sube un archivo o se carga el dataset de ejemplo y se
  // corre el diagnóstico de calidad; deshabilita los controles de carga en
  // ChatPanel para evitar cargas concurrentes.
  const [loadingDataset, setLoadingDataset] = useState(false);
  // Controla si el acordeón de ConfigPanel está expandido. Se abre
  // automáticamente al terminar de cargar un dataset (para guiar al
  // usuario al siguiente paso) y se colapsa automáticamente al completar
  // una auditoría exitosa (ver handleAuditSubmit).
  const [configOpen, setConfigOpen] = useState(false);
  // true mientras la llamada a runAudit está en curso; deshabilita el botón
  // de submit del formulario de configuración.
  const [auditSubmitting, setAuditSubmitting] = useState(false);
  // Mensaje de error de la última ejecución de auditoría fallida, mostrado
  // inline en ConfigPanel.
  const [auditError, setAuditError] = useState(null);

  // Agrega un mensaje al final del historial de chat. Se usa la forma
  // funcional de setMessages (`(m) => [...m, ...]`) en vez de leer
  // `messages` directamente, para evitar perder mensajes si hay múltiples
  // actualizaciones encoladas antes de que React vuelva a renderizar.
  const pushMessage = (role, content) =>
    setMessages((m) => [...m, { role, content }]);

  // Guarda (o actualiza) el snapshot de la sesión actual en la lista lateral
  // de "Auditorías recientes". Un snapshot es una foto congelada de todo lo
  // necesario para poder volver a mostrar esta auditoría más tarde sin
  // volver a llamar al backend: el estado completo del dataset (`state`,
  // incluyendo el finalReport ya resuelto) y el historial de mensajes tal
  // como estaba en ese momento (`messages`, recibido explícitamente como
  // parámetro `msgs` en vez de leerse del estado `messages` del componente,
  // porque en varios de los llamadores se invoca justo después de un
  // pushMessage cuyo efecto aún no se refleja en el `messages` del render
  // actual — por eso se reconstruye manualmente el arreglo esperado antes
  // de llamar a esta función).
  //
  // Se identifica cada snapshot por `ds.datasetId`: si ya existe una sesión
  // para ese dataset (por ejemplo, se vuelve a correr la auditoría sobre el
  // mismo dataset) se reemplaza en el mismo lugar de la lista en vez de
  // duplicarla; si es nuevo, se antepone al principio de la lista para que
  // las auditorías más recientes aparezcan primero.
  const saveSessionSnapshot = (ds, finalReport, msgs) => {
    setSessions((prev) => {
      const existingIdx = prev.findIndex((s) => s.id === ds.datasetId);
      const snapshot = {
        id: ds.datasetId,
        filename: ds.filename,
        isDemo: ds.isDemo,
        timeLabel: timeLabel(new Date()),
        // El nivel de riesgo del snapshot solo existe si ya hay un informe
        // final; se tolera tanto `overall_risk_level` como `risk_level`
        // porque el backend ha usado ambos nombres según la versión/endpoint.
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

  // Paso común tras subir un archivo propio O cargar el dataset de ejemplo:
  // dispara el diagnóstico automático de calidad de datos, intenta obtener
  // defaults de configuración, arma el mensaje de chat con el resumen del
  // diagnóstico, y deja el panel de configuración listo para que el usuario
  // continúe. Se centraliza aquí (en vez de duplicar esta lógica en
  // handleFileSelected y handleUseDemo) porque ambos orígenes de dataset
  // deben pasar exactamente por los mismos pasos posteriores.
  const handleDatasetLoaded = async (datasetId, filename, isDemo, datasetResp) => {
    setLoadingDataset(true);
    setAuditError(null);
    try {
      const qualityResp = await getQuality(datasetId);
      // Tres formas alternativas de obtener la lista de columnas, probadas
      // en orden de preferencia: (1) el campo `columns` explícito de la
      // respuesta de upload/demo si el backend lo entregó, (2) derivarlas
      // del propio diagnóstico de calidad (cada entrada de columna trae su
      // nombre), (3) como último recurso, las claves del mapa de valores
      // únicos por columna. Esta redundancia defensiva evita que la UI se
      // quede sin columnas para poblar ConfigPanel si alguna de las
      // respuestas del backend omite el campo esperado.
      const columns =
        datasetResp?.columns ||
        qualityResp.columns?.map((c) => c.column) ||
        Object.keys(datasetResp?.column_unique_values || {});
      const columnUniqueValues = datasetResp?.column_unique_values || {};

      // Los defaults de configuración son "nice to have", no bloqueantes:
      // si el endpoint falla (p.ej. el backend no tiene defaults para este
      // dataset, o está caído), la auditoría debe poder continuar igual con
      // el usuario completando el formulario a mano, por eso el error se
      // traga localmente en vez de propagarse al catch externo.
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

      // Construye el mensaje de bienvenida/diagnóstico que el asistente
      // "postea" automáticamente en el chat apenas termina de analizar el
      // dataset — es la pieza que le da al flujo su carácter conversacional
      // en vez de mostrar el diagnóstico solo como una tabla fría en
      // ResultsPanel. Se toleran distintos nombres de campo del backend
      // (`row_count`/`n_rows`, `column_count`/`n_columns`) por la misma
      // razón que en ResultsPanel: los distintos endpoints no siempre
      // devuelven exactamente la misma forma.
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
      // Abre automáticamente el panel de configuración: es el siguiente
      // paso obligatorio del flujo y se quiere guiar al usuario hacia él
      // sin que tenga que descubrir el acordeón por su cuenta.
      setConfigOpen(true);
      // Se reconstruye manualmente el arreglo de mensajes esperado (los
      // `messages` previos al render actual + el mensaje que se acaba de
      // postear) en vez de leer el estado `messages` ya actualizado, porque
      // el pushMessage de la línea de arriba actualiza el estado de forma
      // asíncrona/encolada: en este punto del código el valor de
      // `messages` capturado por closure todavía NO incluye ese mensaje.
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

  // Maneja la subida de un CSV propio del usuario (disparado desde el botón
  // de clip en ChatPanel): sube el archivo y, si tiene éxito, delega el
  // resto del pipeline (calidad, defaults, mensaje de resumen) a
  // handleDatasetLoaded.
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

  // Maneja la carga del dataset de ejemplo (botón "Usar dataset de ejemplo"
  // en ChatPanel), pensado para que un usuario nuevo pueda probar todo el
  // flujo de auditoría sin necesitar un CSV propio a la mano.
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

  // Ejecuta la auditoría ética con el mapeo de columnas que el usuario
  // configuró en ConfigPanel, y encadena el resumen automático que el
  // asistente postea al chat. Es el paso central del flujo: convierte el
  // formulario de configuración en el informe final que consumen
  // ResultsPanel.AuditTab y el chat "anclado a informe" (chatReport).
  const handleAuditSubmit = async (formValues) => {
    if (!dataset.datasetId) return;
    setAuditSubmitting(true);
    setAuditError(null);
    try {
      // El formulario mantiene `proxy_feature_columns` como ARREGLO en el
      // estado local (ver ConfigPanel/MultiSelect) porque así es más cómodo
      // de manipular con checkboxes (.includes/.filter). El backend, en
      // cambio, valida ese campo como un string separado por comas — la
      // conversión se hace acá, justo antes de la llamada a la API, para
      // que el resto de la UI (formulario, MultiSelect) nunca tenga que
      // lidiar con el formato de string.
      const payload = {
        ...formValues,
        proxy_feature_columns: Array.isArray(formValues.proxy_feature_columns)
          ? formValues.proxy_feature_columns.join(",")
          : formValues.proxy_feature_columns,
      };
      const resp = await runAudit(dataset.datasetId, payload);
      // El backend a veces envuelve el informe en `final_report` y a veces
      // lo devuelve directamente como el cuerpo de la respuesta; se toleran
      // ambas formas.
      const finalReport = resp.final_report || resp;
      const nextDataset = { ...dataset, finalReport };
      setDataset(nextDataset);
      pushMessage("assistant", "Auditoría ética completada. Generando resumen…");

      // El resumen en lenguaje natural depende de un LLM (chatSummary), que
      // puede fallar de forma independiente de la auditoría misma (que es
      // determinística y ya se completó con éxito en este punto). Por eso
      // se aísla en su propio try/catch: un fallo al generar el resumen NO
      // debe hacer parecer que la auditoría entera falló, solo que el
      // resumen automático no estuvo disponible.
      try {
        const summaryResp = await chatSummary(finalReport);
        const summaryText =
          summaryResp.answer || summaryResp.summary || summaryResp.content || JSON.stringify(summaryResp);
        pushMessage("assistant", summaryText);
        // Igual que en handleDatasetLoaded: se reconstruye el arreglo de
        // mensajes a mano porque los pushMessage anteriores en esta misma
        // función todavía no se reflejan en el `messages` capturado por
        // closure en este punto del código.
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
        // Aquí se guarda el snapshot con los `messages` "viejos" (sin los
        // mensajes recién posteados) de forma deliberada: como el resumen
        // falló, no hay un mensaje de resumen que agregar, y el mensaje de
        // "Generando resumen…"/error ya fue empujado vía pushMessage al
        // estado real, que se reflejará la próxima vez que se guarde un
        // snapshot completo.
        saveSessionSnapshot(nextDataset, finalReport, messages);
      }
      // Colapsa el panel de configuración: ya cumplió su propósito para
      // esta ejecución y deja más espacio visual para el resultado.
      setConfigOpen(false);
    } catch (err) {
      setAuditError(
        err.body?.detail || err.message || "Ocurrió un error al ejecutar la auditoría."
      );
    } finally {
      setAuditSubmitting(false);
    }
  };

  // Maneja una pregunta libre escrita por el usuario en el input de chat.
  // Decide dinámicamente a qué endpoint enrutar según si ya existe un
  // informe de auditoría: con informe, usa el chat "anclado" (chatReport,
  // que recibe el informe completo + historial como contexto); sin informe
  // (dataset aún no auditado, o incluso sin dataset cargado), usa el chat
  // general.
  const handleSendMessage = async (question) => {
    pushMessage("user", question);
    // El historial que se envía al backend incluye el mensaje del usuario
    // que se acaba de escribir (se construye a partir del `messages`
    // capturado por closure + este mensaje nuevo, en vez de esperar a que
    // el pushMessage de arriba se refleje en el estado, por la misma razón
    // de closures asíncronas explicada en saveSessionSnapshot). El `.map`
    // final normaliza cada entrada a exactamente `{ role, content }`
    // (descartando cualquier otra propiedad que pudiera colarse), que es la
    // forma exacta que espera el endpoint /api/chat/report.
    const history = [...messages, { role: "user", content: question }].map((m) => ({
      role: m.role,
      content: m.content,
    }));
    try {
      if (dataset.finalReport) {
        const resp = await chatReport(dataset.finalReport, question, history);
        // El backend puede devolver el texto en `answer` o en `content`
        // según el endpoint; si ninguno está presente (respuesta
        // inesperada), se hace un JSON.stringify como último recurso para
        // no mostrar "undefined" en el chat.
        pushMessage("assistant", resp.answer || resp.content || JSON.stringify(resp));
      } else {
        const resp = await chatGeneral(question);
        pushMessage("assistant", resp.answer || resp.content || JSON.stringify(resp));
      }
    } catch (err) {
      // Caso especial: el backend responde 409 cuando no hay una clave de
      // LLM configurada (el chat con IA depende de un proveedor externo,
      // mientras que la auditoría ética en sí es determinística y no lo
      // necesita). Se traduce a un mensaje explicativo en vez del genérico
      // de error, para dejar claro que es una limitación de configuración
      // del backend y no un fallo de la auditoría ni de la pregunta hecha.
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

  // Descarga el informe final de auditoría como archivo JSON, disparado
  // desde el botón "Exportar informe (JSON)" en ChatPanel. Se construye un
  // Blob en memoria y se simula el click de un <a download> temporal (patrón
  // estándar para forzar una descarga desde JS sin backend), liberando la
  // URL de objeto al final para no dejar fugas de memoria.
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

  // Reinicia el flujo para empezar una auditoría completamente nueva
  // (botón "+ Nueva auditoría" del Sidebar). Deliberadamente NO toca
  // `sessions`: el historial de auditorías previas debe conservarse aunque
  // se comience una nueva desde cero.
  const handleNewAudit = () => {
    setDataset(emptyDatasetState());
    setMessages([]);
    setActiveSessionId(null);
    setConfigOpen(false);
    setAuditError(null);
  };

  // Restaura un snapshot de sesión previamente guardado (clic en el
  // Sidebar): reemplaza tanto el dataset activo como el historial de chat
  // por los que quedaron congelados en ese snapshot, sin necesidad de
  // volver a llamar a ningún endpoint del backend. El panel de
  // configuración se colapsa por defecto al cambiar de sesión, ya que lo
  // más probable es que el usuario quiera ver el resultado, no reconfigurar.
  const handleSelectSession = (sessionId) => {
    const session = sessions.find((s) => s.id === sessionId);
    if (!session) return;
    setDataset(session.state);
    setMessages(session.messages);
    setActiveSessionId(sessionId);
    setConfigOpen(false);
    setAuditError(null);
  };

  // Layout de tres columnas: Sidebar (navegación/historial) - ChatPanel
  // (flujo conversacional central) - ResultsPanel (detalle de datos/informe
  // en pestañas). `showConfigPanel` se activa apenas hay un dataset cargado
  // (independientemente de si ya se auditó o no), para que ConfigPanel
  // pueda mostrarse embebido en el hilo de chat en cuanto haya columnas que
  // mapear. `configPanelProps` se arma como un solo objeto para hacer
  // spread en <ConfigPanel /> dentro de ChatPanel, evitando declarar y
  // pasar cada prop de configuración de forma individual a través de
  // ChatPanel (que de otro modo tendría que reenviar ~9 props solo para
  // pasarlas a un hijo).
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
