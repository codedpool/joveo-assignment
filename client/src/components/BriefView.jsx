"use client";

import { useState } from "react";
import { ConfidenceBadge, barColor } from "./Confidence";
import { Employers, SkillBars } from "./Evidence";
import RunNotes from "./RunNotes";
import SalaryRange from "./SalaryRange";

function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  URL.revokeObjectURL(url);
}

/** The finished brief, laid out as a document a CSM can hand to a client. */
export default function BriefView({ result, onReset }) {
  const { brief, markdown, stats } = result;
  const [copied, setCopied] = useState(false);
  const rec = brief.recommendations;
  const outlook = brief.hiring_outlook;
  const req = brief.run_notes.request;
  const slug = `${req.role}-${req.location}`.toLowerCase().replace(/[^a-z0-9]+/g, "-");

  async function copy() {
    await navigator.clipboard.writeText(markdown);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  const action = "rounded-full border border-rule bg-paper px-4 py-2 text-sm hover:border-trail transition-colors";

  return (
    <article className="max-w-3xl">
      <header className="reveal flex flex-wrap items-start justify-between gap-4" style={{ "--i": 0 }}>
        <div>
          <h2 className="text-3xl sm:text-4xl font-medium">{req.role} in {req.location}</h2>
          <p className="mt-1 text-slate">Talent market brief</p>
        </div>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Export">
          <button className={action} onClick={() => download(`${slug}-brief.json`, JSON.stringify(brief, null, 2), "application/json")}>Download JSON</button>
          <button className={action} onClick={() => download(`${slug}-brief.md`, markdown, "text/markdown")}>Download Markdown</button>
          <button className={action} onClick={copy}>{copied ? "Copied" : "Copy Markdown"}</button>
        </div>
      </header>

      <p className="reveal brief-prose mt-8 text-[1.35rem] leading-[1.55]" style={{ "--i": 1 }}>{brief.summary}</p>

      <section className="reveal mt-6 flex flex-wrap items-baseline gap-x-4 gap-y-2" aria-label="Hiring outlook" style={{ "--i": 2 }}>
        <span className="rounded-full bg-ink text-white px-4 py-1.5 text-lg font-medium">{outlook.label}</span>
        <ConfidenceBadge level={outlook.confidence} />
        <p className="brief-prose basis-full text-lg">{outlook.reason}</p>
      </section>

      <section className="reveal mt-12" aria-labelledby="insights" style={{ "--i": 3 }}>
        <h3 id="insights" className="text-2xl font-medium">What the postings show</h3>
        <ul className="mt-4 divide-y divide-rule border-y border-rule">
          {brief.insights.map((i, idx) => (
            <li key={idx} className="flex gap-4 py-4">
              <span className={`mt-1.5 h-3 w-3 shrink-0 rounded-full ${barColor[i.confidence]}`} aria-hidden />
              <div>
                <p className="brief-prose text-[1.08rem]">{i.text}</p>
                <p className="mt-1 text-sm text-slate">
                  {i.confidence} confidence, from {i.n_postings} posting{i.n_postings === 1 ? "" : "s"}. {i.confidence_reason}.
                </p>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section className="reveal mt-12 grid gap-10 md:grid-cols-2" aria-labelledby="recs" style={{ "--i": 4 }}>
        <div>
          <h3 id="recs" className="text-2xl font-medium">What to put in the job ad</h3>
          <dl className="mt-4 space-y-6">
            <div>
              <dt className="text-sm text-slate">Job title</dt>
              <dd className="text-xl font-medium">{rec.suggested_title}</dd>
            </div>
            <div>
              <dt className="text-sm text-slate mb-2">Salary band <ConfidenceBadge level={rec.salary_band.confidence} /></dt>
              <dd><SalaryRange band={rec.salary_band} /></dd>
            </div>
            <div>
              <dt className="text-sm text-slate">Lead the description with</dt>
              <dd className="mt-1 flex flex-wrap gap-2">
                {rec.top_skills.map((s) => (
                  <span key={s} className="rounded-md bg-trail-soft text-trail px-2.5 py-1 font-medium">{s}</span>
                ))}
              </dd>
            </div>
          </dl>
        </div>
        <div className="space-y-8">
          <div>
            <h3 className="text-2xl font-medium">Most requested skills</h3>
            <div className="mt-4"><SkillBars skills={stats?.skills} /></div>
          </div>
          <div>
            <h3 className="text-2xl font-medium">Who is hiring</h3>
            <div className="mt-4"><Employers demand={stats?.demand} /></div>
          </div>
        </div>
      </section>

      <section className="reveal mt-12" style={{ "--i": 5 }}><RunNotes notes={brief.run_notes} /></section>

      <footer className="reveal mt-10" style={{ "--i": 6 }}>
        <button onClick={onReset} className="rounded-full bg-trail text-white px-6 py-3 font-medium hover:brightness-110 transition">
          Scout another market
        </button>
      </footer>
    </article>
  );
}
