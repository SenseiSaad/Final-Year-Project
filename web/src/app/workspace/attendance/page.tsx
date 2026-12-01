import type { Metadata } from "next";
import { Suspense } from "react";

import { OrgOnly } from "@/components/workspace/OrgOnly";
import { AttendanceView } from "@/components/workspace/attendance/AttendanceView";

export const metadata: Metadata = { title: "Attendance" };

export default function AttendancePage() {
  return (
    <Suspense>
      <OrgOnly><AttendanceView /></OrgOnly>
    </Suspense>
  );
}
