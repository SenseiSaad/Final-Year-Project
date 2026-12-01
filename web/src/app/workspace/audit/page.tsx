import type { Metadata } from "next";

import { AuditView } from "@/components/workspace/audit/AuditView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "Activity" };

export default function AuditPage() {
  return <AuditView />;
}
