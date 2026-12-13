"use client";

import { useCallback, useEffect, useReducer, useRef } from "react";
import { ApiError, resumeRun, startRun } from "@/lib/api";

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

  useEffect(() => () => abortRef.current?.abort(), []);

  const handleEvent = useCallback(
    (name, data) => {
      if (name === "run") {
        threadRef.current = data.thread_id;
        dispatch({ type: "run", threadId: data.thread_id });
      } else if (name === "node") dispatch({ type: "node", event: data });
      else if (name === "interrupt") dispatch({ type: "interrupt", pause: data });
      else if (name === "brief") dispatch({ type: "brief", result: data });
      else if (name === "done") {
        dispatch({ type: "done", budget: data.budget });
        onFinished?.(data.budget);
      } else if (name === "error") {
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
        dispatch({ type: "error", error: { code: error.code, message: error.message } });
      }
    },
    [passcode, handleEvent],
  );

  const start = useCallback(
    (request) => {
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
    threadRef.current = null;
    dispatch({ type: "reset" });
  }, []);

  return { state, start, answer, reset };
}
