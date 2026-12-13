"use client";

import { useEffect, useRef, useState } from "react";
import { describe, ledger } from "@/lib/activity";
import { useDrip } from "@/hooks/useDrip";

/** Counts up to `value` so a new figure visibly arrives rather than appearing. */
function useCountUp(value) {
  const [shown, setShown] = useState(0);
  const from = useRef(0);
  useEffect(() => {
    if (value == null) return undefined;
    const start = from.current;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const t0 = performance.now();
    const duration = reduce ? 0 : 700;
    let raf;
    const tick = (now) => {
      const p = duration ? Math.min((now - t0) / duration, 1) : 1;
      const v = Math.round(start + (value - start) * (1 - (1 - p) ** 3));
      from.current = v;
      setShown(v);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value]);
  return value == null ? null : shown;
}

function Figure({ label, value }) {
  const shown = useCountUp(value);
  return (
    <div className={`border-t pt-3 transition-colors duration-500 ${value == null ? "border-ink/10" : "border-ink/40"}`}>
      <dd className={`font-display text-4xl sm:text-5xl tabular-nums ${value == null ? "text-ink/20" : "text-ink"}`}>
        {shown ?? "–"}
      </dd>
      <dt className="mt-1 text-sm text-slate">{label}</dt>
    </div>
  );
}

/** What the agent is doing right now: the figures it has found so far and a paced log of its steps. */
export default function LiveRun({ request, events, station }) {
  const revealed = useDrip(events);
  // The model's second turn after a fetch is not news, so it stays out of the log.
  const lines = revealed
    .map((e, i) => ({ id: i, text: e.node === "fetch_agent" && revealed[i - 1]?.node === "tools" ? null : describe(e) }))
    .filter((l) => l.text);
  const f = ledger(revealed);
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [lines.length]);

  return (
    <section aria-label="Run in progress">
      <h2 className="font-display text-3xl sm:text-4xl font-medium">
        {request.role} in {request.location}
      </h2>
      <p className="mt-2 text-slate">{station ? `${station}…` : "Starting…"}</p>
      <div className="mt-5 h-0.5 w-full overflow-hidden rounded bg-ink/10" role="presentation">
        <div className="indeterminate h-full w-1/3 rounded bg-trail" />
      </div>

      <dl className="mt-10 grid grid-cols-2 gap-x-8 gap-y-8 sm:grid-cols-4">
        <Figure label="postings fetched" value={f.fetched} />
        <Figure label="after clean-up" value={f.candidates} />
        <Figure label="batches read" value={f.batches} />
        <Figure label="relevant to the role" value={f.relevant} />
      </dl>

      <ol className="mt-10 space-y-3" aria-live="polite">
        {lines.map((l, i) => (
          <li
            key={l.id}
            className={`fade-in flex gap-3 ${i === lines.length - 1 ? "text-ink" : "text-slate"} transition-colors duration-700`}
          >
            <span
              className={`mt-2 h-1.5 w-1.5 shrink-0 rounded-full ${i === lines.length - 1 ? "bg-trail" : "bg-ink/25"}`}
              aria-hidden
            />
            <span>{l.text}</span>
          </li>
        ))}
      </ol>
      <div ref={endRef} />
    </section>
  );
}
