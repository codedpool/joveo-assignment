const STEPS = [
  { title: "It reads the market", body: "Live postings are fetched, de-duplicated and filtered to the role you asked for." },
  { title: "It asks when unsure", body: "A vague request such as “Engineer, Texas” pauses for one or two questions, not a guess." },
  { title: "You approve the plan", body: "See the searches it intends to run and edit them before anything is fetched." },
  { title: "You get a brief", body: "Pay, skills and outlook, each number tagged with how much evidence stands behind it." },
];

/** Below the hero: what happens after you press the button. This really is a sequence. */
export default function Method() {
  return (
    <section aria-labelledby="method-title" className="relative px-6 sm:px-10 py-20 sm:py-28">
      <div className="mx-auto max-w-5xl">
        <h2 id="method-title" className="font-display text-3xl sm:text-4xl font-medium max-w-xl">
          Numbers from the postings, words from the model.
        </h2>
        <ol className="mt-12 grid gap-x-10 gap-y-10 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((s, i) => (
            <li key={s.title} className="border-t border-ink/20 pt-5">
              <span className="font-display text-sm italic text-trail">{i + 1}</span>
              <h3 className="mt-2 text-lg font-medium">{s.title}</h3>
              <p className="mt-2 text-slate leading-relaxed">{s.body}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
