import React, { useEffect, useState } from "react";
import { api } from "../servicios/api.js";

// Preguntas frecuentes con respuestas FIJAS (no pasan por el modelo): no gastan cuota y no cambian de una vez a otra.
export default function FaqPanel() {
  const [items, setItems] = useState([]);
  useEffect(() => {
    api.faq().then((r) => setItems(r.faq || [])).catch(() => setItems([]));
  }, []);
  if (!items.length) return null;
  return (
    <section className="card">
      <h2 style={{ fontSize: 17, marginBottom: 4 }}>Cómo funciona</h2>
      <p className="muted small" style={{ marginBottom: 12 }}>Respuestas fijas, escritas por las autoras: no las genera el modelo.</p>
      <div className="stack" style={{ gap: 8 }}>
        {items.map((item) => (
          <details key={item.id}>
            <summary><strong>{item.pregunta}</strong></summary>
            <p style={{ margin: "6px 0 2px" }}>{item.respuesta}</p>
            <p className="muted small">Documentado en: {item.donde}</p>
          </details>
        ))}
      </div>
    </section>
  );
}
