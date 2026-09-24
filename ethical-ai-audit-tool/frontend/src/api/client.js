// Cliente HTTP delgado hacia el backend FastAPI de la herramienta de
// auditoría ética. Se mantiene sin dependencias externas (fetch nativo) a
// propósito: es un proyecto de tesis y cada función aquí es un mapeo 1:1 con
// un endpoint documentado del backend, así que cualquier cambio de contrato
// del lado Python debe reflejarse editando exactamente una función de este
// archivo.
const BASE_URL = "http://localhost:8000";

/**
 * Helper interno de bajo nivel para llamadas JSON (todas menos la subida de
 * archivo, que necesita FormData/multipart y por eso usa fetch directo más
 * abajo). Centraliza:
 *   - el prefijo de host/puerto del backend,
 *   - el header Content-Type: application/json,
 *   - el manejo uniforme de errores HTTP.
 *
 * Importante para el resto de la app: cuando la respuesta no es 2xx, en vez
 * de solo lanzar un Error genérico, se adjuntan `status` (código HTTP) y
 * `body` (el JSON de error del backend, si el backend logró enviarlo). Esto
 * es lo que permite a App.jsx distinguir, por ejemplo, un 409 "no hay clave
 * de LLM configurada" de cualquier otro fallo, y mostrar mensajes de chat
 * distintos según el caso (ver chatReport/chatGeneral más abajo y su uso en
 * App.handleSendMessage).
 *
 * El try/catch alrededor de `res.json()` para el cuerpo de error es
 * defensivo: si el backend devuelve un error sin cuerpo JSON válido (p.ej.
 * un 500 de un proxy intermedio, o una respuesta vacía), no queremos que
 * falle el propio manejo de errores; en ese caso `err.body` queda en null.
 */
async function request(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = new Error(`Request failed: ${res.status}`);
    err.status = res.status;
    try {
      err.body = await res.json();
    } catch {
      err.body = null;
    }
    throw err;
  }
  // 204 No Content no trae cuerpo: intentar res.json() sobre una respuesta
  // vacía lanzaría un SyntaxError, así que se corta antes explícitamente.
  if (res.status === 204) return null;
  return res.json();
}

/** Chequeo de salud del backend (GET /api/health). No se usa actualmente
 * desde la UI de flujo principal, pero se expone para diagnóstico/futuras
 * pantallas de estado de conexión. */
export async function health() {
  return request("/api/health");
}

/**
 * Sube el CSV elegido por el usuario a POST /api/datasets/upload.
 *
 * No puede usar el helper `request` de arriba porque el body debe viajar
 * como multipart/form-data (un archivo binario), no como JSON: fijar aquí
 * el header Content-Type: application/json rompería la subida, por eso esta
 * función construye su propio fetch con un FormData y deja que el navegador
 * calcule el boundary del multipart automáticamente.
 *
 * Respuesta esperada del backend: un objeto con al menos `dataset_id`,
 * `filename`, `is_demo` y metadata de columnas (`columns` y/o
 * `column_unique_values`) que App.jsx usa para poblar el estado del dataset
 * y los selects de ConfigPanel.
 */
export async function uploadDataset(file) {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE_URL}/api/datasets/upload`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const err = new Error(`Upload failed: ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

/**
 * Carga el dataset de ejemplo precargado en el backend
 * (POST /api/datasets/demo), para que el usuario pueda probar el flujo
 * completo de auditoría sin tener que traer su propio CSV. Devuelve la misma
 * forma de respuesta que uploadDataset (dataset_id, filename, columnas,
 * etc.), lo que permite a App.jsx tratar ambos orígenes de forma uniforme
 * en handleDatasetLoaded.
 */
export async function demoDataset() {
  return request("/api/datasets/demo", { method: "POST" });
}

/**
 * Dispara el diagnóstico de calidad de datos sobre un dataset ya subido
 * (POST /api/quality/:datasetId). Es un paso intermedio obligatorio en el
 * flujo chat-first: ocurre automáticamente justo después de cargar el
 * dataset (upload o demo) y antes de mostrar el panel de configuración de
 * columnas, porque el resumen de calidad (nulos, tipos, duplicados) es lo
 * que el asistente resume en el primer mensaje del chat.
 *
 * Respuesta esperada: métricas globales (row_count/n_rows, column_count/
 * n_columns, quality_score, completeness, duplicate_rows, etc.) y un arreglo
 * `columns` (o `column_quality`) con diagnóstico por columna, consumido por
 * ResultsPanel (SummaryTab/ColumnsTab/FindingsTab) y por ChatPanel para las
 * sugerencias de imputación/outliers.
 */
export async function getQuality(datasetId) {
  return request(`/api/quality/${datasetId}`, { method: "POST" });
}

/**
 * Obtiene valores por defecto para el formulario de configuración de la
 * auditoría (GET /api/config/defaults) — típicamente el mapeo de columnas
 * "canónico" para el dataset de demo, ya que el backend lo conoce de
 * antemano. Se llama de forma best-effort desde App.handleDatasetLoaded: si
 * falla, la auditoría igual puede continuar con el usuario completando el
 * formulario manualmente, por eso el llamador la envuelve en su propio
 * try/catch y tolera un resultado null.
 */
export async function getConfigDefaults() {
  return request("/api/config/defaults");
}

/**
 * Ejecuta la auditoría ética determinística sobre el dataset
 * (POST /api/audit/:datasetId), enviando el mapeo de columnas configurado
 * por el usuario (atributo sensible, outcome, columnas proxy, PII, etc.)
 * envuelto en `dataset_metadata`, tal como lo espera el backend.
 *
 * `datasetMetadata` ya debe llegar aquí con `proxy_feature_columns` como
 * string separado por comas (esa conversión ocurre en
 * App.handleAuditSubmit, justo antes de llamar a esta función) porque el
 * backend valida ese campo como texto plano, no como arreglo JSON.
 *
 * Respuesta esperada: el informe final de auditoría (`final_report`, o el
 * objeto mismo si el backend no lo envuelve), con riesgo general, riesgo por
 * dimensión ética y la lista de hallazgos (`findings`) que consume
 * ResultsPanel.AuditTab.
 */
export async function runAudit(datasetId, datasetMetadata) {
  return request(`/api/audit/${datasetId}`, {
    method: "POST",
    body: JSON.stringify({ dataset_metadata: datasetMetadata }),
  });
}

/**
 * Pide al backend que genere, vía LLM, un resumen en lenguaje natural del
 * informe final de auditoría (POST /api/chat/summary). Se invoca
 * automáticamente justo después de que runAudit() se completa, para que el
 * asistente "postee" un resumen sin que el usuario tenga que preguntar nada
 * — es la pieza que cierra el flujo auto-posteado de la app (subir →
 * diagnóstico → configurar → auditar → resumen automático → preguntas
 * libres).
 *
 * Respuesta esperada: un objeto con el texto del resumen, aunque el backend
 * no siempre usa la misma clave (`answer`, `summary` o `content` según el
 * endpoint/versión); por eso el llamador (App.handleAuditSubmit) prueba las
 * tres antes de caer en un JSON.stringify de último recurso.
 */
export async function chatSummary(finalReport) {
  return request("/api/chat/summary", {
    method: "POST",
    body: JSON.stringify({ final_report: finalReport }),
  });
}

/**
 * Chat de propósito general (POST /api/chat/general), usado cuando el
 * usuario escribe una pregunta libre pero todavía NO existe un informe de
 * auditoría (`dataset.finalReport` es null) — por ejemplo, antes de subir un
 * dataset o mientras solo se ha hecho el diagnóstico de calidad. No recibe
 * historial de conversación porque, sin un informe de referencia, cada
 * pregunta se responde de forma más genérica/aislada.
 */
export async function chatGeneral(question) {
  return request("/api/chat/general", {
    method: "POST",
    body: JSON.stringify({ question }),
  });
}

/**
 * Chat "anclado" al informe de auditoría (POST /api/chat/report), usado una
 * vez que ya existe un `finalReport`: el usuario puede preguntar sobre
 * hallazgos concretos y el backend responde con el informe completo como
 * contexto.
 *
 * `history` se envía como un arreglo de objetos `{ role, content }` porque
 * ese es el formato que el endpoint espera para reconstruir la conversación
 * (equivalente al formato de mensajes de un LLM tipo chat). Por eso
 * App.jsx guarda su estado de mensajes con esa misma forma en vez de, por
 * ejemplo, guardar solo strings: así el historial se puede reenviar tal
 * cual sin tener que transformarlo en cada llamada.
 *
 * Manejo de error especial: si el backend no tiene configurada una clave de
 * LLM, responde 409. Esa función NO atrapa el 409 aquí — lo deja propagar
 * como excepción (con `err.status === 409` gracias al helper `request`) para
 * que sea App.handleSendMessage quien decida cómo comunicarlo al usuario
 * (un mensaje de chat explicando que el chat con IA no está disponible pero
 * que el resto de la auditoría sigue funcionando).
 */
export async function chatReport(finalReport, question, history) {
  return request("/api/chat/report", {
    method: "POST",
    body: JSON.stringify({
      final_report: finalReport,
      question,
      history,
    }),
  });
}
