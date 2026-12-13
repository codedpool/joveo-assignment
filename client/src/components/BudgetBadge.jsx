/** What the project has used so far, so nobody is surprised by a limit. */
export default function BudgetBadge({ budget }) {
  if (!budget) return null;
  const { adzuna, llm } = budget;
  return (
    <dl className="flex gap-6 text-sm text-slate" aria-label="Usage so far">
      <div>
        <dt className="inline">Job searches </dt>
        <dd className="inline font-medium text-ink">{adzuna.used} of {adzuna.cap}</dd>
      </div>
      <div>
        <dt className="inline">Model spend </dt>
        <dd className="inline font-medium text-ink">${llm.spent_usd.toFixed(2)} of ${llm.cap_usd.toFixed(2)}</dd>
      </div>
    </dl>
  );
}
