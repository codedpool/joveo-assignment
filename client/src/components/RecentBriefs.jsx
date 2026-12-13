"use client";

import { useState } from "react";
import { getBrief } from "@/lib/api";
import { timeAgo } from "@/lib/format";

/** Earlier briefs, so a finished run is never lost to a refresh. Opens instantly when it is stored locally. */
export default function RecentBriefs({ items, onOpen }) {
  const [busy, setBusy] = useState(null);
  const [failed, setFailed] = useState(null);
  if (!items.length) return null;

  async function open(item) {
    setFailed(null);
    if (item.result) return onOpen(item.id, item.result);
    setBusy(item.id);
    try {
      const full = await getBrief(item.id);
      onOpen(item.id, { brief: full.brief, markdown: full.markdown, stats: full.stats });
    } catch {
      setFailed(item.id);
    } finally {
      setBusy(null);
    }
  }

  return (
    <section aria-labelledby="recent-title" className="px-6 sm:px-10 pt-16 sm:pt-20">
      <div className="mx-auto max-w-5xl">
        <h2 id="recent-title" className="font-display text-2xl sm:text-3xl font-medium">
          Your recent briefs
        </h2>
        <ul className="mt-6 divide-y divide-ink/10 border-y border-ink/10">
          {items.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-4">
              <div className="min-w-0">
                <p className="font-display text-xl">
                  {item.role} in {item.location}
                </p>
                <p className="text-sm text-slate">
                  {[item.outlook, `${item.nRelevant} postings`, timeAgo(item.savedAt)].filter(Boolean).join(", ")}
                </p>
              </div>
              <div className="flex items-center gap-3">
                {failed === item.id && <span className="text-sm text-low">Could not load this one.</span>}
                <button
                  onClick={() => open(item)}
                  disabled={busy === item.id}
                  className="rounded-full border border-ink/20 bg-white/60 px-4 py-2 text-sm hover:border-trail transition-colors disabled:opacity-50"
                >
                  {busy === item.id ? "Opening" : "Open"}
                </button>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
