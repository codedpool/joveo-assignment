/** Finished briefs kept in this browser, so a refresh or a server restart never loses one. */
const KEY = "scout-history";
const MAX = 8;

/**
 * @typedef {Object} HistoryEntry
 * @property {string} id
 * @property {number} savedAt
 * @property {string} role
 * @property {string} location
 * @property {string} outlook
 * @property {number} nRelevant
 * @property {{brief:object, markdown:string, stats:object}} result
 */

/** @returns {HistoryEntry[]} */
export function loadHistory() {
  try {
    const list = JSON.parse(window.localStorage.getItem(KEY) || "[]");
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

function write(list) {
  // Quota or privacy-mode failures should never break the page; drop the oldest and retry once.
  for (const keep of [list, list.slice(0, Math.ceil(list.length / 2))]) {
    try {
      window.localStorage.setItem(KEY, JSON.stringify(keep));
      return;
    } catch {
      /* try a smaller list */
    }
  }
}

export function saveEntry(id, result) {
  const request = result.brief?.run_notes?.request ?? {};
  const entry = {
    id,
    savedAt: Date.now(),
    role: request.role ?? "",
    location: request.location ?? "",
    outlook: result.brief?.hiring_outlook?.label ?? "",
    nRelevant: result.stats?.n_relevant ?? 0,
    result: { brief: result.brief, markdown: result.markdown, stats: result.stats },
  };
  write([entry, ...loadHistory().filter((e) => e.id !== id)].slice(0, MAX));
}

/** The run in progress, kept for the tab so a refresh can pick up a paused run. */
const ACTIVE = "scout-active";
export const rememberActive = (threadId, request) =>
  window.sessionStorage.setItem(ACTIVE, JSON.stringify({ threadId, request }));
export const forgetActive = () => window.sessionStorage.removeItem(ACTIVE);
export function readActive() {
  try {
    return JSON.parse(window.sessionStorage.getItem(ACTIVE) || "null");
  } catch {
    return null;
  }
}
