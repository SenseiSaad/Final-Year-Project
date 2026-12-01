import type { Metadata } from "next";

import { ChatView } from "@/components/workspace/chat/ChatView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "AI chat" };

export default function ChatPage() {
  return <ChatView />;
}
