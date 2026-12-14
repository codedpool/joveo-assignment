import { API_URL } from "./config";
import { readSSE } from "./sse";

/**
 * @typedef {Object} HiringRequest
 * @property {string} role
 * @property {string} location
 * @property {string} [seniority]
 * @property {"any"|"remote"|"on_site"|"hybrid"} [remote]
 * @property {string} [currency]
 * @property {string} [details]
 */

/** Error carrying a machine-readable code so the UI can give specific advice. */
export class ApiError extends Error {
  constructor(message, code = "error", status = 0) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

function headers(passcode) {
  const h = { "Content-Type": "application/json" };
  if (passcode) h["X-Demo-Passcode"] = passcode;
  return h;
}

async function ensureOk(response) {
  if (response.ok) return;
  let message = `The server answered with status ${response.status}.`;
  let code = "http_error";
  try {
    const body = await response.json();
    message = body?.error?.message || message;
    code = body?.error?.code || code;
  } catch {
    /* body was not JSON */
  }
  if (response.status === 401) code = "passcode";
  if (response.status === 429) code = "rate_limit";
  throw new ApiError(message, code, response.status);
}

async function stream(path, body, { passcode, signal, onEvent }) {
  let response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: "POST",
      headers: headers(passcode),
      body: JSON.stringify(body),
      signal,
    });
  } catch (e) {
    if (e.name === "AbortError") throw e;
    throw new ApiError("Could not reach the server.", "network");
  }
  await ensureOk(response);
  await readSSE(response, onEvent);
}

/** Start a run. `onEvent(name, data)` receives run, node, interrupt, brief, done and error events. */
export function startRun(request, opts) {
  return stream("/api/runs", request, opts);
}

/** Continue a paused run with the user's answer. */
export function resumeRun(threadId, value, opts) {
  return stream(`/api/runs/${threadId}/resume`, { value }, opts);
}

export async function getJson(path, passcode) {
  const response = await fetch(`${API_URL}${path}`, { headers: headers(passcode) });
  await ensureOk(response);
  return response.json();
}

/** A sleeping free-tier host can hang or answer with a proxy error, so each try has a deadline. */
export async function getHealth(timeoutMs = 8000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${API_URL}/api/health`, { signal: controller.signal });
    await ensureOk(response);
    return await response.json();
  } finally {
    clearTimeout(timer);
  }
}
export const getBudget = () => getJson("/api/budget");

export const getRun = (threadId) => getJson(`/api/runs/${threadId}`);
export const getRecentBriefs = (userId) =>
  getJson(`/api/briefs?user_id=${encodeURIComponent(userId)}`).then((r) => r.briefs);
export const getBrief = (id) => getJson(`/api/briefs/${id}`);
export const getGraph = () => getJson("/api/graph");
