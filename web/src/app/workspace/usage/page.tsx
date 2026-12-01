import type { Metadata } from "next";

import { UsageView } from "@/components/workspace/usage/UsageView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "Usage" };

export default function UsagePage() {
  return <UsageView />;
}
