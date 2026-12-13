import { percent } from "@/lib/format";

/** Skills as plain bars, scaled to the most requested skill; the label gives the real share. */
export function SkillBars({ skills }) {
  if (!skills?.top_skills?.length) {
    return <p className="text-slate">No skills could be read from these postings.</p>;
  }
  const top = skills.top_skills.slice(0, 8);
  const max = Math.max(...top.map((s) => s.share), 0.01);
  return (
    <>
    <ul className="space-y-2">
      {top.map((s) => (
        <li key={s.skill}>
          <div className="flex justify-between gap-4 text-sm">
            <span className="font-medium">{s.skill}</span>
            <span className="text-slate">{s.postings} {s.postings === 1 ? "posting" : "postings"}, {percent(s.share)}</span>
          </div>
          <div className="mt-1 h-2 rounded-full bg-rule" role="presentation">
            <div className="h-2 rounded-full bg-ink" style={{ width: percent(Math.max(s.share / max, 0.03)) }} />
          </div>
        </li>
      ))}
    </ul>
    <p className="mt-3 text-sm text-slate">Bars are scaled to the most requested skill.</p>
    </>
  );
}

export function Employers({ demand }) {
  if (!demand?.top_employers?.length) return <p className="text-slate">No employer names in these postings.</p>;
  return (
    <ul className="space-y-1.5">
      {demand.top_employers.map((e) => (
        <li key={e.name} className="flex justify-between gap-4">
          <span className="truncate">{e.name}</span>
          <span className="text-slate shrink-0">{e.postings}</span>
        </li>
      ))}
    </ul>
  );
}
