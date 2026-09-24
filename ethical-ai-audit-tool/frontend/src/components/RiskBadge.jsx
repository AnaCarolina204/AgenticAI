const COLORS = {
  LOW: { bg: "#0ca30c", fg: "#ffffff" },
  MEDIUM: { bg: "#fab219", fg: "#1a1a1a" },
  HIGH: { bg: "#ec835a", fg: "#1a1a1a" },
  CRITICAL: { bg: "#d03b3b", fg: "#ffffff" },
};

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
