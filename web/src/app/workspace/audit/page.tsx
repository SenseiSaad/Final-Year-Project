import type { Metadata } from "next";

import { AuditView } from "@/components/workspace/audit/AuditView";

export const metadata: Metadata = { title: "Activity" };

export default function AuditPage() {
  return <AuditView />;
}
