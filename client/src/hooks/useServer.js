"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { getBudget, getHealth } from "@/lib/api";

const QUIET_MS = 2000; // a normal answer arrives well inside this; say nothing yet
const RETRY_MS = 3000;
const GIVE_UP_MS = 4 * 60 * 1000;

/**
 * Health and usage of the API.
 *
 * Free hosting puts the server to sleep when idle, and the first request is what wakes it. So
 * opening the page IS the wake-up call: we keep asking until it answers instead of failing on
 * the first miss.
 *
 * status: checking (first moments) | waking (slow, being started) | ok | down (gave up)
 * `justWoke` is true once, right after a wait, so the page can say it is ready.
 */
export function useServer() {
  const [status, setStatus] = useState("checking");
  const [health, setHealth] = useState(null);
  const [budget, setBudget] = useState(null);
  const [waitedS, setWaitedS] = useState(0);
  const [justWoke, setJustWoke] = useState(false);
  const [attempt, setAttempt] = useState(0); // bump to start over after giving up
  const wasWaking = useRef(false);

  const refreshBudget = useCallback(() => {
    getBudget().then(setBudget).catch(() => {});
  }, []);

  useEffect(() => {
    let cancelled = false;
    let retry;
    const began = Date.now();
    wasWaking.current = false;

    const quiet = setTimeout(() => {
      if (cancelled) return;
      wasWaking.current = true;
      setStatus((s) => (s === "checking" ? "waking" : s));
    }, QUIET_MS);
    const clock = setInterval(() => !cancelled && setWaitedS(Math.round((Date.now() - began) / 1000)), 1000);

    const check = async () => {
      try {
        const h = await getHealth();
        if (cancelled) return;
        setHealth(h);
        setStatus("ok");
        setJustWoke(wasWaking.current);
        refreshBudget();
      } catch {
        if (cancelled) return;
        if (Date.now() - began > GIVE_UP_MS) {
          setStatus("down");
          return;
        }
        retry = setTimeout(check, RETRY_MS);
      }
    };
    check();

    return () => {
      cancelled = true;
      clearTimeout(quiet);
      clearTimeout(retry);
      clearInterval(clock);
    };
  }, [attempt, refreshBudget]);

  const restart = useCallback(() => {
    setStatus("checking");
    setWaitedS(0);
    setAttempt((n) => n + 1);
  }, []);
  const retryNow = restart;

  // The tab was left open and the server fell asleep again: wake it when the user comes back.
  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === "visible" && status === "down") restart();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [status, restart]);

  const dismissWoke = useCallback(() => setJustWoke(false), []);

  return { status, health, budget, setBudget, refreshBudget, waitedS, justWoke, dismissWoke, retryNow };
}
