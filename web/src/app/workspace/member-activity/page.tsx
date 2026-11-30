import type { Metadata } from "next";

import { MemberActivity } from "@/components/workspace/activity/ActivityViews";

export const metadata: Metadata = { title: "Member activity" };

export default function MemberActivityPage() {
  return <MemberActivity />;
}
