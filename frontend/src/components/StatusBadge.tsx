type BadgeTone = "positive" | "warning" | "negative" | "neutral";

interface StatusBadgeProps {
  tone: BadgeTone;
  children: string;
}

export default function StatusBadge({ tone, children }: StatusBadgeProps) {
  return <span className={`status-badge status-badge--${tone}`}>{children}</span>;
}
