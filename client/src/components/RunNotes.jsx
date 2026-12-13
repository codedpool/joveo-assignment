/** Everything the reader needs to judge how the brief was produced. */
export default function RunNotes({ notes }) {
  const request = Object.entries(notes.request || {}).filter(([, v]) => v);
  return (
    <details className="rounded-lg border border-rule bg-paper p-5">
      <summary className="cursor-pointer text-lg font-medium">How this brief was made</summary>
      <dl className="mt-5 space-y-4 text-[0.95rem]">
        <Row label="Request">{request.map(([k, v]) => `${k}: ${v}`).join(", ")}</Row>
        <Row label="Questions asked">
          {notes.questions_and_answers.length ? (
            <ul className="space-y-1">
              {notes.questions_and_answers.map((qa, i) => (
                <li key={i}>{qa.question} <span className="text-slate">Answer: {qa.answer}</span></li>
              ))}
            </ul>
          ) : "None, the request was clear."}
        </Row>
        {notes.plan && (
          <Row label="Search">
            {notes.plan.title_variants.join(", ")} in {notes.plan.location || notes.plan.country.toUpperCase()} ({notes.plan.country.toUpperCase()}), last {notes.plan.max_days_old} days
          </Row>
        )}
        <Row label="Postings">
          {notes.postings_fetched} fetched, {notes.duplicates_removed} duplicates removed, {notes.postings_analysed} analysed, {notes.broaden_retries_used} broadening retries
        </Row>
        {notes.assumptions.length > 0 && <Row label="Assumptions"><List items={notes.assumptions} /></Row>}
        {notes.warnings.length > 0 && <Row label="Warnings"><List items={notes.warnings} /></Row>}
        <Row label="Models">{notes.models_used.join(", ")}</Row>
      </dl>
    </details>
  );
}

function Row({ label, children }) {
  return (
    <div className="grid gap-1 sm:grid-cols-[9rem_1fr]">
      <dt className="text-slate">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function List({ items }) {
  return <ul className="list-disc pl-5 space-y-1">{items.map((t, i) => <li key={i}>{t}</li>)}</ul>;
}
