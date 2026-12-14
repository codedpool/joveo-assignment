"use client";

import { useCallback, useEffect, useState } from "react";
import Image from "next/image";
import BriefView from "@/components/BriefView";
import Closing from "@/components/Closing";
import ErrorNotice from "@/components/ErrorNotice";
import GraphView from "@/components/GraphView";
import LiveRun from "@/components/LiveRun";
import Method from "@/components/Method";
import PlanApproval from "@/components/PlanApproval";
import RecentBriefs from "@/components/RecentBriefs";
import QuestionsPanel from "@/components/QuestionsPanel";
import RequestForm from "@/components/RequestForm";
import ServerToast from "@/components/ServerToast";
import SiteHeader from "@/components/SiteHeader";
import Trail from "@/components/Trail";
import { useGraph } from "@/hooks/useGraph";
import { useHistory } from "@/hooks/useHistory";
import { useRun } from "@/hooks/useRun";
import { useServer } from "@/hooks/useServer";
import { buildStations } from "@/lib/stations";
import { saveEntry } from "@/lib/history";

function useStored(key, storage, fallback) {
  const [value, setValue] = useState(fallback);
  useEffect(() => {
    let v = window[storage].getItem(key);
    if (!v && fallback === null) {
      v = crypto.randomUUID().replace(/-/g, "");
      window[storage].setItem(key, v);
    }
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (v) setValue(v);
  }, [key, storage, fallback]);
  const update = useCallback(
    (v) => {
      window[storage].setItem(key, v);
      setValue(v);
    },
    [key, storage],
  );
  return [value, update];
}

export default function Home() {
  const server = useServer();
  const [userId] = useStored("scout-user-id", "localStorage", null);
  const [passcode, setPasscode] = useStored("scout-passcode", "sessionStorage", "");
  const { setBudget } = server;

  // A link like /?code=... fills the passcode in for the person who was given it, then removes
  // it from the address bar so it is not left in the history or a screenshot.
  useEffect(() => {
    const url = new URL(window.location.href);
    const code = url.searchParams.get("code");
    if (!code) return;
    setPasscode(code);
    url.searchParams.delete("code");
    window.history.replaceState(null, "", url.pathname + url.search + url.hash);
  }, [setPasscode]);
  const { state, start, answer, reset, open, recover } = useRun({ userId, passcode, onFinished: setBudget });

  const idle = state.phase === "idle";
  const recent = useHistory(userId, idle);
  const graph = useGraph();
  const [showGraph, setShowGraph] = useState(false);

  // Keep every finished brief in this browser, then pick up a paused run after a refresh.
  const finished = state.result;
  useEffect(() => {
    if (finished?.id) saveEntry(finished.id, finished);
  }, [finished]);
  useEffect(() => {
    recover();
  }, [recover]);
  const needsPasscode = server.health?.passcode_required;

  const header = (
    <SiteHeader
      onHome={reset}
      onDark={idle}
      needsPasscode={needsPasscode}
      passcode={passcode}
      setPasscode={setPasscode}
      budget={server.budget}
    />
  );

  if (idle) {
    return (
      <>
        <ServerToast server={server} />
        <section className="relative flex min-h-dvh min-h-[44rem] flex-col overflow-hidden">
          <Image
            src="/hero.jpg"
            alt="A traveller rests on a mountainside with a laptop while a robin perches on a rock above a river valley"
            fill
            priority
            sizes="100vw"
            className="object-cover"
          />
          <div
            className="absolute inset-0"
            style={{
              background:
                "linear-gradient(to top, rgba(10,8,5,0.96) 0%, rgba(10,8,5,0.8) 24%, rgba(10,8,5,0.35) 52%, rgba(10,8,5,0.05) 72%), linear-gradient(to bottom, rgba(10,8,5,0.35) 0%, rgba(10,8,5,0) 18%)",
            }}
          />
          <div className="relative z-10 flex flex-1 flex-col px-6 pt-6 pb-10 sm:px-10 sm:pt-8 sm:pb-14">
            {header}
            <div className="mt-auto pt-24">
              <RequestForm onSubmit={start} disabled={!userId} serverReady={server.status === "ok"} />
            </div>
          </div>
        </section>
        <div className="bg-[#eceffa]">
          <RecentBriefs items={recent} onOpen={open} />
          <Method />
        </div>
        <Closing />
      </>
    );
  }

  return (
    <div className="relative min-h-dvh">
      <ServerToast server={server} />
      <div className="fixed inset-0 -z-10">
        <Image src="/sky.jpg" alt="" fill priority sizes="100vw" className="object-cover" />
        <div className="absolute inset-0 bg-white/25" />
      </div>
      <div className="mx-auto max-w-6xl px-5 sm:px-8 pt-6 pb-20">
        {header}
        <div className="mb-3 flex justify-end">
          <button
            onClick={() => setShowGraph((v) => !v)}
            aria-expanded={showGraph}
            className="rounded-full border border-ink/20 bg-white/70 px-4 py-1.5 text-sm hover:border-trail transition-colors"
          >
            {showGraph ? "Hide the graph" : "Show the graph"}
          </button>
        </div>
        {showGraph && (
          <section aria-label="The agent's graph, live" className="glass fade-in mb-6 rounded-3xl p-5 sm:p-6">
            <GraphView
              key={state.threadId}
              graph={graph}
              events={state.events}
              done={state.phase === "done"}
              waiting={state.phase === "clarify" ? "clarify" : state.phase === "plan" ? "approve_plan" : null}
            />
          </section>
        )}
        <div className="glass grid min-h-[34rem] rounded-3xl lg:grid-cols-[17rem_1fr]">
          <aside className="border-b border-ink/10 bg-white/50 p-6 max-lg:rounded-t-3xl lg:rounded-l-3xl lg:border-b-0 lg:border-r">
            <div className="lg:sticky lg:top-6">
              <Trail events={state.events} phase={state.phase} />
            </div>
          </aside>
          <main aria-live="polite" className="min-w-0 p-6 sm:p-10">
            {state.phase === "running" && !state.result && (
              <LiveRun
                key={state.threadId}
                request={state.request}
                events={state.events}
                station={buildStations(state.events, state.phase).find((st) => st.status === "active")?.label}
              />
            )}
            {state.phase === "clarify" && (
              <QuestionsPanel key={state.pause.round} pause={state.pause} onSubmit={answer} />
            )}
            {state.phase === "plan" && (
              <PlanApproval key={state.pause.round} pause={state.pause} onDecide={answer} />
            )}
            {state.result && <BriefView result={state.result} onReset={reset} />}
            {state.phase === "error" && <ErrorNotice error={state.error} onReset={reset} />}
          </main>
        </div>
      </div>
    </div>
  );
}
