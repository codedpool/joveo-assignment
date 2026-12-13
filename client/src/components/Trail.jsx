import { buildStations } from "@/lib/stations";

function Marker({ status }) {
  const base = "relative z-10 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border-2 bg-fog";
  if (status === "done")
    return (
      <span className={`${base} border-ink bg-ink text-white`} aria-hidden>
        <svg width="14" height="14" viewBox="0 0 14 14"><path d="M3 7.5l2.5 2.5L11 4.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>
      </span>
    );
  if (status === "active")
    return <span className={`${base} border-trail station-active`} aria-hidden><span className="h-2.5 w-2.5 rounded-full bg-trail" /></span>;
  if (status === "waiting")
    return (
      <span className={`${base} border-trail bg-trail text-white`} aria-hidden>
        <svg width="14" height="14" viewBox="0 0 14 14"><path d="M3 12V2h8v10M3 12h8M8.5 7v.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>
      </span>
    );
  return <span className={`${base} border-rule`} aria-hidden />;
}

/** The agent's route. A station turns into a gate when the agent needs the user. */
export default function Trail({ events, phase }) {
  const stations = buildStations(events, phase);
  const doneCount = stations.filter((s) => s.status === "done").length;
  const fill = phase === "done" ? 100 : (doneCount / (stations.length - 1)) * 100;

  return (
    <nav aria-label="Agent progress" className="">
      <ol className="relative space-y-6">
        <span className="absolute left-[13px] top-3 bottom-3 w-0.5 bg-rule" aria-hidden />
        <span
          className="trail-fill absolute left-[13px] top-3 w-0.5 bg-ink"
          style={{ height: `calc(${Math.min(fill, 100)}% - 1.5rem)` }}
          aria-hidden
        />
        {stations.map((s) => (
          <li key={s.id} className="relative flex gap-3" aria-current={s.status === "active" ? "step" : undefined}>
            <Marker status={s.status} />
            <div className="min-w-0 pt-0.5">
              <p className={`font-medium leading-tight ${s.status === "pending" ? "text-slate" : "text-ink"}`}>
                {s.label}
              </p>
              {s.status === "waiting" && <p className="text-sm text-trail font-medium">Needs your input</p>}
              {s.detail && s.status !== "waiting" && <p key={s.detail} className="fade-in text-sm text-slate break-words">{s.detail}</p>}
            </div>
          </li>
        ))}
      </ol>
      {events.length > 0 && (
        <details className="mt-8 text-sm text-slate">
          <summary className="cursor-pointer hover:text-ink w-fit">Graph nodes visited</summary>
          <p className="mt-2 leading-relaxed break-words">{events.map((e) => e.node).join(" → ")}</p>
        </details>
      )}
    </nav>
  );
}
