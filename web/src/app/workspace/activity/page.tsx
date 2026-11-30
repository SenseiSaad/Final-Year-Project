import type { Metadata } from "next";

import { MyActivity } from "@/components/workspace/activity/ActivityViews";

export const metadata: Metadata = { title: "My activity" };

export default function ActivityPage() {
  return <MyActivity />;
}
