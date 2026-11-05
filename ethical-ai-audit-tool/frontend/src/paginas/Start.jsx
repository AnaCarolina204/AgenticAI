import React, { useEffect, useRef, useState } from "react";
import { api } from "../servicios/api.js";

export default function Start({ onOpen }) {
  const [health, setHealth] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [over, setOver] = useState(false);
  const fileInput = useRef(null);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setError("No se pudo conectar con el servidor local."));
  }, []);

  const send = async (file) => {
    if (!file) return;
    setError("");
    setBusy(true);
    try {
      const { name } = await api.upload(file);
      await onOpen(name);
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  };

  const drop = (event) => {
    event.preventDefault();
    setOver(false);
    send(event.dataTransfer.files?.[0]);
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
        <h2 style={{ fontSize: 22 }}>Sube tu dataset</h2>
        <input ref={fileInput} type="file" accept=".csv" onChange={(e) => send(e.target.files?.[0])} hidden aria-label="Subir un archivo CSV" />
        <div
          className={`dropzone ${over ? "over" : ""}`}
          role="button"
          tabIndex={0}
          onClick={() => !busy && fileInput.current?.click()}
          onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && !busy && fileInput.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={drop}
        >
          <strong>{busy ? "Subiendo…" : "Arrastra aquí tu archivo CSV o haz clic para elegirlo"}</strong>
          <span className="muted small">Un archivo .csv de hasta 50 MB, con los nombres de columna en la primera fila.</span>
        </div>
        <p className="muted small">
          La codificación y el separador se detectan solos. El archivo se queda en tu equipo (carpeta datos/auditorias_guardadas/subidas);
          el modelo de lenguaje no recibe las filas.
        </p>
      </section>
    </main>
  );
}
