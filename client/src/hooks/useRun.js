"use client";

import { useCallback, useEffect, useReducer, useRef } from "react";
import { ApiError, getRun, resumeRun, startRun } from "@/lib/api";
import { forgetActive, readActive, rememberActive } from "@/lib/history";

/**
 * Run state machine.
 *   idle -> running -> (clarify | plan) -> running -> done
 * and error from any running state.
 */
const initial = {
  phase: "idle",
  threadId: null,
  request: null,
  events: [],
  pause: null,
  result: null, // { brief, markdown, stats }
  budget: null,
  error: null,
};

function reducer(state, action) {
  switch (action.type) {
    case "start":
      return { ...initial, phase: "running", request: action.request };
    case "run":
      return { ...state, threadId: action.threadId };
    case "node":
      return { ...state, events: [...state.events, action.event] };
    case "interrupt":
      return {
        ...state,
        phase: action.pause.type === "clarify" ? "clarify" : "plan",
        pause: action.pause,
      };
    case "resume":
      return { ...state, phase: "running", pause: null };
    case "brief":
      return { ...state, result: action.result };
    case "restore": // open a finished brief from history
      return { ...initial, phase: "done", threadId: action.id, request: action.request, result: action.result };
    case "recover": // a paused run found again after a refresh
      return {
        ...initial,
        phase: action.pause.type === "clarify" ? "clarify" : "plan",
        threadId: action.threadId,
        request: action.request,
        events: action.events,
        pause: action.pause,
      };
    case "done":
      return { ...state, phase: "done", budget: action.budget };
    case "error":
      return { ...state, phase: "error", pause: null, error: action.error };
    case "reset":
      return initial;
    default:
      return state;
  }
}

export function useRun({ userId, passcode, onFinished }) {
  const [state, dispatch] = useReducer(reducer, initial);
  const abortRef = useRef(null);
  const threadRef = useRef(null);
  const requestRef = useRef(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  const handleEvent = useCallback(
    (name, data) => {
      if (name === "run") {
        threadRef.current = data.thread_id;
        rememberActive(data.thread_id, requestRef.current);
        dispatch({ type: "run", threadId: data.thread_id });
      } else if (name === "node") dispatch({ type: "node", event: data });
      else if (name === "interrupt") dispatch({ type: "interrupt", pause: data });
      else if (name === "brief") dispatch({ type: "brief", result: data });
      else if (name === "done") {
        forgetActive();
        dispatch({ type: "done", budget: data.budget });
        onFinished?.(data.budget);
      } else if (name === "error") {
        forgetActive();
        dispatch({ type: "error", error: { code: data.code, message: data.message } });
      }
    },
    [onFinished],
  );

  const drive = useCallback(
    async (call) => {
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      try {
        await call({ passcode, signal: controller.signal, onEvent: handleEvent });
      } catch (e) {
        if (e.name === "AbortError") return;
        const error = e instanceof ApiError ? e : new ApiError("Something went wrong.", "unknown");
        if (error.status === 404) error.code = "expired"; // the server no longer knows this run
        forgetActive();
        dispatch({ type: "error", error: { code: error.code, message: error.message } });
      }
    },
    [passcode, handleEvent],
  );

  const start = useCallback(
    (request) => {
      requestRef.current = request;
      dispatch({ type: "start", request });
      return drive((opts) => startRun({ ...request, user_id: userId }, opts));
    },
    [drive, userId],
  );

  const answer = useCallback(
    (value) => {
      dispatch({ type: "resume" });
      return drive((opts) => resumeRun(threadRef.current, value, opts));
    },
    [drive],
  );

  const reset = useCallback(() => {
    abortRef.current?.abort();
    forgetActive();
    threadRef.current = null;
    dispatch({ type: "reset" });
  }, []);

  /** Show a finished brief from history without running anything. */
  const open = useCallback((id, result) => {
    abortRef.current?.abort();
    forgetActive();
    const req = result.brief.run_notes.request;
    dispatch({ type: "restore", id, request: { role: req.role, location: req.location }, result });
  }, []);

  /** After a refresh: put a paused run back on screen, or drop it if the server forgot it. */
  const recover = useCallback(async () => {
    const active = readActive();
    if (!active) return;
    try {
      const run = await getRun(active.threadId);
      if (run.status === "paused" && run.interrupt) {
        threadRef.current = active.threadId;
        requestRef.current = active.request;
        const pause = run.interrupt;
        const events = [{ node: "intake" }];
        if (pause.type === "clarify") events.push({ node: "assess_clarity", clear: false, questions: pause.questions.length });
        else {
          events.push({ node: "assess_clarity", clear: true });
          events.push({ node: "plan_search", titles: pause.plan.title_variants, country: pause.plan.country, location: pause.plan.location });
        }
        dispatch({ type: "recover", threadId: active.threadId, request: active.request, events, pause });
        return;
      }
    } catch {
      /* unknown run or server down: fall through and forget it */
    }
    forgetActive();
  }, []);

  return { state, start, answer, reset, open, recover };
}
