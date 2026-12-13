"use client";

import { useState } from "react";

/** Pause #1: the agent asks 1-3 questions and resumes with the answers. */
export default function QuestionsPanel({ pause, onSubmit }) {
  const [answers, setAnswers] = useState(() => pause.questions.map(() => ""));
  const anyAnswer = answers.some((a) => a.trim());

  return (
    <section aria-labelledby="clarify-title" className="max-w-2xl">
      <h2 id="clarify-title" className="text-3xl font-medium">
        A quick question before searching
      </h2>
      {pause.ambiguities?.length > 0 && (
        <p className="mt-3 text-slate">
          The request could mean more than one thing: {pause.ambiguities.map((a) => a.replace(/[.\s]+$/, "")).join("; ")}.
        </p>
      )}
      <form
        className="mt-8 space-y-6"
        onSubmit={(e) => {
          e.preventDefault();
          onSubmit(answers.map((a) => a.trim()));
        }}
      >
        {pause.questions.map((q, i) => (
          <div key={q}>
            <label htmlFor={`q-${i}`} className="block text-lg font-medium">{q}</label>
            <input
              id={`q-${i}`}
              value={answers[i]}
              onChange={(e) => setAnswers((prev) => prev.map((a, j) => (j === i ? e.target.value : a)))}
              className="mt-2 w-full rounded-lg border border-rule bg-paper px-4 py-3 text-lg focus:border-trail outline-none"
              autoComplete="off"
              autoFocus={i === 0}
            />
          </div>
        ))}
        <div className="flex flex-wrap items-center gap-4">
          <button
            type="submit"
            disabled={!anyAnswer}
            className="rounded-full bg-trail text-white px-6 py-3 font-medium disabled:opacity-40 hover:brightness-110 transition"
          >
            Continue with these answers
          </button>
          <button
            type="button"
            onClick={() => onSubmit(pause.questions.map(() => ""))}
            className="rounded-full border border-rule bg-paper px-5 py-3 hover:border-trail transition-colors"
          >
            Skip and let the agent assume
          </button>
        </div>
        {pause.default_if_unanswered && (
          <p className="text-sm text-slate">
            If you skip, the agent will assume: {pause.default_if_unanswered}
          </p>
        )}
      </form>
    </section>
  );
}
