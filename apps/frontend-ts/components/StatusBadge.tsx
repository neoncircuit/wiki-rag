/** Visual tone for a compact status label. */
export type StatusTone = "ok" | "pending" | "error" | "later" | "neutral";

type StatusBadgeProps = {
  tone: StatusTone;
  label: string;
};

const TONE_CLASS: Record<StatusTone, string> = {
  ok: "status-badge status-badge-ok",
  pending: "status-badge status-badge-pending",
  error: "status-badge status-badge-error",
  later: "status-badge status-badge-later",
  neutral: "status-badge status-badge-neutral",
};

/**
 * Compact status label for health, availability, and later-sprint markers.
 *
 * @param props - Badge props.
 * @param props.tone - Color treatment for the current state.
 * @param props.label - Short status text.
 * @returns Status badge element.
 */
export function StatusBadge({ tone, label }: StatusBadgeProps): React.JSX.Element {
  return <span className={TONE_CLASS[tone]}>{label}</span>;
}
