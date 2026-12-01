import type { Metadata } from "next";
import { Suspense } from "react";

import { OrgOnly } from "@/components/workspace/OrgOnly";
import { AnnouncementsView } from "@/components/workspace/announcements/AnnouncementsView";

export const metadata: Metadata = { title: "Announcements" };

export default function AnnouncementsPage() {
  return (
    <Suspense>
      <OrgOnly><AnnouncementsView /></OrgOnly>
    </Suspense>
  );
}
