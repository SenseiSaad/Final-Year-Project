"use client";

import { useEffect, type ReactNode } from "react";

import { useTransitionRouter } from "@/components/motion/TransitionProvider";

import { useWorkspace } from "./WorkspaceContext";

/* Team features are for organization accounts. A personal account that opens one by address is sent home. */
export function OrgOnly({ children }: { children: ReactNode }) {
  const { boot } = useWorkspace();
  const { go } = useTransitionRouter();
  const solo = boot?.workspace.kind === "solo";
  useEffect(() => {
    if (solo) go("/workspace", { replace: true });
  }, [solo, go]);
  return solo ? null : <>{children}</>;
}
