"use client";

import { useEffect, useState } from "react";

/**
 * Reveals a growing list one item at a time. Events that arrive in a burst (cached fetches finish
 * instantly) then read as a sequence instead of flashing past. Items present at mount show at once.
 */
export function useDrip(items, ms = 420) {
  const [shown, setShown] = useState(items.length);
  const count = Math.min(shown, items.length);
  useEffect(() => {
    if (count >= items.length) return undefined;
    const id = setTimeout(() => setShown(count + 1), ms);
    return () => clearTimeout(id);
  }, [count, items.length, ms]);
  return items.slice(0, count);
}
