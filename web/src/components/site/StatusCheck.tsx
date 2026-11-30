"use client";

import { useEffect, useState } from "react";

import { API_BASE } from "@/lib/workspace-api";

type State = { phase: "checking" } | { phase: "up"; ms: number } | { phase: "down"; reason: string };

export function StatusCheck() {
  const [state, setState] = useState<State>({ phase: "checking" });

  useEffect(() => {
    const controller = new AbortController();
    const started = performance.now();
    if (!API_BASE) {
      queueMicrotask(() => setState({ phase: "down", reason: "No workspace service is configured for this site." }));
      return;
    }
    fetch(`${API_BASE}/api/workspace/health/`, { cache: "no-store", signal: controller.signal })
      .then((response) => (response.ok ? setState({ phase: "up", ms: Math.round(performance.now() - started) }) : setState({ phase: "down", reason: `The service answered ${response.status}.` })))
      .catch((error) => {
        if (!controller.signal.aborted) setState({ phase: "down", reason: error instanceof Error ? "The service could not be reached." : "The service could not be reached." });
      });
    return () => controller.abort();
  }, []);

  return (
    <div role="status" className="flex items-center gap-3 rounded-[12px] border border-line-strong px-4 py-3 text-[15px]">
      <span aria-hidden="true" className={`size-2.5 rounded-full ${state.phase === "up" ? "bg-ok" : state.phase === "down" ? "bg-danger" : "bg-ink-3"}`} />
      {state.phase === "checking" && <span>Checking</span>}
      {state.phase === "up" && <span>Running. Answered in {state.ms} ms.</span>}
      {state.phase === "down" && <span>{state.reason}</span>}
    </div>
  );
}
