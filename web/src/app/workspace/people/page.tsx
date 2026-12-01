import type { Metadata } from "next";

import { OrgOnly } from "@/components/workspace/OrgOnly";
import { DirectoryView } from "@/components/workspace/people/DirectoryView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "People and roles" };

export default function PeoplePage() {
  return <OrgOnly><DirectoryView /></OrgOnly>;
}
