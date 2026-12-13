"use client";

import { useCallback, useEffect, useState } from "react";
import { getBudget, getHealth } from "@/lib/api";

/**
 * Health and usage of the API. On free hosting the server sleeps when idle, so if the first
 * check is slow we say the server is waking up instead of showing nothing.
 */
export function useServer() {
  const [status, setStatus] = useState("checking"); // checking | waking | ok | down
  const [health, setHealth] = useState(null);
  const [budget, setBudget] = useState(null);

  const refreshBudget = useCallback(() => {
    getBudget().then(setBudget).catch(() => {});
  }, []);

  useEffect(() => {
    let cancelled = false;
    const slow = setTimeout(() => !cancelled && setStatus((s) => (s === "checking" ? "waking" : s)), 3000);
    getHealth()
      .then((h) => {
        if (cancelled) return;
        setHealth(h);
        setStatus("ok");
        refreshBudget();
      })
      .catch(() => !cancelled && setStatus("down"))
      .finally(() => clearTimeout(slow));
    return () => {
      cancelled = true;
      clearTimeout(slow);
    };
  }, [refreshBudget]);

  return { status, health, budget, setBudget, refreshBudget };
}
