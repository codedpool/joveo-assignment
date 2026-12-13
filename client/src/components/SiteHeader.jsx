import Link from "next/link";
import BudgetBadge from "./BudgetBadge";

/** Wordmark, optional passcode field and usage counters. Reads on the hero or on the sky. */
export default function SiteHeader({ onHome, onDark, needsPasscode, passcode, setPasscode, budget }) {
  const text = onDark ? "text-[#f8f4e8]" : "text-ink";
  return (
    <header className={`flex flex-wrap items-center justify-between gap-4 ${text}`}>
      <button onClick={onHome} className="font-display text-xl font-medium tracking-tight hover:opacity-80 transition-opacity">
        Talent Market Scout
      </button>
      <div className={`flex flex-wrap items-center gap-x-6 gap-y-2 ${onDark ? "[&_dt]:text-[#e7e1d2] [&_dd]:text-[#f8f4e8] [&_dl]:text-[#e7e1d2]" : ""}`}>
        {needsPasscode && (
          <label className="flex items-center gap-2 text-sm">
            Demo passcode
            <input
              type="password"
              value={passcode}
              onChange={(e) => setPasscode(e.target.value)}
              className="w-32 rounded-md border border-white/40 bg-white/70 px-2 py-1 text-ink"
              autoComplete="off"
            />
          </label>
        )}
        <Link href="/graph" className="text-sm underline-offset-4 hover:underline">The graph</Link>
        <BudgetBadge budget={budget} />
      </div>
    </header>
  );
}
