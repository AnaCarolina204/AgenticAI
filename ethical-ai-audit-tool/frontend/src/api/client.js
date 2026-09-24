const BASE_URL = "http://localhost:8000";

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
  if (res.status === 204) return null;
  return res.json();
}

export async function health() {
  return request("/api/health");
}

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

export async function demoDataset() {
  return request("/api/datasets/demo", { method: "POST" });
}

export async function getQuality(datasetId) {
  return request(`/api/quality/${datasetId}`, { method: "POST" });
}

export async function getConfigDefaults() {
  return request("/api/config/defaults");
}

export async function runAudit(datasetId, datasetMetadata) {
  return request(`/api/audit/${datasetId}`, {
    method: "POST",
    body: JSON.stringify({ dataset_metadata: datasetMetadata }),
  });
}

export async function chatSummary(finalReport) {
  return request("/api/chat/summary", {
    method: "POST",
    body: JSON.stringify({ final_report: finalReport }),
  });
}

export async function chatGeneral(question) {
  return request("/api/chat/general", {
    method: "POST",
    body: JSON.stringify({ question }),
  });
}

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
