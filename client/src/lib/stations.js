/**
 * The agent's route, in plain words. Each station groups the graph nodes that do one job.
 * `gate` marks the stations where the agent can stop and ask the user.
 */
export const STATIONS = [
  { id: "request", label: "Read the request", nodes: ["load_preferences", "intake"] },
  { id: "check", label: "Check it is clear", nodes: ["assess_clarity", "clarify"], gate: "clarify" },
  { id: "plan", label: "Plan the search", nodes: ["plan_search", "approve_plan"], gate: "plan" },
  {
    id: "gather",
    label: "Gather postings",
    nodes: ["fetch_agent", "tools", "dedupe_filter", "check_enough", "broaden_search"],
  },
  { id: "analyse", label: "Analyse the market", nodes: ["analyze_batch", "merge_analysis"] },
  { id: "write", label: "Write the brief", nodes: ["write_brief", "save_preferences"] },
];

const stationOf = (node) => STATIONS.findIndex((s) => s.nodes.includes(node));

/** One short line of progress for a station, built from the node events seen so far. */
function detail(station, events) {
  const mine = events.filter((e) => station.nodes.includes(e.node));
  if (!mine.length) return "";
  switch (station.id) {
    case "check": {
      const last = [...mine].reverse().find((e) => e.node === "assess_clarity");
      if (!last) return "";
      return last.clear ? "Clear enough to search" : `Needs ${last.questions} answer${last.questions === 1 ? "" : "s"}`;
    }
    case "plan": {
      const plan = [...mine].reverse().find((e) => e.node === "plan_search");
      return plan ? `${plan.titles.join(", ")} in ${plan.location || plan.country.toUpperCase()}` : "";
    }
    case "gather": {
      const fetched = mine.filter((e) => e.node === "tools");
      const postings = fetched.reduce((n, e) => n + (e.postings || 0), 0);
      const requests = fetched.reduce((n, e) => n + (e.requests || 0), 0);
      const cached = fetched.reduce((n, e) => n + (e.cached || 0), 0);
      const widened = mine.filter((e) => e.node === "broaden_search").length;
      const parts = [];
      if (requests) parts.push(`${postings} postings from ${requests} request${requests === 1 ? "" : "s"}${cached ? ` (${cached} cached)` : ""}`);
      if (widened) parts.push(`widened ${widened}×`);
      return parts.join(", ");
    }
    case "analyse": {
      const batches = mine.filter((e) => e.node === "analyze_batch").length;
      const merged = [...mine].reverse().find((e) => e.node === "merge_analysis");
      if (merged) return `${merged.relevant} relevant postings across ${batches} batch${batches === 1 ? "" : "es"}`;
      return batches ? `${batches} batch${batches === 1 ? "" : "es"} read` : "";
    }
    default:
      return "";
  }
}

/**
 * Status of every station: done, active, waiting (needs the user) or pending.
 * @param {Array<{node:string}>} events node events received so far
 * @param {"idle"|"running"|"clarify"|"plan"|"done"|"error"} phase
 */
export function buildStations(events, phase) {
  const reached = events.length ? Math.max(...events.map((e) => stationOf(e.node))) : -1;
  const waitingAt = phase === "clarify" ? "check" : phase === "plan" ? "plan" : null;
  return STATIONS.map((station, index) => {
    let status = "pending";
    if (phase === "done") status = "done";
    else if (waitingAt === station.id) status = "waiting";
    else if (index < reached) status = "done";
    else if (index === reached && phase === "running") status = "active";
    else if (index === reached) status = "done";
    return { ...station, status, detail: detail(station, events) };
  });
}
