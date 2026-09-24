// Paleta semáforo (verde/amarillo/naranja/rojo) fija e intencionalmente
// DESACOPLADA de la marca (el verde "brand" de Verdata que se usa en botones,
// acentos, etc. en App.css). Esto es una decisión de corrección, no estética:
// el color de un riesgo ético (LOW/MEDIUM/HIGH/CRITICAL) es información de
// seguridad, y si coincidiera por accidente con el verde corporativo un
// hallazgo CRITICAL nunca debe poder "verse" verde ni confundirse con un
// estado "todo bien". Por eso esta paleta se define aparte y no se deriva de
// variables de tema/branding: cambiar el color de marca en el futuro jamás
// debe alterar accidentalmente el significado de un badge de riesgo.
const COLORS = {
  LOW: { bg: "#0ca30c", fg: "#ffffff" },
  MEDIUM: { bg: "#fab219", fg: "#1a1a1a" },
  HIGH: { bg: "#ec835a", fg: "#1a1a1a" },
  CRITICAL: { bg: "#d03b3b", fg: "#ffffff" },
};

/**
 * RiskBadge — pastilla de color que representa un nivel de riesgo ético.
 *
 * Se reutiliza en toda la app para dar consistencia visual al mismo concepto
 * en distintos contextos: el riesgo de una sesión completa en el Sidebar,
 * la severidad de un hallazgo de calidad de datos en ResultsPanel, el riesgo
 * por dimensión ética (equidad/privacidad/accountability/transparencia) y el
 * riesgo general de la auditoría.
 *
 * Props:
 * - level: string con el nivel de riesgo tal como lo entrega el backend
 *   (p.ej. "LOW", "high", "Critical"). Se normaliza a mayúsculas para no
 *   depender de que el backend sea consistente en el casing.
 * - size: variante visual ("sm" | "md") controlada por CSS, para poder usar
 *   el mismo componente en listas compactas (sidebar, tablas) y en vistas
 *   destacadas (riesgo general de la auditoría).
 *
 * Si el nivel no es reconocido (null, undefined, valor inesperado del
 * backend), se cae en un gris neutro con la etiqueta "N/A" en lugar de
 * fallar o de reutilizar alguno de los colores de riesgo reales — así se
 * evita que un dato faltante se interprete visualmente como "bajo riesgo".
 */
export default function RiskBadge({ level, size = "md" }) {
  const key = (level || "").toString().toUpperCase();
  const colors = COLORS[key] || { bg: "#9aa0a6", fg: "#ffffff" };
  return (
    <span
      className={`risk-badge risk-badge--${size}`}
      style={{ backgroundColor: colors.bg, color: colors.fg }}
    >
      {key || "N/A"}
    </span>
  );
}
