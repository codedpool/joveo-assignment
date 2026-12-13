"use client";

import Image from "next/image";
import Link from "next/link";
import GraphView from "@/components/GraphView";
import { useGraph } from "@/hooks/useGraph";

const LEGEND = [
  { label: "A step the agent runs", sample: "plain" },
  { label: "A decision: a conditional edge picks the next step", sample: "decision" },
  { label: "A pause: the run stops and waits for the user", sample: "pause" },
  { label: "Parallel work: one worker per batch of postings", sample: "parallel" },
];

function Swatch({ sample }) {
  const common = { fill: "white", stroke: sample === "pause" ? "#cf4219" : "#1f2430", strokeWidth: 1.5 };
  return (
    <svg width="40" height="22" viewBox="0 0 40 22" aria-hidden className="shrink-0">
      {sample === "parallel" && (
        <>
          <rect x="7" y="1" width="30" height="15" rx="4" {...common} strokeOpacity="0.4" />
          <rect x="3.5" y="3.5" width="30" height="15" rx="4" {...common} strokeOpacity="0.6" />
        </>
      )}
      {sample === "decision" ? (
        <polygon points="7,3 33,3 38,11 33,19 7,19 2,11" {...common} />
      ) : (
        <rect x="2" y={sample === "parallel" ? 6 : 3} width="30" height="16" rx="4" {...common} strokeDasharray={sample === "pause" ? "3 2" : undefined} />
      )}
    </svg>
  );
}

/** The compiled graph on its own, at rest. The same drawing is shown live during a run. */
export default function GraphPage() {
  const graph = useGraph();
  return (
    <div className="relative min-h-dvh">
      <div className="fixed inset-0 -z-10">
        <Image src="/sky.jpg" alt="" fill priority sizes="100vw" className="object-cover" />
        <div className="absolute inset-0 bg-white/25" />
      </div>
      <div className="mx-auto max-w-6xl px-5 sm:px-8 pt-6 pb-20">
        <header className="flex items-center justify-between">
          <Link href="/" className="font-display text-xl font-medium tracking-tight hover:opacity-80 transition-opacity">
            Talent Market Scout
          </Link>
        </header>
        <section className="glass mt-8 rounded-3xl p-6 sm:p-10">
          <h1 className="font-display text-3xl sm:text-4xl font-medium">How the agent is wired</h1>
          <p className="mt-3 max-w-2xl text-slate">
            This is the compiled LangGraph, read from the running server: every node and every edge the code defines.
            Solid lines always happen; dashed lines are conditional edges where the graph decides.
          </p>
          <div className="mt-8">
            <GraphView graph={graph} live={false} />
          </div>
          <ul className="mt-8 grid gap-x-8 gap-y-3 sm:grid-cols-2">
            {LEGEND.map((l) => (
              <li key={l.label} className="flex items-center gap-3 text-sm text-slate">
                <Swatch sample={l.sample} />
                {l.label}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
