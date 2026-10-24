import React from "react";
import { STATUS } from "../etiquetas.js";

export function Logo() {
  return (
    <svg width="34" height="34" viewBox="0 0 34 34" role="img" aria-label="Logotipo">
      <circle cx="17" cy="17" r="16" fill="#2F5D3A" />
      <path d="M10 22c0-7 5-11 13-11 0 8-4 13-11 13" fill="none" stroke="#F3ECDD" strokeWidth="2" strokeLinecap="round" />
      <path d="M10 24l7-7" stroke="#F3ECDD" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export function StatusChip({ status, label }) {
  const info = STATUS[status] || { label: label || "Pendiente", tone: "pending" };
  return (
    <span className={`chip ${info.tone}`}>
      {status === "SUPPORTED" && (
        <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
          <path d="M2.5 7.5l3 3 6-7" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )}
      {label || info.label}
    </span>
  );
}

export function DeclDot({ state }) {
  if (state === "done") {
    return (
      <svg className="dot" viewBox="0 0 20 20" role="img" aria-label="Confirmada">
        <circle cx="10" cy="10" r="9" fill="#2F5D3A" />
        <path d="M6 10.5l3 3 5-6" fill="none" stroke="#FBF7EC" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  if (state === "missing") {
    return (
      <svg className="dot" viewBox="0 0 20 20" role="img" aria-label="Falta">
        <circle cx="10" cy="10" r="8.2" fill="none" stroke="#8A6A1F" strokeWidth="1.8" strokeDasharray="3 3" />
      </svg>
    );
  }
  return (
    <svg className="dot" viewBox="0 0 20 20" role="img" aria-label="Opcional">
      <circle cx="10" cy="10" r="8.2" fill="none" stroke="#B8AB8A" strokeWidth="1.8" />
    </svg>
  );
}

export const show = (value) => (Array.isArray(value) ? value.join(", ") : String(value));

export const pct = (x) => `${(x * 100).toFixed(1).replace(".", ",")} %`;
export const num = (x, digits = 2) => Number(x).toFixed(digits).replace(".", ",");
