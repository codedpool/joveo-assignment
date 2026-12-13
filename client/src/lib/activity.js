/** Turns a raw node event into one plain-language line for the activity log, or null to stay quiet. */
export function describe(e) {
  const n = (v, one, many) => `${v} ${v === 1 ? one : many}`;
  switch (e.node) {
    case "intake":
      return "Read your request.";
    case "assess_clarity":
      return e.clear
        ? "The request is clear enough to search."
        : `Something is ambiguous, so ${n(e.questions, "question", "questions")} for you.`;
    case "plan_search":
      return `Drafted a search for ${e.titles.join(", ")} in ${e.location || e.country.toUpperCase()}.`;
    case "approve_plan":
      return "Search plan approved.";
    case "fetch_agent":
      return "Asking the jobs API for postings.";
    case "tools":
      return `Received ${n(e.postings, "posting", "postings")} from ${n(e.requests, "request", "requests")}${
        e.cached ? `, ${e.cached} from cache` : ""
      }.`;
    case "dedupe_filter":
      return `Removed ${n(e.duplicates ?? 0, "duplicate", "duplicates")}; ${e.candidates} candidates remain.`;
    case "broaden_search":
      return `Too few matches, so the search was widened (attempt ${e.attempt}).`;
    case "analyze_batch":
      return `Read batch ${e.batch}: ${n(e.analysed, "posting", "postings")} checked for skills and pay${
        e.reused ? `, ${e.reused} reused from earlier runs` : ""
      }.`;
    case "merge_analysis":
      return `${e.relevant} postings are relevant to the role. Working out pay, skills and demand.`;
    case "write_brief":
      return "Wrote the brief and checked every number against the data.";
    default:
      return null;
  }
}

/** The headline figures a run builds up, taken from the events revealed so far. */
export function ledger(events) {
  let fetched = null;
  let candidates = null;
  let relevant = null;
  let batches = 0;
  for (const e of events) {
    if (e.node === "tools") fetched = (fetched ?? 0) + (e.postings || 0);
    else if (e.node === "dedupe_filter") candidates = e.candidates;
    else if (e.node === "analyze_batch") batches += 1;
    else if (e.node === "merge_analysis") relevant = e.relevant;
  }
  return { fetched, candidates, relevant, batches: batches || null };
}
