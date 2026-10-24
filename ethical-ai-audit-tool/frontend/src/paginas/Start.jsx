import React, { useEffect, useRef, useState } from "react";
import { api } from "../servicios/api.js";

export default function Start({ onOpen }) {
  const [datasets, setDatasets] = useState(null);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const fileInput = useRef(null);

  const load = () => api.datasets().then(setDatasets).catch((e) => setError(e.message));
  useEffect(() => {
    load();
    api.health().then(setHealth).catch(() => setError("No se pudo conectar con el servidor local."));
  }, []);

  const open = async (name) => {
    setBusy(name);
    setError("");
    try {
      await onOpen(name);
    } catch (e) {
      setError(e.message);
      setBusy("");
    }
  };

  const upload = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setError("");
    try {
      const { name } = await api.upload(file);
      await load();
      await open(name);
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <main className="page" style={{ maxWidth: 820 }}>
      <div>
        <h1 style={{ fontSize: 34, marginBottom: 6 }}>Auditoría ética de datos</h1>
        <p className="muted">
          Revisa un dataset antes de entrenar un modelo: sospecha sesgos a partir de lo que declaras, los verifica con los datos y
          evalúa el riesgo de reidentificación. Los resultados son indicios, no pruebas de discriminación.
        </p>
      </div>

      {health && !health.chat_enabled && (
        <div className="notice">
          El chat con el asistente no está disponible (falta GOOGLE_API_KEY). Puedes declarar el contexto con el formulario y ejecutar la
          auditoría igual.
        </div>
      )}
      {error && <div className="error" role="alert">{error}</div>}

      <section className="card stack">
        <h2 style={{ fontSize: 22 }}>Elige un dataset</h2>
        {datasets === null && <p className="muted">Cargando…</p>}
        {datasets?.length === 0 && <p className="muted">No hay archivos CSV en la carpeta datos/conjuntos/. Sube uno.</p>}
        <ul className="dataset-list">
          {datasets?.map((d) => (
            <li key={d.name} className="dataset-item">
              <div>
                <strong>{d.name}</strong> <span className="muted small">· {d.size_kb} KB</span>
              </div>
              <button type="button" className="btn primary" disabled={!!busy} onClick={() => open(d.name)}>
                {busy === d.name ? "Abriendo…" : "Abrir"}
              </button>
            </li>
          ))}
        </ul>
        <div className="row foot-row">
          <input ref={fileInput} type="file" accept=".csv" onChange={upload} hidden aria-label="Subir un archivo CSV" />
          <button type="button" className="btn ghost" onClick={() => fileInput.current?.click()}>Subir un CSV</button>
          <span className="muted small">El archivo se queda en tu equipo (carpeta datos/auditorias_guardadas/subidas).</span>
        </div>
      </section>
    </main>
  );
}
