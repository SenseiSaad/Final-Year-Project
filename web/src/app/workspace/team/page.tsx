import type { Metadata } from "next";

import { OrgOnly } from "@/components/workspace/OrgOnly";
import { TeamChatView } from "@/components/workspace/chat/TeamChatView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "Team chat" };

export default function TeamPage() {
  return <OrgOnly><TeamChatView /></OrgOnly>;
}
