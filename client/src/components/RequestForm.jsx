"use client";

import { useState } from "react";

const EXAMPLES = [
  { role: "Data Analyst", location: "Bangalore", note: "Goes straight through" },
  { role: "Engineer", location: "Texas", note: "Triggers a question" },
];

const underline =
  "bg-transparent border-b-2 border-white/45 focus:border-[#ff8552] outline-none focus-visible:outline-none px-1 text-[#f8f4e8] placeholder:text-white/45 transition-colors";

/** The first screen: a sentence to complete, with the optional details tucked away. */
export default function RequestForm({ onSubmit, disabled, serverReady = true }) {
  const [role, setRole] = useState("");
  const [location, setLocation] = useState("");
  const [seniority, setSeniority] = useState("");
  const [remote, setRemote] = useState("any");
  const [currency, setCurrency] = useState("");
  const [details, setDetails] = useState("");
  const ready = role.trim() && location.trim() && !disabled && serverReady;

  function submit(e) {
    e.preventDefault();
    if (!ready) return;
    const request = { role: role.trim(), location: location.trim(), remote };
    if (seniority.trim()) request.seniority = seniority.trim();
    if (currency.trim()) request.currency = currency.trim().toUpperCase();
    if (details.trim()) request.details = details.trim();
    onSubmit(request);
  }

  return (
    <form onSubmit={submit} className="max-w-3xl settle text-[#f8f4e8]">
      <h1 className="font-display text-4xl sm:text-6xl font-medium leading-[1.06]">
        Know the market
        <br />
        <span className="italic text-[#ff8552]">before you write the ad.</span>
      </h1>
      <p className="mt-5 text-base sm:text-lg text-[#e7e1d2] max-w-md leading-relaxed">
        The agent reads live job postings, asks you when something is unclear, and writes a brief
        you can hand to a client.
      </p>

      <div className="mt-8 font-display text-2xl sm:text-3xl leading-[2.4] sm:leading-[2.2]">
        <span>I need a </span>
        <label className="sr-only" htmlFor="role">Role</label>
        <input
          id="role"
          value={role}
          onChange={(e) => setRole(e.target.value)}
          placeholder="role"
          className={`${underline} w-56 sm:w-72`}
          autoComplete="off"
          autoFocus
        />
        <span> in </span>
        <label className="sr-only" htmlFor="location">Location</label>
        <input
          id="location"
          value={location}
          onChange={(e) => setLocation(e.target.value)}
          placeholder="location"
          className={`${underline} w-56 sm:w-72`}
          autoComplete="off"
        />
        <span>.</span>
      </div>

      <details className="mt-6 group">
        <summary className="cursor-pointer text-[#e7e1d2] hover:text-white select-none w-fit">
          Add seniority, remote preference or currency
        </summary>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 max-w-xl">
          <Field label="Seniority">
            <input value={seniority} onChange={(e) => setSeniority(e.target.value)} placeholder="e.g. senior" className={field} />
          </Field>
          <Field label="Work arrangement">
            <select value={remote} onChange={(e) => setRemote(e.target.value)} className={field}>
              <option value="any">No preference</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="on_site">On site</option>
            </select>
          </Field>
          <Field label="Currency for pay">
            <input value={currency} onChange={(e) => setCurrency(e.target.value)} placeholder="e.g. INR" maxLength={3} className={field} />
          </Field>
          <Field label="Anything else">
            <input value={details} onChange={(e) => setDetails(e.target.value)} placeholder="e.g. fintech only" className={field} />
          </Field>
        </div>
      </details>

      <div className="mt-8 flex flex-wrap items-center gap-4">
        <button
          type="submit"
          disabled={!ready}
          className="rounded-md bg-[#ee5a2c] text-white px-6 py-3 text-base font-medium shadow-[0_12px_30px_-10px_rgba(0,0,0,0.5)] disabled:opacity-50 hover:bg-[#ff6b3d] transition-colors"
        >
          {serverReady ? "Scout this market" : "Waiting for the server"}
        </button>
        <span className="text-[#e7e1d2]">or try</span>
        {EXAMPLES.map((ex) => (
          <button
            key={ex.role}
            type="button"
            onClick={() => {
              setRole(ex.role);
              setLocation(ex.location);
            }}
            className="rounded-xl border border-white/25 bg-white/10 backdrop-blur-sm px-4 py-2 text-left hover:bg-white/20 transition-colors"
          >
            <span className="font-medium">{ex.role}, {ex.location}</span>
            <span className="block text-sm text-[#e7e1d2]">{ex.note}</span>
          </button>
        ))}
      </div>
    </form>
  );
}

const field = "w-full rounded-lg border border-white/30 bg-white/15 backdrop-blur-sm px-3 py-2 text-[#f8f4e8] placeholder:text-white/45 focus:border-[#ff8552] outline-none [&>option]:text-ink";

function Field({ label, children }) {
  return (
    <label className="block">
      <span className="block text-sm text-[#e7e1d2] mb-1">{label}</span>
      {children}
    </label>
  );
}
