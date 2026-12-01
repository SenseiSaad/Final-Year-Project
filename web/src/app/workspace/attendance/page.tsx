import type { Metadata } from "next";
import { Suspense } from "react";

import { OrgOnly } from "@/components/workspace/OrgOnly";
import { AttendanceView } from "@/components/workspace/attendance/AttendanceView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "Attendance" };

export default function AttendancePage() {
  return (
    <Suspense>
      <OrgOnly><AttendanceView /></OrgOnly>
    </Suspense>
  );
}
