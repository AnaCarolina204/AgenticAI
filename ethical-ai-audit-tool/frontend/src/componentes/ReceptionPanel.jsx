import React, { useRef, useState } from "react";
import { api } from "../servicios/api.js";

// Recepción del dataset: qué tan completa llegó la ficha (columnas, origen, antecedentes, limpieza). No juzga el contenido: solo muestra qué se declaró y qué falta.
export default function ReceptionPanel({ session, onLoaded }) {
  const reception = session.reception;
  const input = useRef(null);
  const [problems, setProblems] = useState([]);
  const [error, setError] = useState("");

  const choose = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setError("");
    setProblems([]);
    try {
      const result = await api.loadFicha(session.id, JSON.parse(await file.text()));
      if (!result.ok) setProblems(result.reception?.errores || [result.reason]);
      await onLoaded();
    } catch (e) {
      setError(e instanceof SyntaxError ? "El archivo no es un JSON válido." : e.message);
    }
  };

  const c = reception?.completitud;
  return (
    <section className="card stack">
      <div>
        <h2 style={{ fontSize: 17 }}>Ficha del dataset</h2>
        <p className="muted small">Documentación que llega con el archivo: qué significa cada columna, de dónde salen los datos, antecedentes y limpieza. Lo que falta queda «sin declarar»; el sistema no lo completa.</p>
      </div>
      {reception?.presente && c ? (
        <ul className="small" style={{ margin: 0, paddingLeft: 18 }}>
          <li>Columnas descritas: {c.columnas[0]} de {c.columnas[1]}</li>
          <li>Preguntas de origen respondidas: {c.origen[0]} de {c.origen[1]}</li>
          <li>Antecedentes documentados: {c.antecedentes ? "declarados" : "sin declarar"}</li>
          <li>Limpieza aplicada: {c.limpieza ? "declarada" : "sin declarar"}</li>
        </ul>
      ) : (
        <p className="small">No se entregó la ficha, y sin ella no se analiza el contexto. Cárgala aquí (junto al CSV debe venir mi_dataset.ficha.json).</p>
      )}
      {reception?.sin_declarar?.length > 0 && reception.presente && <p className="muted small">Sin declarar: {reception.sin_declarar.join("; ")}.</p>}
      {reception?.pendientes?.length > 0 && reception.presente && (
        <div className="small" style={{ color: "#6b5518" }}>
          Falta para poder auditar (puedes escribir «no sé», pero no dejarlo vacío):
          <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>{reception.pendientes.slice(0, 8).map((p) => <li key={p}>{p}</li>)}</ul>
          {reception.pendientes.length > 8 && <span>…y {reception.pendientes.length - 8} más.</span>}
        </div>
      )}
      {reception?.avisos?.map((a) => <p key={a} className="muted small">⚠ {a}</p>)}
      {problems.length > 0 && (
        <div className="small" role="alert" style={{ color: "#6a2a1c" }}>
          La ficha no se aplicó:
          <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>{problems.map((p) => <li key={p}>{p}</li>)}</ul>
        </div>
      )}
      {error && <p className="small" role="alert" style={{ color: "#6a2a1c" }}>{error}</p>}
      <input ref={input} type="file" accept=".json,application/json" onChange={choose} hidden />
      <button type="button" className="btn ghost" onClick={() => input.current?.click()}>{reception?.presente ? "Cargar otra ficha" : "Cargar ficha (.json)"}</button>
    </section>
  );
}
