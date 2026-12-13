"use client";

import { useState } from "react";

const input = "w-full rounded-lg border border-rule bg-paper px-3 py-2 focus:border-trail outline-none";

/** Pause #2: approve, edit or reject the search plan before any postings are fetched. */
export default function PlanApproval({ pause, onDecide }) {
  const original = pause.plan;
  const [titles, setTitles] = useState(original.title_variants.join(", "));
  const [location, setLocation] = useState(original.location);
  const [days, setDays] = useState(original.max_days_old);
  const [target, setTarget] = useState(original.target_postings);
  const [asking, setAsking] = useState(false);
  const [feedback, setFeedback] = useState("");

  const titleList = titles.split(",").map((t) => t.trim()).filter(Boolean);
  const changed =
    titleList.join("|") !== original.title_variants.join("|") ||
    location.trim() !== original.location ||
    Number(days) !== original.max_days_old ||
    Number(target) !== original.target_postings;

  function run() {
    if (!changed) return onDecide({ action: "approve" });
    onDecide({
      action: "edit",
      plan: {
        ...original,
        title_variants: titleList,
        location: location.trim(),
        max_days_old: Number(days),
        target_postings: Number(target),
      },
    });
  }

  return (
    <section aria-labelledby="plan-title" className="max-w-2xl">
      <h2 id="plan-title" className="text-3xl font-medium">Check the search plan</h2>
      <p className="mt-3 text-slate">
        Nothing has been fetched yet. Change anything that looks off, then run it.
        {original.notes ? ` The agent's reading: ${original.notes}` : ""}
      </p>

      <div className="mt-8 grid gap-5 sm:grid-cols-2">
        <label className="block sm:col-span-2">
          <span className="block text-sm text-slate mb-1">Job titles to search, separated by commas</span>
          <input className={input} value={titles} onChange={(e) => setTitles(e.target.value)} />
        </label>
        <label className="block">
          <span className="block text-sm text-slate mb-1">Where, within {original.country.toUpperCase()}</span>
          <input className={input} value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Leave empty for nationwide" />
        </label>
        <label className="block">
          <span className="block text-sm text-slate mb-1">Postings from the last (days)</span>
          <input className={input} type="number" min={1} max={365} value={days} onChange={(e) => setDays(e.target.value)} />
        </label>
        <label className="block">
          <span className="block text-sm text-slate mb-1">Postings to aim for</span>
          <input className={input} type="number" min={10} max={500} step={10} value={target} onChange={(e) => setTarget(e.target.value)} />
        </label>
      </div>

      <div className="mt-8 flex flex-wrap items-center gap-4">
        <button
          onClick={run}
          disabled={!titleList.length}
          className="rounded-full bg-trail text-white px-6 py-3 font-medium disabled:opacity-40 hover:brightness-110 transition"
        >
          {changed ? "Run with my changes" : "Run this plan"}
        </button>
        <button
          onClick={() => setAsking((v) => !v)}
          className="rounded-full border border-rule bg-paper px-5 py-3 hover:border-trail transition-colors"
          aria-expanded={asking}
        >
          Ask for a different plan
        </button>
      </div>

      {asking && (
        <div className="mt-5 max-w-xl">
          <label htmlFor="feedback" className="block text-sm text-slate mb-1">What should the new plan do differently?</label>
          <textarea
            id="feedback"
            rows={3}
            className={input}
            value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
            placeholder="e.g. include Business Intelligence Analyst, and only the last two weeks"
          />
          <button
            onClick={() => onDecide({ action: "reject", feedback: feedback.trim() })}
            disabled={!feedback.trim()}
            className="mt-3 rounded-full bg-ink text-white px-5 py-2.5 font-medium disabled:opacity-40"
          >
            Draft a new plan
          </button>
        </div>
      )}
    </section>
  );
}
