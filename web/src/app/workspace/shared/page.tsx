import type { Metadata } from "next";

import { SharedWithMe } from "@/components/workspace/shared/SharedWithMe";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "Shared with me" };

export default function SharedPage() {
  return <SharedWithMe />;
}
