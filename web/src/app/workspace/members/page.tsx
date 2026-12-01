import type { Metadata } from "next";
import { Suspense } from "react";

import { OrgOnly } from "@/components/workspace/OrgOnly";
import { MembersView } from "@/components/workspace/members/MembersView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "Members" };

export default function MembersPage() {
  return (
    <Suspense>
      <OrgOnly><MembersView /></OrgOnly>
    </Suspense>
  );
}
