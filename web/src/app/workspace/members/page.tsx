import type { Metadata } from "next";
import { Suspense } from "react";

import { OrgOnly } from "@/components/workspace/OrgOnly";
import { MembersView } from "@/components/workspace/members/MembersView";

export const metadata: Metadata = { title: "Members" };

export default function MembersPage() {
  return (
    <Suspense>
      <OrgOnly><MembersView /></OrgOnly>
    </Suspense>
  );
}
