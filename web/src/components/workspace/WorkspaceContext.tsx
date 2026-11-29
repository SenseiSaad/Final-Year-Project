"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { ApiError, apiRequest, DEMO_PERSONA, errorMessage, type Bootstrap, type RequestOptions } from "@/lib/workspace-api";

type Request = <T>(path: string, options?: Omit<RequestOptions, "persona">) => Promise<T>;

type WorkspaceContextValue = {
  /** Unused: the server knows who is signed in from the cookie */
  persona: string;
  /** Whether the server accepted the session: "out" sends the person to sign in, "change" to the password page */
  status: "loading" | "in" | "out" | "change";
  /** Null until the first load finishes */
  boot: Bootstrap | null;
  error: string | null;
  request: Request;
  refresh: () => void;
};

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function useWorkspace() {
  const value = useContext(WorkspaceContext);
  if (!value) throw new Error("useWorkspace must be used inside WorkspaceProvider");
  return value;
}

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [boot, setBoot] = useState<Bootstrap | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<"loading" | "in" | "out" | "change">("loading");
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    apiRequest<Bootstrap>("/bootstrap/", { persona: DEMO_PERSONA, signal: controller.signal }).then(
      (data) => {
        if (controller.signal.aborted) return;
        setBoot(data);
        setError(null);
        setStatus("in");
      },
      (failure: unknown) => {
        if (controller.signal.aborted) return;
        if (failure instanceof ApiError && failure.status === 401) setStatus("out");
        else if (failure instanceof ApiError && failure.data.must_change_password) setStatus("change");
        else setError(errorMessage(failure));
      },
    );
    return () => controller.abort();
  }, [tick]);

  const request = useCallback<Request>((path, options) => apiRequest(path, { ...options, persona: DEMO_PERSONA }), []);
  const refresh = useCallback(() => setTick((value) => value + 1), []);

  const value = useMemo<WorkspaceContextValue>(
    () => ({ persona: DEMO_PERSONA, status, boot, error, request, refresh }),
    [status, boot, error, request, refresh],
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}
