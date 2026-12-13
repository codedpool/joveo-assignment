"use client";

import { useEffect, useState } from "react";
import { getRecentBriefs } from "@/lib/api";
import { loadHistory } from "@/lib/history";

/**
 * Recent briefs: what this browser saved (complete) merged with what the server has saved for
 * this user (summaries). Either source alone is enough, so losing one never loses the list.
 * `refreshKey` changes when the list should be read again, for example on returning to the form.
 */
export function useHistory(userId, refreshKey) {
  const [items, setItems] = useState([]);

  useEffect(() => {
    let cancelled = false;
    const local = loadHistory();
    const show = (remote) => {
      const byId = new Map();
      for (const e of local) byId.set(e.id, e);
      for (const r of remote) {
        if (!byId.has(r.id)) {
          byId.set(r.id, {
            id: r.id,
            savedAt: new Date(r.created_at).getTime(),
            role: r.role,
            location: r.location,
            outlook: r.outlook,
            nRelevant: r.n_relevant,
          });
        }
      }
      if (!cancelled) setItems([...byId.values()].sort((a, b) => b.savedAt - a.savedAt).slice(0, 8));
    };
    Promise.resolve().then(() => show([]));
    if (userId) getRecentBriefs(userId).then(show, () => {});
    return () => {
      cancelled = true;
    };
  }, [userId, refreshKey]);

  return items;
}
