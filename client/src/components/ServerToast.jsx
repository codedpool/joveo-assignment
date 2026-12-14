"use client";

import { useEffect } from "react";

/**
 * Tells a visitor why nothing is happening yet. The free host sleeps when idle, so the first
 * visit starts it, which takes about a minute. Shows while waiting, confirms when ready, and
 * offers a retry if the server never answers.
 */
export default function ServerToast({ server }) {
  const { status, waitedS, justWoke, dismissWoke, retryNow } = server;

  useEffect(() => {
    if (!justWoke) return;
    const t = setTimeout(dismissWoke, 6000);
    return () => clearTimeout(t);
  }, [justWoke, dismissWoke]);

  if (status === "waking") {
    return (
      <Card tone="wait" live="polite">
        <p className="font-medium">The server is starting up</p>
        <p className="mt-1 text-sm text-slate">
          This demo runs on a free Render instance, which goes to sleep when nobody is using it.
          Waking it takes up to a minute. You can fill in your request now; the button unlocks as
          soon as it is ready.
        </p>
        <div className="mt-3 h-1 overflow-hidden rounded bg-rule" aria-hidden="true">
          <div className="indeterminate h-full w-1/3 rounded bg-trail" />
        </div>
        <p className="mt-2 text-xs text-slate tabular-nums">Waiting {waitedS}s</p>
      </Card>
    );
  }
  if (status === "ok" && justWoke) {
    return (
      <Card tone="ok" live="polite" onClose={dismissWoke}>
        <p className="font-medium">The server is ready</p>
        <p className="mt-1 text-sm text-slate">It took {waitedS}s to wake up. Go ahead and scout a market.</p>
      </Card>
    );
  }
  if (status === "down") {
    return (
      <Card tone="down" live="assertive">
        <p className="font-medium">The server did not wake up</p>
        <p className="mt-1 text-sm text-slate">
          It has not answered for several minutes. The free host may be busy or out of hours.
        </p>
        <button onClick={retryNow} className="mt-3 rounded-full bg-ink px-4 py-1.5 text-sm font-medium text-white">
          Try again
        </button>
      </Card>
    );
  }
  return null;
}

const TONES = { wait: "border-medium", ok: "border-high", down: "border-low" };

function Card({ tone, live, onClose, children }) {
  return (
    <div
      role={live === "assertive" ? "alert" : "status"}
      aria-live={live}
      className={`fade-in fixed bottom-5 right-5 z-50 w-[min(24rem,calc(100vw-2.5rem))] rounded-lg border-l-4 ${TONES[tone]} bg-white p-4 text-ink shadow-[0_18px_50px_-18px_rgba(0,0,0,0.55)]`}
    >
      {onClose && (
        <button onClick={onClose} aria-label="Dismiss" className="absolute right-3 top-2 text-slate hover:text-ink">
          x
        </button>
      )}
      {children}
    </div>
  );
}
