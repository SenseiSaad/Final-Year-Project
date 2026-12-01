import type { Metadata } from "next";

import { MyActivity } from "@/components/workspace/activity/ActivityViews";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "My activity" };

export default function ActivityPage() {
  return <MyActivity />;
}
