import type { Metadata } from "next";

import { HomeView } from "@/components/workspace/home/HomeView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "Overview" };

export default function WorkspaceHome() {
  return <HomeView />;
}
