import type { Metadata } from "next";

import { AiSettings } from "@/components/workspace/ai/AiSettings";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "AI settings" };

export default function AiSettingsPage() {
  return <AiSettings />;
}
