const STYLES = {
  High: "bg-high-soft text-high",
  Medium: "bg-medium-soft text-medium",
  Low: "bg-low-soft text-low",
};

const MEANING = {
  High: "Strong evidence across many postings; safe to share.",
  Medium: "Partial or mixed evidence; share with a caveat.",
  Low: "Thin evidence; directional only.",
};

export function ConfidenceBadge({ level }) {
  return (
    <span
      title={MEANING[level]}
      className={`inline-block rounded-full px-2.5 py-0.5 text-sm font-medium ${STYLES[level] ?? ""}`}
    >
      {level} confidence
    </span>
  );
}

export const barColor = { High: "bg-high", Medium: "bg-medium", Low: "bg-low" };
export { MEANING };
