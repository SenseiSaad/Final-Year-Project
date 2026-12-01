import type { Metadata } from "next";
import { Suspense } from "react";

import { OrgOnly } from "@/components/workspace/OrgOnly";
import { AnnouncementsView } from "@/components/workspace/announcements/AnnouncementsView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "Announcements" };

export default function AnnouncementsPage() {
  return (
    <Suspense>
      <OrgOnly><AnnouncementsView /></OrgOnly>
    </Suspense>
  );
}
