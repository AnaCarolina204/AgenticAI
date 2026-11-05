// Cliente de la API local (FastAPI). Los errores del servidor traen `detail` en español: se muestran tal cual.
async function parse(response) {
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* sin cuerpo JSON */
    }
    throw new Error(detail);
  }
  return response.json();
}

const json = (method, body) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const api = {
  health: () => fetch("/api/health").then(parse),
  datasets: () => fetch("/api/datasets").then(parse),
  upload: (file) => {
    const form = new FormData();
    form.append("file", file);
    return fetch("/api/datasets/upload", { method: "POST", body: form }).then(parse);
  },
  createSession: (name) => fetch("/api/sessions", json("POST", { name })).then(parse),
  getSession: (id) => fetch(`/api/sessions/${id}`).then(parse),
  loadFicha: (id, ficha) => fetch(`/api/sessions/${id}/ficha`, json("PUT", ficha)).then(parse),
  proposeTargets: (id, objective) => fetch(`/api/sessions/${id}/target-proposal`, json("POST", { objective })).then(parse),
  column: (id, column) => fetch(`/api/sessions/${id}/columns/${encodeURIComponent(column)}`).then(parse),
  send: (id, text) => fetch(`/api/sessions/${id}/messages`, json("POST", { text })).then(parse),
  confirm: (id, accept) => fetch(`/api/sessions/${id}/confirm`, json("POST", { accept })).then(parse),
  declare: (id, field, value) => fetch(`/api/sessions/${id}/declarations`, json("PUT", { field, value })).then(parse),
  undeclare: (id, field) => fetch(`/api/sessions/${id}/declarations/${field}`, { method: "DELETE" }).then(parse),
  auditPlan: (id) => fetch(`/api/sessions/${id}/audit-plan`).then(parse),
  faq: () => fetch("/api/faq").then(parse),
  setModule: (id, module, enabled) => fetch(`/api/sessions/${id}/modules`, json("PUT", { module, enabled })).then(parse),
  audit: (id) => fetch(`/api/sessions/${id}/audit`, { method: "POST" }).then(parse),
};
